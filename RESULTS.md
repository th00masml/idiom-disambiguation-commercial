# Results

Run date: 2026-08-10. Instruments: `qwen2.5:14b` (local, Ollama) and
`claude-sonnet-5` (commercial, via the authenticated Claude CLI, no API
key). Every number recomputes from cached outputs in `outputs/` without
re-querying either model.

## Verdict: KILLED-AT-4

The commercial instrument does not clear the preregistered bar. It scores
AUC 0.745 against a best deterministic baseline of 0.741 — a gain of
**+0.005**, where +0.05 was required. The baseline it fails to beat reads
no context at all.

Two things came out of the run that are worth more than the verdict:

1. **A scorer that never looks at the context gets AUC 0.741** on this
   task, because literal uses of an idiom are systematically less
   canonical in form than figurative ones. That is a confound in the
   corpus, not a capability, and it was invisible until the items were
   inspected. It is now baseline B3.
2. **The local 14B model beats the frontier model**, significantly:
   ΔAUC −0.073, 95% CI [−0.138, −0.007], P(Δ≤0) = 0.982. The frontier
   call is not merely unnecessary here; it is worse, at ~$0.079 per
   decision against ~$0.

## The numbers

200 items: 100 idiom types, each contributing exactly one idiomatic and
one literal occurrence. Type-balanced by construction, so knowing the
phrase is worth nothing.

| method | reads context? | AUC | 95% CI |
|---|---|---|---|
| B1 type prior | no | 0.5000 | [0.422, 0.582] |
| B2 lexical context centroid | yes | 0.7256 | [0.652, 0.789] |
| **B3 surface canonicality** | **no** | **0.7406** | [0.671, 0.805] |
| M_comm claude-sonnet-5 | yes | 0.7454 | [0.678, 0.810] |
| M_local qwen2.5:14b | yes | 0.8185 | [0.758, 0.876] |

**Design check.** B1 = 0.5000 exactly. A scorer holding the complete idiom
lexicon — every dictionary Smith complained was incomplete, plus every
idiom a frontier model has memorised — scores chance. Whatever the models
are doing, it is not phrase lookup.

**Primary (commercial vs best baseline).**
- gain over B3 = **+0.005** (needed +0.05)
- paired ΔAUC (M_comm − B3) = +0.005, 95% CI [−0.081, +0.090],
  P(Δ≤0) = 0.443 — indistinguishable from a scorer that ignores the
  sentence.
- against the weaker context baseline B2 it is also short: ΔAUC +0.020,
  CI [−0.074, +0.115], P(Δ≤0) = 0.333.
- VERDICT: **KILLED-AT-4**.

**Secondary, not the preregistered test.** The local model clears the same
thresholds: AUC 0.818, CI excludes 0.50, gain over B3 = +0.078, paired
ΔAUC +0.078 with CI [−0.002, +0.161], P(Δ≤0) = 0.029. The lower bound
touches zero, so this is suggestive, not settled — and it was not the
preregistered instrument. Treating it as a BUILT would be moving the
goalpost after seeing the numbers. It is instead the hypothesis a next run
should preregister.

## Why the frontier model loses

Not calibration and not ties. Both models tie ~18-19% of positive-negative
pairs; AUC is rank-based, so a uniform bias would not cost it anything.
The difference is where the errors sit:

| | flags a LITERAL use as idiomatic (p≥0.5) | catches a genuine idiom (p≥0.5) |
|---|---|---|
| claude-sonnet-5 | **44%** | 92% |
| qwen2.5:14b | **20%** | 83% |

Sonnet-5 finds more idioms and pays for it with more than twice the false
alarm rate on literal uses. Its mean score on literal occurrences is 0.412
against qwen's 0.263, and its confident bucket is dirtier: of the 85 items
it scored 0.85, 25 are literal; of the 92 qwen scored 0.95, 18 are.

Some concrete misses, all gold-labelled literal:

```
sonnet=0.95 qwen=0.05  [under fire]   ... great bravery advancing under heavy enemy fire
sonnet=0.90 qwen=0.05  [do the trick] Oh, it was doing tricks and it was so
sonnet=0.85 qwen=0.05  [take a bow]   I retained my archers but took away their bows and arrows
```

