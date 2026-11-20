"""B4: a stronger, supervised, context-only baseline for the matched set.

Logistic regression on hashed unigram+bigram counts of the context around the
idiom (the marked span itself is removed, so the form cue is not available).
Trained on profile instances only (other occurrences of the sampled types),
with each (type, label) cell weighted equally so the type prior is worth
nothing, as in the item design.

  B4a  global words                 -> learns "literal-sounding context"
  B4b  global + type-specific words -> adds per-type adaptation (a supervised
                                       successor of B2)

Hyperparameters (L2 strength) are chosen by 5-fold cross-validation INSIDE the
profiles, folds grouped by type for B4a and random for B4b, metric = mean
within-type AUC. The matched items are touched once, after the choice.
numpy only; deterministic (crc32 hashing, fixed seeds).
"""
import collections
import json
import os
import re
import sys
import zlib

import numpy as np

from common import DERIVED, OUT, roc_auc, save_scores, tokens

D = 1 << 16
SPAN = re.compile(r"\[\[.*?\]\]")
LAMBDAS = [1e-6, 1e-5, 1e-4, 1e-3]
EPOCHS = 250


def h(s):
    return zlib.crc32(s.encode()) % D


def feats(text, typ=None):
    toks = tokens(SPAN.sub(" ", text))
    grams = toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
    c = collections.Counter(grams)
    idx, val = [], []
    for g, n in c.items():
        idx.append(h("g|" + g)); val.append(1 + np.log(n))
        if typ is not None:
            idx.append(h("t|" + typ + "|" + g)); val.append(1 + np.log(n))
    v = np.asarray(val, dtype=np.float64)
    if len(v):
        v /= np.sqrt((v * v).sum())
    return np.asarray(idx, dtype=np.int64), v


class CSR:
    def __init__(self, rows):
        self.n = len(rows)
        self.ind = np.concatenate([r[0] for r in rows]) if rows else np.zeros(0, np.int64)
        self.val = np.concatenate([r[1] for r in rows]) if rows else np.zeros(0)
        lens = np.array([len(r[0]) for r in rows])
        self.ptr = np.concatenate([[0], np.cumsum(lens)])
        self.rid = np.repeat(np.arange(self.n), lens)

    def dot(self, w):
        prod = self.val * w[self.ind]
        return np.bincount(self.rid, weights=prod, minlength=self.n)

    def tdot(self, r):
        return np.bincount(self.ind, weights=self.val * r[self.rid], minlength=D)

    def take(self, rows_idx):
        sel = []
        for i in rows_idx:
            a, b = self.ptr[i], self.ptr[i + 1]
            sel.append((self.ind[a:b], self.val[a:b]))
        return CSR(sel)


def fit(X, y, sw, lam):
    w, b = np.zeros(D), 0.0
    m, v = np.zeros(D + 1), np.zeros(D + 1)
    lr, b1, b2 = 0.1, 0.9, 0.999
    sw = sw / sw.sum()
    for t in range(1, EPOCHS + 1):
        z = X.dot(w) + b
        p = 1 / (1 + np.exp(-np.clip(z, -30, 30)))
        r = (p - y) * sw
        g = np.append(X.tdot(r) + lam * w, r.sum())
        m = b1 * m + (1 - b1) * g
        v = b2 * v + (1 - b2) * g * g
        step = lr * (m / (1 - b1 ** t)) / (np.sqrt(v / (1 - b2 ** t)) + 1e-8)
        w -= step[:D]; b -= step[D]
    return w, b


def within_type_auc(types, y, s):
    by = collections.defaultdict(list)
    for t, yy, ss in zip(types, y, s):
        by[t].append((yy, ss))
    a = []
    for rows in by.values():
        yy = np.array([r[0] for r in rows]); ss = np.array([r[1] for r in rows])
        if 0 < yy.sum() < len(yy):
            a.append(roc_auc(yy, ss))
    return float(np.mean(a)) if a else float("nan")


def weights(types, y):
    cnt = collections.Counter(zip(types, y))
    return np.array([0.5 / cnt[(t, l)] for t, l in zip(types, y)])


def cluster_ci(items, scores, n=2000, seed=5):
    rng = np.random.default_rng(seed)
    by = collections.defaultdict(list)
    for k, it in enumerate(items):
        by[it["idiom"]].append(k)
    ts = sorted(by)
    labels = np.array([it["label"] for it in items]); s = np.asarray(scores)
    out = []
    for _ in range(n):
        pick = rng.integers(0, len(ts), len(ts))
        idx = np.concatenate([by[ts[j]] for j in pick])
        if 0 < labels[idx].sum() < len(idx):
            out.append(roc_auc(labels[idx], s[idx]))
    return np.percentile(out, [2.5, 97.5])


def run(variant, items, profs):
    typed = variant == "b"
    Xp = CSR([feats(p["text"], p["idiom"] if typed else None) for p in profs])
    yp = np.array([1.0 if p["gold"] == "i" else 0.0 for p in profs])
    tp = [p["idiom"] for p in profs]
    rng = np.random.default_rng(11)
    types = sorted(set(tp))
    fold_of_type = {t: int(rng.integers(0, 5)) for t in types}
    fold = (np.array([fold_of_type[t] for t in tp]) if not typed
            else rng.integers(0, 5, len(profs)))
    cv = {}
    for lam in LAMBDAS:
        aucs = []
        for k in range(5):
            tr, te = np.where(fold != k)[0], np.where(fold == k)[0]
            w, b = fit(Xp.take(tr), yp[tr], weights([tp[i] for i in tr], yp[tr]), lam)
            s = Xp.take(te).dot(w) + b
            aucs.append(within_type_auc([tp[i] for i in te], yp[te], s))
        cv[lam] = float(np.nanmean(aucs))
        print(f"  B4{variant} lambda={lam:g}  cv within-type AUC={cv[lam]:.4f}", flush=True)
    lam = max(cv, key=cv.get)
    w, b = fit(Xp, yp, weights(tp, yp), lam)
    Xi = CSR([feats(" ".join((it["before"], it["target"], it["after"])),
                    it["idiom"] if typed else None) for it in items])
    return Xi.dot(w) + b, lam, cv


def main(tag="_matched"):
    items = [json.loads(l) for l in open(os.path.join(DERIVED, f"items{tag}.jsonl"))]
    profs = [json.loads(l) for l in open(os.path.join(DERIVED, f"profiles{tag}.jsonl"))]
    summary = {}
    for variant in ("a", "b"):
        print(f"B4{variant}: {len(profs)} profile instances, {len(items)} items")
        s, lam, cv = run(variant, items, profs)
        name = f"B4{variant}_{'global_lr' if variant == 'a' else 'typed_lr'}{tag}"
        rec = save_scores(name, items, list(s), extra={"lambda": lam, "cv": {str(k): v for k, v in cv.items()}})
        lo, hi = cluster_ci(items, s)
        print(f"  {name}: AUC={rec['auc']:.4f}  type-cluster CI [{lo:.4f},{hi:.4f}]  lambda={lam:g}")
        summary[name] = {"auc": rec["auc"], "cluster_ci": [float(lo), float(hi)], "lambda": lam}
    json.dump(summary, open(os.path.join(OUT, f"baseline_strong{tag}.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
