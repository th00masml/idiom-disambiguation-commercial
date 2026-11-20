"""idiomguard -- flag spans that must not be translated literally.

The product shape of this run's finding. Two stages:

  1. RECALL (free, deterministic): match text against the MAGPIE inventory of
     1,756 potentially idiomatic expression types, with light inflectional and
     gap tolerance. This is Smith's "collection of them" -- necessary, and by
     itself useless, because a list cannot tell a literal use from a figurative
     one (baseline B1 = AUC 0.500).
  2. PRECISION (one model call per candidate): judge THIS occurrence in
     context with the same prompt the evaluation used, and flag it only if the
     idiomatic probability clears the operating point measured in RESULTS.md.

Usage:
  python idiomguard.py --text "We need to break the ice before Q3."
  cat doc.txt | python idiomguard.py --model local --json
  python idiomguard.py --text "..." --candidates-only      # no model calls
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from common import (OUT, generate_comm, generate_local, load_magpie,
                    parse_score, tokens)

SKIP = {"a", "an", "the", "one's", "someone's", "somebody's", "oneself",
        "one", "to", "of", "and", "or"}
DEFAULT_THRESHOLD = 0.5
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")
WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")

SYSTEM = ("You are a lexicographer judging idiomatic versus literal usage. "
          "Reply with only a single number between 0.00 and 1.00, nothing else.")


def stem(w):
    w = w.lower().rstrip("'s")
    for suf in ("ies", "ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def build_index(rows):
    """idiom type -> list of stemmed content tokens (order matters)."""
    idx = {}
    for r in rows:
        t = r["idiom"]
        if t in idx:
            continue
        toks = [stem(w) for w in tokens(t) if w not in SKIP]
        if toks:
            idx[t] = toks
    return idx


def match_sentence(sentence, index, max_gap=3):
    """Find idiom types whose content tokens appear in order in the sentence."""
    words = [(m.group(0), m.start(), m.end()) for m in WORD.finditer(sentence)]
    stems = [stem(w) for w, _, _ in words]
    by_first = {}
    for name, toks in index.items():
        by_first.setdefault(toks[0], []).append((name, toks))

    hits = []
    for i, s in enumerate(stems):
        for name, toks in by_first.get(s, ()):
            pos, j = [i], i
            ok = True
            for want in toks[1:]:
                found = None
                for k in range(j + 1, min(j + 2 + max_gap, len(stems))):
                    if stems[k] == want:
                        found = k
                        break
                if found is None:
                    ok = False
                    break
                pos.append(found)
                j = found
            if ok:
                hits.append({"idiom": name, "start": words[pos[0]][1],
                             "end": words[pos[-1]][2], "token_positions": pos})
    # keep the longest match at each start offset
    best = {}
    for h in hits:
        cur = best.get(h["start"])
        if cur is None or (h["end"] - h["start"]) > (cur["end"] - cur["start"]):
            best[h["start"]] = h
    return sorted(best.values(), key=lambda h: h["start"])


def mark(sentence, hit):
    return (sentence[: hit["start"]] + "[[" + sentence[hit["start"]:hit["end"]]
            + "]]" + sentence[hit["end"]:])


def prompt(idiom, before, marked, after):
    return f"""An English phrase that CAN be an idiom appears in the sentence below, marked with [[ ]]. The same phrase is sometimes used idiomatically (figurative, non-compositional -- the meaning is not the sum of the words) and sometimes literally (compositional -- the words mean what they say).

The phrase itself does not settle this. Only the surrounding context does. Judge THIS occurrence.

PHRASE: {idiom}

PRECEDING SENTENCE: {before}
SENTENCE: {marked}
FOLLOWING SENTENCE: {after}

Probability that this occurrence is IDIOMATIC (0.00 = certainly literal / compositional, 1.00 = certainly idiomatic / figurative). Number only."""


def default_threshold(model_key):
    p = os.path.join(OUT, "summary.json")
    if os.path.exists(p):
        s = json.load(open(p))
        op = (s.get("operating_point") or {}).get(model_key)
        if op:
            return op["threshold"]
    return DEFAULT_THRESHOLD


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", help="text to check (default: stdin)")
    ap.add_argument("--model", choices=("comm", "local"), default="comm")
    ap.add_argument("--threshold", type=float, default=None)
    ap.add_argument("--candidates-only", action="store_true",
                    help="stage 1 only: list matches, make no model calls")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    text = a.text if a.text else sys.stdin.read()
    text = " ".join(text.split())
    if not text:
        sys.exit("no input text")

    index = build_index(load_magpie())
    sents = SENT_SPLIT.split(text) or [text]

    model_key = {"comm": "M_comm_sonnet5", "local": "M_local_qwen14b"}[a.model]
    thr = a.threshold if a.threshold is not None else default_threshold(model_key)

    results = []
    for i, s in enumerate(sents):
        for h in match_sentence(s, index):
            rec = {"sentence_index": i, "idiom": h["idiom"],
                   "span": s[h["start"]:h["end"]], "sentence": s}
            if not a.candidates_only:
                pr = prompt(h["idiom"], sents[i - 1] if i else "",
                            mark(s, h), sents[i + 1] if i + 1 < len(sents) else "")
                out, _ = (generate_local(SYSTEM + "\n\n" + pr, num_predict=8)
                          if a.model == "local" else generate_comm(pr, system=SYSTEM))
                rec["idiomatic_probability"] = parse_score(out)
                rec["flag"] = (rec["idiomatic_probability"] or 0) >= thr
            results.append(rec)

    if a.json:
        print(json.dumps({"threshold": thr, "model": model_key,
                          "candidates": len(results), "results": results}, indent=2))
        return

    if a.candidates_only:
        print(f"{len(results)} potentially idiomatic span(s) — a list cannot tell "
              f"you which are literal:")
        for r in results:
            print(f"  - {r['span']!r}  (type: {r['idiom']})")
        return

    flagged = [r for r in results if r["flag"]]
    print(f"{len(results)} candidate span(s); {len(flagged)} flagged at "
          f"threshold {thr} ({model_key})\n")
    for r in results:
        tag = "FLAG " if r["flag"] else "  ok "
        print(f"{tag} p(idiomatic)={r['idiomatic_probability']:.2f}  "
              f"{r['span']!r}  (type: {r['idiom']})")
        if r["flag"]:
            print(f"       do not translate literally: {r['sentence'][:110]}")


if __name__ == "__main__":
    main()