The obvious reading is that the stronger model has the stronger idiom
prior and lets it override the sentence. That reading is **not
established** by this run: the direct test — does a model score a type's
literal occurrence higher when that type is usually idiomatic in the
corpus? — gives r = +0.14 for sonnet and +0.11 for qwen, weak and
near-identical. The behaviour is real; the mechanism is not demonstrated.

## Memorization

MAGPIE is public and CC-BY. Both routes are checked and both are clean.

- **Type-level: worth 0.500 by construction**, and measured — B1 = 0.5000.
- **Instance-level: probed** (30 items, two arms; the keyed arm gets the
  real BNC document id and sentence number, the scrambled arm gets another
  item's, and both are scored against the same true sentence so that
  "writes plausible English containing the idiom" cancels):

| model | keyed F1 | scrambled-key F1 | delta | near-exact recall |
|---|---|---|---|---|
| claude-sonnet-5 | 0.113 | 0.106 | **+0.008** | 0 / 30 |
| qwen2.5:14b | 0.216 | 0.207 | **+0.009** | 0 / 30 |

The corpus key carries no information for either model. Neither has these
sentences memorised; the scores are computed from the shown context.

## Cost and latency (measured, not assumed)

Per commercial decision, from the CLI's own telemetry over all 200 calls:

| | value |
|---|---|
| cost per call, median | $0.068 |
| cost per call, mean | $0.079 |
| total for the run | $15.81 |
| latency, median | 2.18 s |
| unparsed replies | 0 / 200 |

**This is the price of the harness, not of the task.** The Claude CLI
carries its own agent system prompt: median 2 input tokens and 5 output
tokens of actual task content, against ~28k cached and ~9.8k
cache-creation tokens of harness. The task itself is roughly 350 input and
5 output tokens — on the order of $0.001 per call at published API rates,
about seventy times less. Any deployment would call the API directly.
`product/COMMERCIAL.md` uses the API figure and says so; the $0.079 is reported
here because it is what this run actually spent.

The local model: $0 marginal, ~0.9 s per decision on the same hardware,
0/200 unparsed.

## Reproduce

```
cd src
python prepare_items.py
python baseline.py                        # B1, B2, B3 — run before any model
python score.py local && python score.py comm
python memorization.py local && python memorization.py comm
python report.py
```

## Post-hoc: scores where the form cue is switched off (exploratory)

Not preregistered; run after seeing run 1, so it is a hypothesis for run 2,
not a finding. `src/exp_form_controlled.py`, cached scores only. Pair
AUC = P(score of the idiomatic use > score of the literal use) within a
type. Of the 100 pairs, 34 are ones where B3 gives no help (tie or points
the wrong way, selected on form alone, not on any model output):

| pairs | n | B3 | B2 | claude-sonnet-5 | qwen2.5:14b |
|---|---|---|---|---|---|
| B3 favours the idiomatic use | 66 | 1.000 | 0.758 | 0.833 | 0.818 |
| B3 useless (tie or wrong way) | 34 | 0.309 | 0.735 | **0.632** [0.49, 0.78] | **0.809** [0.69, 0.91] |

Qwen is flat across the two groups. Sonnet drops by 0.20 and its interval
reaches 0.49. Local minus commercial on the 34 pairs: +0.176, CI
[+0.044, +0.324]. So part of the commercial score in run 1 may have been the
form cue, while the local model reads the sentence. n = 34, one subgroup cut,
CIs by bootstrap over types: this is the reason run 2 matches on form up
front, not evidence on its own.

## Limits

- 200 items, English only, one corpus, one genre mix (BNC).
- The commercial instrument is single-sample through a coding-agent CLI
  with no temperature control and a large fixed system prompt of its own.
  That is a real confound in the commercial-vs-local comparison and cannot
  be ruled out from this run; an API call with temperature 0 is the honest
  rerun.
- The local model's advantage rests on a paired CI whose lower bound is
  −0.002. It needs replication before it means anything.
- B3 shows the item set is contaminated by a surface cue. The clean
  version of this experiment matches idiomatic and literal occurrences on
  `variant_type` as well as on type, which would cost most of the sample.
  That is the experiment to run next, and it is bigger than one run.
- Some MAGPIE spans are distant variants where the phrase is arguably not
  present at all ("took away their bows" for *take a bow*). This is noise
  for every scorer, not just the models.
