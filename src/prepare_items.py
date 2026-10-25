"""Build the type-balanced evaluation set from MAGPIE (deterministic).

100 idiom types, each contributing exactly one idiomatic and one literal
occurrence -> 200 items. Because each type appears once per label, any scorer
that only knows the phrase is pinned to AUC 0.500; all signal is contextual.

The remaining instances of the sampled types are written to profiles.jsonl and
are the only supervision baseline B2 gets.
"""
import collections
import json
import os
import random

from common import DERIVED, load_magpie, window

N_TYPES = 100
MIN_PER_LABEL = 3          # >=1 held out as an item, >=2 left for B2 profiles
SEED = 20260810


def main():
    os.makedirs(DERIVED, exist_ok=True)
    rows = load_magpie()
    by = collections.defaultdict(lambda: {"i": [], "l": []})
    for r in rows:
        by[r["idiom"]][r["label"]].append(r)

    eligible = sorted(t for t, d in by.items()
                      if len(d["i"]) >= MIN_PER_LABEL and len(d["l"]) >= MIN_PER_LABEL)
    if len(eligible) < N_TYPES:
        raise SystemExit(f"only {len(eligible)} eligible types, need {N_TYPES}")
    rng = random.Random(SEED)
    types = sorted(rng.sample(eligible, N_TYPES))

    items, profiles = [], []
    for t in types:
        for lab in ("i", "l"):
            pool = sorted(by[t][lab], key=lambda r: r["id"])
            pick = rng.choice(pool)
            w = window(pick)
            offs = sorted(pick["offsets"])
            sent = pick["context"][2]
            items.append({
                "iid": f"{pick['id']}",
                "idiom": t,
                "label": 1 if lab == "i" else 0,
                "gold": lab,
                "before": w["before"], "target": w["target"], "after": w["after"],
                "document_id": pick["document_id"],
                "sentence_no": pick["sentence_no"],
                "genre": pick.get("genre", ""),
                "raw_target": sent,
                # surface form as it actually occurs -- feeds baseline B3
                "span": sent[offs[0][0]:offs[-1][1]],
                "variant_type": pick.get("variant_type", ""),
            })
            for r in pool:
                if r["id"] == pick["id"]:
                    continue
                ww = window(r)
                profiles.append({"idiom": t, "gold": lab,
                                 "text": " ".join((ww["before"], ww["target"], ww["after"]))})

    items.sort(key=lambda x: (x["idiom"], -x["label"]))
    with open(os.path.join(DERIVED, "items.jsonl"), "w") as f:
        for it in items:
            f.write(json.dumps(it) + "\n")
    with open(os.path.join(DERIVED, "profiles.jsonl"), "w") as f:
        for p in profiles:
            f.write(json.dumps(p) + "\n")

    npos = sum(it["label"] for it in items)
    print(f"eligible types: {len(eligible)}  sampled: {len(types)}")
    print(f"items: {len(items)} ({npos} idiomatic / {len(items)-npos} literal)")
    print(f"profile instances (B2 supervision only): {len(profiles)}")
    print("\nexamples:")
    for it in items[:2]:
        print(f"  [{it['gold']}] {it['idiom']}: {it['target'][:110]}")


if __name__ == "__main__":
    main()
