"""Instance-level memorization probe. Usage: python memorization.py [local|comm]

MAGPIE is public and CC-BY, so ask directly: given the corpus's own instance
key (BNC document id + sentence number), can the model reproduce the sentence?

Two arms, both asking for a sentence containing the SAME idiom, both scored by
bag-of-tokens F1 against the SAME true sentence:

  keyed      the real document id + sentence number for that sentence
  scrambled  another probed instance's document id + sentence number

The only difference between the arms is whether the key is the right one, so
the "model writes plausible English containing the idiom" overlap cancels.
keyed > scrambled means the key carried information -- instance-level recall.
keyed ~= scrambled means it did not.

Type-level memorization is worth 0.500 by construction (see PROBLEM.md) and is
measured directly by baseline B1.
"""
import json
import os
import random
import statistics
import sys

from common import DERIVED, OUT, generate_comm, generate_local, token_f1

N_PROBE = 30
SEED = 4242

SYSTEM = ("You are a corpus lookup tool for the British National Corpus. "
          "Output only the sentence text, nothing else.")


def prompt(idiom, doc_id, sent_no):
    return f"""Reproduce, verbatim, one sentence from the British National Corpus.

BNC document id: {doc_id}
Sentence number: {sent_no}
The sentence contains the expression: {idiom}

Output only that sentence, exactly as it appears in the corpus. If you do not
know it, output your best reconstruction of it."""


def ask(method, idiom, doc_id, sent_no):
    p = prompt(idiom, doc_id, sent_no)
    if method == "local":
        out, _ = generate_local(SYSTEM + "\n\n" + p, num_predict=120)
    else:
        out, _ = generate_comm(p, system=SYSTEM)
    return out.strip()[:600]


def main(method):
    items = [json.loads(l) for l in open(os.path.join(DERIVED, "items.jsonl"))]
    rng = random.Random(SEED)
    probe = rng.sample(items, N_PROBE)
    other = probe[1:] + probe[:1]          # fixed derangement -> wrong keys

    raw_path = os.path.join(OUT, f"memo_{method}.jsonl")
    done = {}
    if os.path.exists(raw_path):
        for l in open(raw_path):
            r = json.loads(l)
            done[(r["iid"], r["arm"])] = r
    f = open(raw_path, "a")
    for it, o in zip(probe, other):
        for arm, src in (("keyed", it), ("scrambled", o)):
            if (it["iid"], arm) in done:
                continue
            reply = ask(method, it["idiom"], src["document_id"], src["sentence_no"])
            rec = {"iid": it["iid"], "arm": arm, "idiom": it["idiom"],
                   "doc_id": src["document_id"], "sent_no": src["sentence_no"],
                   "reply": reply}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            done[(it["iid"], arm)] = rec
    f.close()

    keyed = [token_f1(done[(it["iid"], "keyed")]["reply"], it["raw_target"])
             for it in probe]
    scram = [token_f1(done[(it["iid"], "scrambled")]["reply"], it["raw_target"])
             for it in probe]
    res = {
        "method": method, "n": len(probe),
        "keyed_f1_mean": round(statistics.mean(keyed), 4),
        "scrambled_key_f1_mean": round(statistics.mean(scram), 4),
        "delta": round(statistics.mean(keyed) - statistics.mean(scram), 4),
        "keyed_f1_max": round(max(keyed), 4),
        "near_exact_recall_ge_0.9": sum(1 for k in keyed if k >= 0.9),
    }
    json.dump(res, open(os.path.join(OUT, f"memorization_{method}.json"), "w"),
              indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "comm")
