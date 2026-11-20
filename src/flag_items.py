"""Flag items whose marked span does not actually contain the idiom's words.

MAGPIE matches idiom variants loosely, so some "occurrences" are distant
(e.g. type `take a bow`, span `took away their bows`). Such items are noise
for every scorer. This writes data/derived/item_flags.json; items.jsonl is
left untouched so the committed run stays reproducible. Deterministic.
"""
import json
import os

from common import DERIVED, tokens

SKIP = {"a", "an", "the", "one's", "someone's", "somebody's", "oneself",
        "one", "to", "of", "and", "or", "in", "on", "at", "for", "with"}


IRREGULAR = {
    "took": "take", "taken": "take", "taking": "take", "broke": "break",
    "broken": "break", "breaking": "break", "got": "get", "gotten": "get",
    "getting": "get", "went": "go", "gone": "go", "going": "go", "goes": "go",
    "had": "have", "having": "have", "has": "have", "held": "hold",
    "did": "do", "done": "do", "doing": "do", "does": "do", "saw": "see",
    "seen": "see", "made": "make", "making": "make", "ate": "eat",
    "eaten": "eat", "eating": "eat", "ran": "run", "came": "come",
    "gave": "give", "given": "give", "said": "say", "knew": "know",
    "known": "know", "left": "leave", "put": "put", "kept": "keep",
    "lost": "lose", "thought": "think", "told": "tell", "felt": "feel",
    "fell": "fall", "fallen": "fall", "threw": "throw", "thrown": "throw",
    "began": "begin", "begun": "begin", "drew": "draw", "drawn": "draw",
    "met": "meet", "paid": "pay", "sold": "sell", "stood": "stand",
    "wore": "wear", "worn": "wear", "won": "win", "pulled": "pull",
}


def stem(w):
    w = w.lower()
    if w in IRREGULAR:
        return IRREGULAR[w]
    if w.endswith("'s"):
        w = w[:-2]
    for suf in ("ies", "ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def same(a, b):
    """Equal stems, or near-equal (shelf/shelves, step/stepped, ruffle/ruffl)."""
    if a == b:
        return True
    k = 0
    while k < min(len(a), len(b)) and a[k] == b[k]:
        k += 1
    return k >= 3 and k >= min(len(a), len(b)) - 1


def coverage(idiom, span):
    """Fraction of the idiom's content words found IN ORDER in the span."""
    need = [stem(w) for w in tokens(idiom) if w not in SKIP]
    have = [stem(w) for w in tokens(span)]
    if not need:
        return 1.0
    pos, hit = 0, 0
    for n in need:
        for k in range(pos, len(have)):
            if same(have[k], n):
                pos, hit = k + 1, hit + 1
                break
    return hit / len(need)


# Distant matches no lexical rule catches; added by hand from review.
MANUAL = {"42891": "'took away their bows' (archers' bows) is not a use of 'take a bow'"}


def main():
    items = [json.loads(l) for l in open(os.path.join(DERIVED, "items.jsonl"))]
    flags = {}
    for it in items:
        c = coverage(it["idiom"], it["span"])
        if c < 1.0:
            flags[it["iid"]] = {"idiom": it["idiom"], "span": it["span"],
                                "label": it["label"], "coverage": round(c, 2)}
    for it in items:
        if it["iid"] in MANUAL:
            flags.setdefault(it["iid"], {"idiom": it["idiom"], "span": it["span"],
                                         "label": it["label"], "coverage": None})
            flags[it["iid"]]["manual"] = MANUAL[it["iid"]]
    out = os.path.join(DERIVED, "item_flags.json")
    json.dump({"n_items": len(items), "n_flagged": len(flags), "flags": flags},
              open(out, "w"), indent=1)
    print(f"{len(flags)} / {len(items)} items flagged (idiom words missing from span)")
    for iid, f in sorted(flags.items(), key=lambda kv: (kv[1]["coverage"] is None, kv[1]["coverage"] or 0)):
        print(f"  {iid:>7} [{'i' if f['label'] else 'l'}] cov={f['coverage']} "
              f"{f['idiom']!r} -> {f['span']!r}")


if __name__ == "__main__":
    main()
