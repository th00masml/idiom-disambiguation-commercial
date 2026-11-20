"""Experiment: do the run-1 model scores survive controlling for surface form?

Uses only cached run-1 outputs. Items are paired by type (1 idiomatic + 1
literal). B3 (form canonicality) separates a pair when the two spans differ in
canonicality. Keep only pairs where B3 ties or points the WRONG way (literal
span at least as canonical as the idiomatic one): there the form cue gives no
help, so any AUC above 0.5 is context. Pair-level AUC = P(score_idiomatic >
score_literal), ties 0.5. CI: bootstrap over pairs (= types).
"""
import json
import os

import numpy as np

from common import OUT, DERIVED

NAMES = ["B2_context_centroid", "M_comm_sonnet5", "M_local_qwen14b"]


def load(n):
    return json.load(open(os.path.join(OUT, f"scores_{n}.json")))


def pairs_of(rec_by_name):
    items = [json.loads(l) for l in open(os.path.join(DERIVED, "items.jsonl"))]
    b3 = load("B3_surface_canonicality")["scores"]
    idx = {}
    for k, it in enumerate(items):
        idx.setdefault(it["idiom"], {})[it["label"]] = k
    out = []
    for t, d in idx.items():
        if 0 in d and 1 in d:
            out.append((t, d[1], d[0], b3[d[1]] - b3[d[0]]))
    return out, items


def pair_auc(S, ps):
    w = [1.0 if S[i] > S[l] else 0.5 if S[i] == S[l] else 0.0 for _, i, l, _ in ps]
    return np.array(w)


def ci(w, n=4000, seed=3):
    rng = np.random.default_rng(seed)
    m = [w[rng.integers(0, len(w), len(w))].mean() for _ in range(n)]
    return np.percentile(m, [2.5, 97.5])


def main():
    S = {n: load(n)["scores"] for n in NAMES + ["B3_surface_canonicality"]}
    ps, items = pairs_of(S)
    subsets = {
        "all pairs": ps,
        "B3 favours idiomatic (d>0)": [p for p in ps if p[3] > 1e-9],
        "B3 ties (d=0)": [p for p in ps if abs(p[3]) <= 1e-9],
        "B3 wrong way (d<0)": [p for p in ps if p[3] < -1e-9],
        "B3 useless (d<=0)": [p for p in ps if p[3] <= 1e-9],
    }
    print(f"{'subset':<30}{'pairs':>6}", *[f"{n[:14]:>22}" for n in
          ["B3_surface_canonicality"] + NAMES])
    res = {}
    for name, sub in subsets.items():
        row = []
        for n in ["B3_surface_canonicality"] + NAMES:
            w = pair_auc(S[n], sub)
            lo, hi = ci(w)
            row.append(f"{w.mean():.3f} [{lo:.2f},{hi:.2f}]")
            res.setdefault(name, {})[n] = {"auc": float(w.mean()), "ci": [float(lo), float(hi)], "pairs": len(sub)}
        print(f"{name:<30}{len(sub):>6}", *[f"{r:>22}" for r in row])
    sub = subsets["B3 useless (d<=0)"]
    a = pair_auc(S["M_local_qwen14b"], sub); b = pair_auc(S["M_comm_sonnet5"], sub)
    d = a - b
    lo, hi = ci(d)
    print(f"\nlocal - comm on 'B3 useless' pairs: {d.mean():+.3f} [{lo:+.3f},{hi:+.3f}] (n={len(sub)})")
    json.dump(res, open(os.path.join(OUT, "exp_form_controlled.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
