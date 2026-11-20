# Preregistration, run 2 (DRAFT: commit before any run-2 model call)

Status: nothing in this file has been scored. Baselines on the matched set
were computed first (allowed: they read no model). The preregistration only
counts if this file is committed before `score.py ... matched` is run.

## Hypothesis (reformulated)

Run 1 found `qwen2.5:14b` at AUC 0.818 vs 0.745 for the frontier model, with
a paired CI against the best baseline whose lower bound was -0.002. That was
a secondary observation on a set where a form-only baseline (B3) already
scored 0.741. Run 2 asks the narrower question:

> H1: on items matched on idiom type, MAGPIE `variant_type` AND surface
> canonicality, `qwen2.5:14b` reading the sentence beats the best
> context-aware baseline by at least 0.05 AUC.

The matching removes the run-1 confound by construction: B1 = B3 = 0.5000 on
the matched set (verified, `outputs/scores_B*_matched.json`). B2 (lexical
context centroid) is the baseline to beat: 0.6234 on this set, CI
[0.593, 0.655].

## Amendment 1 (2026-11-20, before any run-2 model call): stronger baseline

`src/baseline_strong.py` adds two supervised context-only baselines, trained
on profile instances only, L2 strength chosen by cross-validation inside the
profiles (the items were not used to choose anything):

| baseline | matched-set AUC | type-cluster 95% CI |
|---|---|---|
| B2 lexical centroid | 0.6234 | [0.593, 0.655] (iid) |
| **B4a global logistic regression** | **0.6834** | [0.653, 0.713] |
| B4b global + type-specific words | 0.6754 | [0.650, 0.700] |

Cross-validated within-type AUC inside the profiles was higher (0.71 to
0.73), so matching on form and variant makes the items harder than the
training distribution; that gap is expected, not hidden.

The primary comparator in H1 is therefore the best of B2, B4a, B4b by AUC
on the matched items (currently B4a, 0.683), chosen by this rule now and not
revisited after model scores exist. Taking the maximum of three can only
raise the bar. Consequence: H1 passes only if `qwen2.5:14b` reaches about
0.733 or more on the matched set. Run 1's 0.818 came from a set that still
carried the form cue, so it does not imply this.

## Instruments

- Local: `qwen2.5:14b`, Ollama, temperature 0, seed 7. Digest recorded with
  `record_env.py`.
- Commercial: direct Messages API, temperature 0, `max_tokens` 8, the same
  short system prompt and user prompt as run 1 (`score.py api matched`). No
  agent harness. Model id recorded in `environment_run2.json`. The run-1 CLI
  numbers are not reused.

## Data

`data/derived/items_matched.jsonl`: 1,172 items = 586 pairs, at most 2 pairs
per type, 414 types. Each pair: same type, same `variant_type`, same `canon`
value (3 dp), one idiomatic and one literal. Items whose span lacks the
idiom's words (`flag_items.py`, plus the hand-listed `42891`) were excluded
before sampling. Seed 20261120.

## Primary test

dAUC = AUC(M_local) - AUC(B2) on the matched set; 95% CI from a bootstrap
that resamples TYPES (clusters), 2,000 draws. Pass if dAUC >= 0.05 and the
CI lower bound > 0. Otherwise H1 is not supported; no alternative baseline
or subset is substituted afterwards.

## Secondary tests (reported regardless)

1. M_api vs M_local, paired dAUC with the same cluster bootstrap.
2. M_api vs B2, same pass rule as the primary.
3. Each model on the 586 pairs split by `variant_type == identical` vs the
   rest.

## Power and its limits

`power.py` on run-1 scores gives a paired SE of dAUC of ~0.041 at n = 200
(model vs B3). Scaling by sqrt(200/n), detecting dAUC = 0.05 at 80% power
needs ~1,050 items; the proposed "all 320 types, one pair each" (640 items)
gives only ~60% power. n = 1,172 gives ~84%.

Caveats, stated rather than hidden: the SE comes from model-vs-B3 on run-1
items, not model-vs-B2 on matched items; items from one type are not
independent, so the cluster bootstrap CI will be wider than the iid figure;
and 2 pairs per type is a design choice, not a tested optimum. Re-estimate
the SE from the baselines-plus-one-model scores before the confirmatory
claim, and report the realised power.

## Not claimed

No claim about why the frontier model underperforms (run 1 did not
establish a mechanism). No product claim: see `product/`.
