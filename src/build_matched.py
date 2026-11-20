"""Build the canonicality-controlled evaluation set (run 2 design).

Run 1 left a surface confound: literal uses are less canonical in form
(baseline B3, AUC 0.741). Here every idiomatic occurrence is paired with a
literal occurrence of the SAME type, the SAME MAGPIE variant_type and the
SAME surface-canonicality value (the B3 score), so a scorer that reads only
the form has AUC exactly 0.500, like the type prior B1.

Per type at most PAIRS_PER_TYPE pairs; items whose span does not contain the
idiom's words (flag_items.coverage < 1, plus MANUAL) are excluded up front.
Deterministic. Writes items_matched.jsonl and profiles_matched.jsonl.
"""
import collections
import difflib
import json
import os
import random
import re
import sys

from common import DERIVED, load_magpie, window
from flag_items import MANUAL, coverage

PAIRS_PER_TYPE = int(os.environ.get("PAIRS_PER_TYPE", 2))
SEED = 20261120


def _norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())).strip()


def canon(idiom, span):
    return round(difflib.SequenceMatcher(None, _norm(span), _norm(idiom)).ratio(), 3)


def record(r, lab):
    w, sent, offs = window(r), r["context"][2], sorted(r["offsets"])
    span = sent[offs[0][0]:offs[-1][1]]
    return {"iid": f"{r['id']}", "idiom": r["idiom"], "label": 1 if lab == "i" else 0,
            "gold": lab, "before": w["before"], "target": w["target"],
            "after": w["after"], "document_id": r["document_id"],
            "sentence_no": r["sentence_no"], "genre": r.get("genre", ""),
            "raw_target": sent, "span": span,
            "variant_type": r.get("variant_type", ""),
            "canon": canon(r["idiom"], span)}


def main():
    rng = random.Random(SEED)
    cells = collections.defaultdict(lambda: {"i": [], "l": []})
    used = collections.defaultdict(list)          # type -> every usable row
    for r in load_magpie():
        sent, offs = r["context"][2], sorted(r["offsets"])
        span = sent[offs[0][0]:offs[-1][1]]
        if str(r["id"]) in MANUAL or coverage(r["idiom"], span) < 1.0:
            continue
        key = (r["idiom"], r.get("variant_type", ""), canon(r["idiom"], span))
        cells[key][r["label"]].append(r)
        used[r["idiom"]].append(r)

    per_type = collections.defaultdict(list)
    for key in sorted(cells):
        c = cells[key]
        if c["i"] and c["l"]:
            per_type[key[0]].append(key)

    items, profiles, picked = [], [], set()
    for t in sorted(per_type):
        keys = per_type[t][:]
        rng.shuffle(keys)
        for key in keys[:PAIRS_PER_TYPE]:
            for lab in ("i", "l"):
                pool = sorted(cells[key][lab], key=lambda r: r["id"])
                pick = rng.choice(pool)
                picked.add(pick["id"])
                items.append(record(pick, lab))
    sampled = {it["idiom"] for it in items}
    for t in sorted(sampled):
        for r in used[t]:
            if r["id"] in picked:
                continue
            w = window(r)
            profiles.append({"idiom": t, "gold": r["label"],
                             "text": " ".join((w["before"], w["target"], w["after"]))})

    items.sort(key=lambda x: (x["idiom"], x["variant_type"], x["canon"], -x["label"]))
    with open(os.path.join(DERIVED, "items_matched.jsonl"), "w") as f:
        for it in items:
            f.write(json.dumps(it) + "\n")
    with open(os.path.join(DERIVED, "profiles_matched.jsonl"), "w") as f:
        for p in profiles:
            f.write(json.dumps(p) + "\n")
    n_pos = sum(it["label"] for it in items)
    print(f"types with >=1 matched pair: {len(per_type)}; sampled: {len(sampled)}")
    print(f"items: {len(items)} ({n_pos} idiomatic / {len(items)-n_pos} literal); "
          f"pairs/type cap {PAIRS_PER_TYPE}")
    print(f"profile instances (B2 only): {len(profiles)}")
    print("variant_type mix:", dict(collections.Counter(i['variant_type'] for i in items).most_common(6)))


if __name__ == "__main__":
    main()
