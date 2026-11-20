# idiom-disambiguation-commercial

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
- Product prototype and business case (separate): `product/`

## Product spin-off

The product prototype (`idiomguard`) and its business case are kept apart
from the scientific result, in `product/`. Nothing there is evidence for or
against the hypothesis tested here.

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
python record_env.py run1                 # versions + Ollama digest, after scoring
```

Run 2 design (preregistered in `PREREG-run2.md`, not yet scored):

```
python flag_items.py                      # distant-match flags -> item_flags.json
python power.py                           # sample-size / sensitivity from cached scores
python build_matched.py                   # canonicality-controlled set (B3 = 0.500)
python baseline.py matched
python baseline_strong.py                 # B4a/B4b supervised context baselines (~8 min, numpy)
python score.py local matched && ANTHROPIC_API_KEY=... python score.py api matched
```

Cached model outputs are committed under `outputs/`, so `report.py`
reproduces every number without re-querying either model.
