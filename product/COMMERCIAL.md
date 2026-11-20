# Commercial potential

Smith wrote in 1925 that an idiom is a phrase which, "if literally
translated into another language, would have a different signification, or
sound like nonsense". That is a product specification for a translation QA
check, written a century before anyone could build it.

This file is the business case, built only on numbers this run measured.
Where a number is an estimate, it says so.

## What the run licenses us to claim — and what it does not

**Claim.** Deciding *this occurrence* of a fixed phrase is not lexicon
work. A scorer holding the complete idiom inventory scores AUC 0.500
(baseline B1, exactly chance, by construction). Every glossary, term base,
"do-not-translate" list and regex rule in the localization stack is that
scorer. The decision needs a model reading the sentence.

**Do not claim.** That a frontier model does this well. It does not:
`claude-sonnet-5` scored AUC 0.745 against 0.741 for a baseline that never
looks at the sentence — verdict KILLED-AT-4 (`../RESULTS.md`). And part of
the accuracy any model appears to have on this corpus is a surface
artifact (baseline B3), so real-world accuracy is probably lower than the
table suggests.

**The honest product** is therefore a **reviewer-assist / triage** tool
that ranks spans for human attention, not an autonomous gate that rewrites
or blocks. At the measured operating points, between 1 in 5 and 1 in 14
flags is wrong. Sold as triage, that is useful. Sold as a gate, it is a
liability.

## The product: `product/idiomguard.py` (`idiomguard.py` here)

Two stages, and the split is the whole point.

1. **Recall — free, deterministic.** Match text against the MAGPIE
   inventory of 1,756 potentially idiomatic expression types, with
   inflectional and gap tolerance. Costs nothing, catches everything the
   list knows, and is *worth AUC 0.500 on its own*.
2. **Precision — one model call per candidate.** Judge the occurrence in
   context and flag only above the measured operating point.

```
$ python idiomguard.py --model local --text "We should break the ice at the
  offsite. Meanwhile the expedition team spent the morning breaking the ice
  to collect water. Legal wants everything above board, so let us call it a day."

4 candidate span(s); 3 flagged at threshold 0.85 (M_local_qwen14b)

FLAG  p(idiomatic)=0.85  'break the ice'
  ok  p(idiomatic)=0.05  'breaking the ice'      <- same phrase, not flagged
FLAG  p(idiomatic)=0.95  'above board'
FLAG  p(idiomatic)=0.95  'call it a day'
```

The second line is the demo. No list can produce it.

## Who buys it

**Wedge: pre-translation source QA for localization teams.** The buyer is
a localization program manager or MT engineer at a company shipping
content into 10+ locales. They already run automated source checks
(terminology, length, placeholders, banned phrases) before content reaches
MT or translators. Idiomaticity is a known, unhandled failure class in
that pipeline, and it is the class where a literal translation is fluent,
confident and wrong — the kind that survives review and reaches customers.

Why this wedge and not "better MT": it slots into an existing gate, needs
no model retraining, is scoped per-locale-independent (one check on the
source serves every target language), and produces an artifact a human
signs off on. It sells as a line item on an existing QA budget rather than
a replacement for a translation vendor.

Adjacent pulls, in order of nearness: MT post-edit prioritisation (route
segments with flagged spans to human post-edit first), authoring guidance
for global English (flag idioms at write time, before translation exists),
and L2 reading support.

## Unit economics (measured)

Stage-1 candidate density, on 400 BNC sentences that were *not* selected
for containing an idiom: **5.1 model calls per 1,000 words.**

| | claude-sonnet-5 (API) | qwen2.5:14b (local) |
|---|---|---|
| task tokens per call | ~350 in / 5 out | same |
| cost per call | ~$0.0011 (est., list rates) | $0 marginal |
| **cost per 1,000 words** | **~$0.006** (est.) | **$0** |
| latency per call (measured) | 2.18 s median | ~0.9 s |
| accuracy (AUC, measured) | 0.745 | **0.818** |

The per-call cost is the one estimated figure: this run called the model
through the Claude CLI, which carries its own agent system prompt, and
therefore *measured* $0.068 median per call — ~28k cached plus ~9.8k
cache-creation tokens of harness against 2 tokens of task. The $0.0011 is
the same 350-in/5-out task priced at published API rates, which is what a
deployment would actually pay. Both figures are in `../RESULTS.md`; neither
is hidden.

At $0.006 per 1,000 words, a 100,000-word release costs about **$0.60** to
screen. The cost of the check is not the constraint on this business at
any plausible volume. Reviewer time is.

## The product decision the run forces

**Run it locally.** The local 14B is more accurate (AUC 0.818 vs 0.745,
paired ΔAUC −0.073 against the frontier model, CI [−0.138, −0.007],
P(Δ≤0) = 0.982), free at the margin, twice as fast, and — for a
localization buyer screening unreleased product copy — keeps the source
text inside their network, which is frequently a procurement requirement
in its own right.

That inverts the usual assumption and it is the most commercially useful
thing this run produced. The frontier model's specific weakness is
over-flagging: it calls **44%** of literal occurrences idiomatic, against
**20%** for the local model. In a triage tool, false flags are the entire
cost model — they are reviewer minutes.

Precision depends on how many candidate spans really are idiomatic. At the
measured operating points:

| base rate of idiomatic among candidates | local: precision / recall | frontier: precision / recall |
|---|---|---|
| 50% (this evaluation, by construction) | 0.81 / 0.83 | 0.68 / 0.92 |
| 75% (MAGPIE's overall rate) | 0.93 / 0.83 | 0.87 / 0.92 |

The true rate for a *deployed* stage-1 matcher is unmeasured and likely
below 75%, because the matcher is looser than MAGPIE's curated
annotation. Treat the 75% row as optimistic.

## What would have to be true

1. **Reviewers accept the false-flag rate.** Untested. The next thing to
   build is not a better model, it is a 20-document pilot with one
   localization team measuring flags-per-reviewer-hour and caught defects.
2. **The accuracy survives outside MAGPIE.** Baseline B3 shows this corpus
   carries a surface cue that inflates every scorer. Re-measure on text
   from the buyer's own pipeline before quoting any accuracy number to
   them.
3. **The idiom inventory generalises.** 1,756 types is a research corpus,
   not product copy. Coverage on real marketing, UI and support text is
   unmeasured, and stage-1 recall caps the whole system.
4. **The local model holds up.** Its advantage rests on a paired CI whose
   lower bound is −0.002. One replication, on a second corpus.

## What would kill it

- A pilot showing reviewers ignore the flags. Triage tools die of being
  switched off, not of being inaccurate.
- MT vendors handling idioms well enough that the residual defect rate
  does not justify a gate — the check is only worth its reviewer minutes
  if literal-translation errors actually reach production.
- Stage-1 coverage on real product text turning out to be low. A screen
  that misses most idioms cannot be sold as a screen.

## Moat, honestly

There is no model moat: the capability is one prompt, and the run shows a
14B open-weights model does it better than a frontier model. The
defensible assets, if any, are the **evaluation** (a type-balanced set is
the only way to know your detector is not a lexicon in disguise — B1 =
0.500 is the check almost nobody runs, and B3 is the trap almost everybody
falls into), the **inventory** for a customer's actual domain, and the
**pipeline integration**. Sell the QA workflow; the model is a component.

## Licensing note

The idiom inventory shipped with the prototype is MAGPIE, CC-BY 4.0. Any
redistribution must carry the attribution in `DATA-LICENSES.md`. The
underlying sentences come from the British National Corpus; a commercial
deployment should build its inventory from its own or a
commercially-cleared source rather than redistribute BNC-derived text.
