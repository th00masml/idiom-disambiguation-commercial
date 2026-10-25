"""Aggregate baselines + models; apply the preregistered kill criterion;
derive the product operating point used by idiomguard.py."""
import json
import os

from common import OUT, paired_delta_ci

# preregistered in PROBLEM.md, before any model was run
MIN_AUC = 0.70
MIN_GAIN = 0.05


def load(n):
    p = os.path.join(OUT, f"scores_{n}.json")
    return json.load(open(p)) if os.path.exists(p) else None


def operating_point(rec):
    """Threshold maximising F1 for 'flag as idiomatic' on the eval items."""
    labels, scores = rec["labels"], rec["scores"]
    best = None
    for t in sorted(set(scores)):
        tp = sum(1 for l, s in zip(labels, scores) if s >= t and l == 1)
        fp = sum(1 for l, s in zip(labels, scores) if s >= t and l == 0)
        fn = sum(1 for l, s in zip(labels, scores) if s < t and l == 1)
        if tp == 0:
            continue
        p, r = tp / (tp + fp), tp / (tp + fn)
        f1 = 2 * p * r / (p + r)
        if best is None or f1 > best["f1"]:
            best = {"threshold": round(t, 4), "precision": round(p, 4),
                    "recall": round(r, 4), "f1": round(f1, 4)}
    return best


def main():
    B1, B2 = load("B1_type_prior"), load("B2_context_centroid")
    B3 = load("B3_surface_canonicality")
    LOC, COM = load("M_local_qwen14b"), load("M_comm_sonnet5")
    BASES = [b for b in (B1, B2, B3) if b]

    print(f"{'method':24} {'AUC':>7}   95% CI")
    for r in (B1, B2, B3, LOC, COM):
        if r:
            print(f"{r['method']:24} {r['auc']:7.4f}   "
                  f"[{r['ci95'][0]:.4f},{r['ci95'][1]:.4f}]")

    if B1:
        ok = abs(B1["auc"] - 0.5) < 1e-9
        print(f"\ndesign check: B1 type prior = {B1['auc']:.4f} "
              f"({'exactly chance -- the phrase alone is worth nothing' if ok else 'NOT 0.5 -- design broken'})")

    if not COM:
        print("\n(commercial scores not present yet)")
        return

    best = max(BASES, key=lambda r: r["auc"])
    best_base = best["auc"]
    ci, gain = COM["ci95"], COM["auc"] - best_base
    print(f"\nbest deterministic baseline: {best['method']}")
    passed = COM["auc"] >= MIN_AUC and ci[0] > 0.50 and gain >= MIN_GAIN
    verdict = "BUILT" if passed else "KILLED-AT-4"

    print("\n--- PRIMARY (commercial instrument) ---")
    print(f"best deterministic baseline AUC = {best_base:.4f}")
    print(f"M_comm AUC = {COM['auc']:.4f}  CI [{ci[0]:.4f},{ci[1]:.4f}]  gain = {gain:+.4f}")
    print(f"need AUC>={MIN_AUC}, CI>0.50, gain>=+{MIN_GAIN} -> {'PASS' if passed else 'FAIL'}")
    print(f"VERDICT: {verdict}")

    summary = {"verdict": verdict, "best_baseline": best_base,
               "best_baseline_method": best["method"],
               "comm_auc": COM["auc"], "comm_ci": ci, "gain": gain,
               "local_auc": LOC["auc"] if LOC else None}

    print("\npaired deltas (same items, 2000 bootstrap resamples):")
    for model in (COM, LOC):
        if not model:
            continue
        for b in BASES:
            obs, lo, hi, p = paired_delta_ci(model["labels"], b["scores"],
                                             model["scores"])
            print(f"  {model['method']:>16} - {b['method']:<24} "
                  f"dAUC = {obs:+.4f} [{lo:+.4f},{hi:+.4f}] P(<=0)={p:.3f}")
            summary[f"paired_{model['method']}_minus_{b['method']}"] = [obs, lo, hi, p]
    if LOC:
        obs, lo, hi, p = paired_delta_ci(COM["labels"], LOC["scores"], COM["scores"])
        print(f"\ncommercial vs local: qwen AUC={LOC['auc']:.4f} sonnet AUC={COM['auc']:.4f}")
        print(f"paired M_comm - M_local dAUC = {obs:+.4f} [{lo:+.4f},{hi:+.4f}] P(<=0)={p:.3f}")
        summary["paired_comm_minus_local"] = [obs, lo, hi, p]

    print("\n--- operating point (used by idiomguard.py) ---")
    for r in (COM, LOC):
        if not r:
            continue
        op = operating_point(r)
        print(f"{r['method']:24} {json.dumps(op)}")
        summary.setdefault("operating_point", {})[r["method"]] = op

    econ = {k: COM[k] for k in
            ("cost_usd_total", "cost_usd_per_call_mean", "cost_usd_per_call_median",
             "latency_ms_median", "unparsed") if k in COM}
    if econ:
        print("\n--- measured cost / latency (commercial instrument) ---")
        print(json.dumps(econ, indent=2))
        summary["economics_comm"] = econ
    if LOC and "unparsed" in LOC:
        summary["unparsed_local"] = LOC["unparsed"]

    for m in ("comm", "local"):
        p = os.path.join(OUT, f"memorization_{m}.json")
        if os.path.exists(p):
            summary.setdefault("memorization", {})[m] = json.load(open(p))

    json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
