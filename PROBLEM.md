# Is this phrase meant literally? (English idiom disambiguation in context)

## The original statement

Logan Pearsall Smith, *Words and Idioms: Studies in the English Language*
(London: Constable / Boston: Houghton Mifflin, 1925), Chapter V, "English
Idioms".

Smith states the labor bound first (p. 168):

> "Writers on the English language make many references to English idioms,
> but I have not been able to find any complete collection of them, or any
> exhaustive treatment of the subject"

and in the footnote to that sentence, of the four idiom dictionaries then
in print: "none of these is at all complete".

He then states what an idiom *is*, in terms that are exactly the modern
machine-translation failure mode (p. 185):

> "Logical anomalies, phrases in which 'more is meant than meets the ear';
> in which the meaning conveyed by a phrase is other than the meaning of
> the words which compose it — locutions which, if literally translated
> into another language, would have a different signification, or sound
> like nonsense"

and, crucially for this run, that idiomaticity is not a property you can
read off the phrase, because transparency varies (pp. 185-6):

> "Often these figurative idioms are more or less transparent ... But many
> of our most current idiomatic phrases we use with little or no
> consciousness of their original use and signification."

Source scan (public domain): Internet Archive,
https://archive.org/details/rbanms.26629.wordsidioms0000loga_u8o6 .
Public domain: published 1925; Smith died 1946. See DATA-LICENSES.md.

## The bound and the capability

Labor. Smith's own method was to read the Oxford Dictionary end to end and
hand-collect idioms — and he still could not produce a complete list. But
listing the phrases is only half the job. The other half is the one Smith's
transparency remark implies and never attempts: for each *occurrence* of
such a phrase, decide whether it is meant idiomatically or literally.
`at the end of the day` is an idiom; "I leave work at the end of the day"
is not an idiomatic use of it. A list cannot settle that. Only the
surrounding context can, one occurrence at a time.

The candidate capability is **reading context to decide whether a fixed
phrase is being used compositionally or not**.

## Still open

Idiomaticity detection is an active, unsolved task: SemEval-2022 Task 2
was devoted to it, and idiom handling remains a documented failure mode of
both machine translation and LLM comprehension. The corpus used here was
built (2020) precisely because "the meaning of a potentially idiomatic
expression cannot be determined from the expression alone".

## Data

MAGPIE (Haagsma, Bos & Nissim, LREC 2020), **CC-BY 4.0**: 56,622
occurrences of 1,756 potentially idiomatic expression (PIE) types in
British National Corpus sentences, each crowd-labelled *idiomatic* or
*literal*. Filtered release (annotation confidence >= 75%, binary label):
48,395 instances. See DATA-LICENSES.md.

## Items (deterministic, type-balanced)

The design point of this run is that **the phrase itself is worth exactly
nothing**.

- Restrict to idiom types with **>= 3 idiomatic and >= 3 literal**
  instances in the filtered corpus (320 types qualify).
- Sample **100 types** (seeded, deterministic).
- From each type take **one idiomatic and one literal** occurrence.
- 200 items, label 1 = idiomatic.

Because every type contributes exactly one item of each label, any scorer
that looks only at the phrase — a lexicon, a type-level prior, a model
that has memorised which phrases are idioms — scores **AUC 0.500 by
construction**. All available signal is in the surrounding sentences. This
is Smith's transparency problem isolated.

Every scorer, baseline and model alike, sees the same window: the
preceding sentence, the target sentence with the phrase marked `[[ ]]`,
and the following sentence.

## Primary metric, baselines, kill criterion (fixed before any model run)

Primary metric: **ROC-AUC** (idiomatic = 1), chance 0.50, 95% CI by
bootstrap (1000 resamples, seed 0).

Baselines (run first):

- **B1 = type prior.** P(idiomatic | phrase type), estimated from the
  *other* corpus instances of that type. The "know the idiom list, ignore
  the context" scorer. Expected 0.500 — it is the design check, not a
  serious competitor.
- **B3 = surface canonicality.** Added post-hoc; see the Amendment section
  below. Character similarity between the occurring span and the
  dictionary form of the idiom, reading no context at all.
- **B2 = lexical context centroid.** For each type, build an idiomatic and
  a literal context profile from that type's held-out instances (>= 2 of
  each, disjoint from the items), as tf-weighted token bags over the same
  three-sentence window; score an item by cosine(idiomatic profile) −
  cosine(literal profile). This is the competent non-LLM method: real
  in-corpus supervision, per-type, on exactly the text the models see.

Instruments (identical prompt, identical window):

- **M_local** = `qwen2.5:14b` (local, Ollama).
- **M_comm** = `claude-sonnet-5` (commercial, authenticated Claude CLI).

**Kill criterion (fixed now, before any model is run):** the commercial
instrument must reach **AUC >= 0.70**, with a 95% CI excluding 0.50, AND
beat the best deterministic baseline by **>= +0.05 AUC**. If it does not,
the verdict is KILLED-AT-4, stated plainly.

Secondary questions, not part of the kill test: (a) is the frontier call
worth it over the local 14B; (b) measured cost and latency per decision,
which the commercial case in product/COMMERCIAL.md is required to use rather than
assume.

No threshold moves after seeing the model numbers.

## Amendment (disclosed, post-hoc, raises the bar)

Baseline **B3 = surface canonicality** was added *after* the model runs, on
inspecting the composition of the sampled items. MAGPIE records a
`variant_type` for each occurrence, and it is not balanced across labels:
52/100 of the idiomatic items are the phrase in verbatim dictionary form,
against only 20/100 of the literal ones — literal uses are far more often
inflected, split, or otherwise reshaped ("took away their bows" for *take
a bow*). That is a surface cue with no context in it at all, and the
type-balanced design does not neutralise it.

B3 exploits exactly that cue and nothing else: character similarity
between the span as it occurs and the dictionary form of the idiom. It is
reported as a baseline the instruments must also beat.

This is a post-hoc addition and is labelled as one. It **raises** the bar
and cannot lower it: the kill criterion, the primary metric and the
instrument scores are all unchanged, and the commercial instrument had
already failed the criterion against B2 alone before B3 existed.

## Memorization

MAGPIE is public and CC-BY, so both memorization routes are checked.

1. **Type-level recall is worth zero by construction.** A model that has
   memorised the entire MAGPIE idiom inventory, or every idiom dictionary
   ever printed, gains nothing: each type appears once as idiomatic and
   once as literal. B1 measures this directly and must land at 0.500.
2. **Instance-level recall is probed.** For a random 30-item subsample the
   model is asked to reproduce a BNC sentence verbatim, twice: once given
   the *real* document id and sentence number for that sentence (**keyed**
   arm) and once given another probed instance's document id and sentence
   number (**scrambled-key** arm). Both prompts name the same idiom, and
   both replies are scored by bag-of-tokens F1 against the same true
   sentence — so the overlap a model gets merely for writing plausible
   English containing that idiom cancels between the arms. keyed >
   scrambled means the key carried information, i.e. instance-level
   recall; keyed ≈ scrambled means it did not.

Reported in RESULTS.md either way.
