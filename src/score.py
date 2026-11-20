"""Score items for idiomatic-vs-literal use. Usage: python score.py [local|comm]
  local = qwen2.5:14b (Ollama);  comm = claude-sonnet-5 (authenticated CLI).
Same prompt, same window for both. Cached / resume-safe: raw model output plus
per-call cost and latency are appended to outputs/raw_<method>.jsonl, so every
number in RESULTS.md and COMMERCIAL.md recomputes without re-querying.
"""
import json
import os
import statistics
import sys
import time

from common import (DERIVED, OUT, generate_comm, generate_comm_api,
                    generate_local, parse_score, save_scores)

SYSTEM = ("You are a lexicographer judging idiomatic versus literal usage. "
          "Reply with only a single number between 0.00 and 1.00, nothing else.")


def prompt(it):
    return f"""An English phrase that CAN be an idiom appears in the sentence below, marked with [[ ]]. The same phrase is sometimes used idiomatically (figurative, non-compositional -- the meaning is not the sum of the words) and sometimes literally (compositional -- the words mean what they say).

The phrase itself does not settle this. Only the surrounding context does. Judge THIS occurrence.

PHRASE: {it['idiom']}

PRECEDING SENTENCE: {it['before']}
SENTENCE: {it['target']}
FOLLOWING SENTENCE: {it['after']}

Probability that this occurrence is IDIOMATIC (0.00 = certainly literal / compositional, 1.00 = certainly idiomatic / figurative). Number only."""


def main(method, tag=""):
    os.makedirs(OUT, exist_ok=True)
    items = [json.loads(l) for l in open(os.path.join(DERIVED, f"items{tag}.jsonl"))]
    raw_path = os.path.join(OUT, f"raw_{method}{tag}.jsonl")
    done = {}
    if os.path.exists(raw_path):
        for l in open(raw_path):
            r = json.loads(l)
            done[r["iid"]] = r
    todo = [it for it in items if it["iid"] not in done]
    print(f"{method}: {len(items)} items, {len(done)} cached, {len(todo)} to do")

    f = open(raw_path, "a")
    t0 = time.time()
    for i, it in enumerate(todo):
        pr = prompt(it)
        if method == "local":
            out, meta = generate_local(SYSTEM + "\n\n" + pr, num_predict=8)
        elif method == "api":
            out, meta = generate_comm_api(pr, system=SYSTEM)
        else:
            out, meta = generate_comm(pr, system=SYSTEM)
        rec = {"iid": it["iid"], "raw": out[:32], "score": parse_score(out)}
        rec.update(meta)
        f.write(json.dumps(rec) + "\n")
        f.flush()
        if (i + 1) % 20 == 0:
            print(f"  [{i+1}/{len(todo)}] {time.time()-t0:.0f}s", flush=True)
    f.close()

    raws = [json.loads(l) for l in open(raw_path)]
    sc = {r["iid"]: r["score"] for r in raws}
    unparsed = sum(1 for it in items if sc.get(it["iid"]) is None)
    scores = [sc[it["iid"]] if sc.get(it["iid"]) is not None else 0.5 for it in items]

    costs = [r["cost_usd"] for r in raws if r.get("cost_usd") is not None]
    lats = [r["duration_ms"] for r in raws if r.get("duration_ms") is not None]
    econ = {}
    if costs:
        econ["cost_usd_total"] = round(sum(costs), 4)
        econ["cost_usd_per_call_mean"] = round(statistics.mean(costs), 5)
        econ["cost_usd_per_call_median"] = round(statistics.median(costs), 5)
    if lats:
        econ["latency_ms_median"] = round(statistics.median(lats))
    econ["unparsed"] = unparsed

    name = {"local": "M_local_qwen14b", "comm": "M_comm_sonnet5",
            "api": "M_api_sonnet"}[method] + tag
    save_scores(name, items, scores, extra=econ)
    if econ:
        print("  " + json.dumps(econ))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "local",
         "_matched" if "matched" in sys.argv[2:] else "")
