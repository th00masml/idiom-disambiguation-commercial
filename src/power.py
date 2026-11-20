"""Power for a paired AUC difference, and sensitivity to flagged items.

Uses only cached scores in outputs/. The paired SE of dAUC at n items is
estimated by bootstrap on the real 200 items and scaled by sqrt(200/n).
That scaling assumes new items behave like these ones (same score
correlation between the two methods) -- an assumption, stated, not tested.
Pairs of items (one idiomatic + one literal per type) are the unit, so n is
counted in items = 2 x types.
"""
import json
import math
import os

import numpy as np

from common import DERIVED, OUT, roc_auc

Z = {"a05_two": 1.959964, "a05_one": 1.644854, "p80": 0.841621, "p90": 1.281552}
NAMES = ["B2_context_centroid", "B3_surface_canonicality",
         "M_comm_sonnet5", "M_local_qwen14b"]


def load(n):
    return json.load(open(os.path.join(OUT, f"scores_{n}.json")))


def paired_se(labels, a, b, n_boot=4000, seed=1):
    rng = np.random.default_rng(seed)
    labels, a, b = map(np.asarray, (labels, a, b))
    n, d = len(labels), []
    for _ in range(n_boot):
        i = rng.integers(0, n, n)
        if labels[i].sum() in (0, n):
            continue
        d.append(roc_auc(labels[i], b[i]) - roc_auc(labels[i], a[i]))
    return float(np.std(d))


def n_needed(se200, delta, z_a, z_b):
    # se(n) = se200*sqrt(200/n); need delta/se(n) >= z_a+z_b
    return math.ceil(200 * ((z_a + z_b) * se200 / delta) ** 2)


def main():
    S = {n: load(n) for n in NAMES}
    labels = S[NAMES[0]]["labels"]
    iids = S[NAMES[0]]["iid"]
    print("Paired SE of dAUC at n=200, and items needed to detect dAUC=0.05")
    print("(two-sided alpha .05; power 80% / 90%). 640 = all 320 types.")
    pairs = [("B3_surface_canonicality", "M_comm_sonnet5"),
             ("B3_surface_canonicality", "M_local_qwen14b"),
             ("M_comm_sonnet5", "M_local_qwen14b")]
    out = {}
    for a, b in pairs:
        se = paired_se(labels, S[a]["scores"], S[b]["scores"])
        obs = roc_auc(labels, S[b]["scores"]) - roc_auc(labels, S[a]["scores"])
        n80 = n_needed(se, 0.05, Z["a05_two"], Z["p80"])
        n90 = n_needed(se, 0.05, Z["a05_two"], Z["p90"])
        print(f"  {b:>22} - {a:<24} obs={obs:+.3f}  SE200={se:.3f}  "
              f"n80={n80}  n90={n90}")
        out[f"{b}-{a}"] = {"obs": obs, "se200": se, "n80": n80, "n90": n90}

    flags = json.load(open(os.path.join(DERIVED, "item_flags.json")))["flags"]
    keep = [k for k, i in enumerate(iids) if i not in flags]
    print(f"\nSensitivity: AUC with {len(iids) - len(keep)} flagged items dropped "
          f"(n={len(keep)})")
    for n in NAMES:
        full = roc_auc(labels, S[n]["scores"])
        sub = roc_auc([labels[k] for k in keep], [S[n]["scores"][k] for k in keep])
        print(f"  {n:<26} all={full:.4f}  clean={sub:.4f}  ({sub-full:+.4f})")
        out.setdefault("sensitivity", {})[n] = {"all": full, "clean": sub}
    json.dump(out, open(os.path.join(OUT, "power.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
