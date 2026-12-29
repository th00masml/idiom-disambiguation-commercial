# idiom-disambiguation-commercial

> **Correction, 29 December 2026.** The commercial scores below were
> collected through Claude Code (`claude -p`), which adds tens of thousands of
> tokens of its own instructions to every question. Asked the same 200
> questions straight through the API, `claude-sonnet-5` scores **AUC 0.958**
> [0.929, 0.982], not 0.745 (199 usable replies). Two conclusions below no
> longer hold:
>
> - "The local 14B beats the frontier model" is reversed: the local model is
>   behind by 0.138 [0.089, 0.189].
> - The outcome KILLED-AT-4 came from the route, not the model: the gain over
>   the best baseline is +0.216 [0.159, 0.274], where +0.05 was required.
>
> On 900 further MAGPIE sentences asked both ways in December, the same model
> scored 0.907 through the API and 0.712 through Claude Code. Which part of the
> route does the harm is not known. The text and numbers below, and those in
> `RESULTS.md` and `COMMERCIAL.md`, are left as first written. The new replies
> are not in this repository.

`break the ice` is an idiom. "The expedition team spent the morning
breaking the ice to collect water" is not an idiomatic use of it. No list
of idioms can tell those apart — only the sentence around them can.

Logan Pearsall Smith could not finish the list in 1925 ("I have not been
able to find any complete collection of them"), and a complete list would
not have settled the harder question anyway. This run tests whether an LLM
settles it, on 200 occurrences from the MAGPIE corpus, **type-balanced**:
every idiom appears exactly once used idiomatically and once used
literally, so knowing the phrase is worth precisely nothing.

## Outcome: KILLED-AT-4

The commercial instrument (`claude-sonnet-5`) scores AUC 0.745. A baseline
that never reads the sentence — literal uses are simply less canonical in
form — scores 0.741. Gain +0.005, where +0.05 was required.

Two findings outrank the verdict:

- **A scorer holding the complete idiom lexicon scores exactly 0.500.**
  The design forces it. Whatever value there is here is not lookup.
- **The local 14B beats the frontier model**, significantly (ΔAUC −0.073,
  CI [−0.138, −0.007], P(Δ≤0) = 0.982) — and at $0 against $0.079 per
  decision. It clears the preregistered bar the commercial model failed,
  but it was not the preregistered instrument, so it is a hypothesis for
  the next run, not a BUILT.

| method | reads context? | AUC | 95% CI |
|---|---|---|---|
| B1 type prior | no | 0.5000 | [0.422, 0.582] |
| B2 lexical context centroid | yes | 0.7256 | [0.652, 0.789] |
| B3 surface canonicality | no | 0.7406 | [0.671, 0.805] |
| M_comm claude-sonnet-5 | yes | 0.7454 | [0.678, 0.810] |
| M_local qwen2.5:14b | yes | 0.8185 | [0.758, 0.876] |

- Problem, source (Smith 1925, PD), preregistration: `PROBLEM.md`
- Licenses (source PD; MAGPIE CC-BY 4.0): `DATA-LICENSES.md`
- Numbers, diagnostics, memorization probes, limits: `RESULTS.md`
- Business case built on those numbers: `COMMERCIAL.md`

## The commercial angle

Smith's own definition is a product spec: an idiom is a phrase which "if
literally translated into another language, would have a different
signification, or sound like nonsense". `src/idiomguard.py` is that check
— a pre-translation QA screen that flags spans a localization pipeline
must not translate literally.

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

Measured: 5.1 model calls per 1,000 words of ordinary prose, ~$0.006 per
1,000 words at API rates, $0 locally. Sold as reviewer triage, not as an
autonomous gate — at the measured operating points 1 flag in 5 to 1 in 14
is wrong. `COMMERCIAL.md` has the ICP, the unit economics, and the four
things that would have to be true.

## Run it

```
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

# data: MAGPIE (CC-BY 4.0)
curl -L -o data/raw/MAGPIE_filtered_split_typebased.jsonl \
  https://raw.githubusercontent.com/hslh/magpie-corpus/master/MAGPIE_filtered_split_typebased.jsonl

ollama pull qwen2.5:14b
# the commercial instrument uses the authenticated `claude` CLI (no API key)

cd src
python prepare_items.py
python baseline.py                        # B1, B2, B3 — before any model
python score.py local && python score.py comm
python memorization.py local && python memorization.py comm
python report.py
```

Cached model outputs are committed under `outputs/`, so `report.py`
reproduces every number without re-querying either model.

## License

Code and documentation: [PolyForm Strict License 1.0.0](LICENSE). You may read
and run them for noncommercial purposes. Commercial use, redistribution and
derived works need a separate licence from the author: barteknawara@gmail.com.

`data/derived/` and `outputs/` contain material derived from MAGPIE and stay
under CC-BY 4.0, see [`DATA-LICENSES.md`](DATA-LICENSES.md).
