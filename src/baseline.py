"""Deterministic baselines, run before any model.

B1  type prior            P(idiomatic | phrase), from the type's other corpus
                          instances. The "know the idiom list, ignore context"
                          scorer. Must land at 0.500 -- it is the design check.
B2  lexical context       Per-type idiomatic/literal context centroids built
    centroid              from the same type's held-out instances (tf-idf token
                          bags over the same 3-sentence window the models see);
                          score = cos(idiomatic) - cos(literal).
B3  surface canonicality  Added after inspecting the sampled items, which
                          revealed a confound: literal occurrences are far more
                          often inflected, split or otherwise non-canonical
                          (only 20/100 verbatim, against 52/100 of the
                          idiomatic ones). B3 is the scorer that exploits this
                          and nothing else -- character similarity between the
                          span as it occurs and the dictionary form of the
                          idiom. It reads no context at all. Any instrument
                          must beat it too.
"""
import collections
import difflib
import json
import math
import os
import re

from common import DERIVED, save_scores, tokens


def load(tag=""):
    """tag "" = run-1 set; tag "_matched" = canonicality-controlled run-2 set."""
    items = [json.loads(l) for l in open(os.path.join(DERIVED, f"items{tag}.jsonl"))]
    profs = [json.loads(l) for l in open(os.path.join(DERIVED, f"profiles{tag}.jsonl"))]
    return items, profs


def item_text(it):
    return " ".join((it["before"], it["target"].replace("[[", " ").replace("]]", " "),
                     it["after"]))


def prof_text(p):
    return p["text"].replace("[[", " ").replace("]]", " ")


def b1_type_prior(items, profs):
    cnt = collections.defaultdict(lambda: [0, 0])  # [idiomatic, total]
    for p in profs:
        c = cnt[p["idiom"]]
        c[1] += 1
        if p["gold"] == "i":
            c[0] += 1
    out = []
    for it in items:
        i, n = cnt[it["idiom"]]
        out.append((i + 0.5) / (n + 1.0))  # Laplace-smoothed
    return out


def b2_context_centroid(items, profs):
    # idf over the profile pool (the only corpus B2 is allowed to see)
    df = collections.Counter()
    docs = []
    for p in profs:
        t = set(tokens(prof_text(p)))
        docs.append(t)
        df.update(t)
    N = max(len(docs), 1)
    idf = {w: math.log(N / (1 + c)) + 1.0 for w, c in df.items()}

    cent = collections.defaultdict(lambda: {"i": collections.Counter(),
                                            "l": collections.Counter()})
    for p in profs:
        c = cent[p["idiom"]][p["gold"]]
        for w in tokens(prof_text(p)):
            c[w] += 1

    def vec(counter):
        return {w: (1 + math.log(n)) * idf.get(w, 1.0) for w, n in counter.items()}

    def cos(a, b):
        if not a or not b:
            return 0.0
        keys = a.keys() & b.keys()
        num = sum(a[k] * b[k] for k in keys)
        if num == 0:
            return 0.0
        na = math.sqrt(sum(v * v for v in a.values()))
        nb = math.sqrt(sum(v * v for v in b.values()))
        return num / (na * nb)

    out = []
    for it in items:
        q = vec(collections.Counter(tokens(item_text(it))))
        ci = vec(cent[it["idiom"]]["i"])
        cl = vec(cent[it["idiom"]]["l"])
        out.append(cos(q, ci) - cos(q, cl))
    return out


def _norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())).strip()


def b3_surface_canonicality(items):
    """Character similarity between the occurring span and the dictionary form.
    Reads no context; exploits only 'literal uses are less canonical'."""
    return [difflib.SequenceMatcher(None, _norm(it["span"]),
                                    _norm(it["idiom"])).ratio() for it in items]


def main(tag=""):
    items, profs = load(tag)
    print(f"{len(items)} items, {len(profs)} profile instances")
    save_scores("B1_type_prior" + tag, items, b1_type_prior(items, profs))
    save_scores("B2_context_centroid" + tag, items, b2_context_centroid(items, profs))
    save_scores("B3_surface_canonicality" + tag, items, b3_surface_canonicality(items))


if __name__ == "__main__":
    import sys
    main("_matched" if "matched" in sys.argv[1:] else "")
