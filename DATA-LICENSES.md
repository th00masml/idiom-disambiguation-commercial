# Data licenses

This file covers data and models. Code and documentation are under the
PolyForm Strict License 1.0.0, see `LICENSE`.

## 1. Source book (public domain)

Logan Pearsall Smith, *Words and Idioms: Studies in the English Language*
(London: Constable; Boston: Houghton Mifflin, 1925). Public domain
(published 1925; author d. 1946 — expired in both the US pre-1929 rule and
life+70). Scan:
https://archive.org/details/rbanms.26629.wordsidioms0000loga_u8o6
Used only for the quoted problem statement (Ch. V, pp. 168, 185-6).

## 2. Dataset (CC-BY 4.0)

MAGPIE: A Large Corpus of Potentially Idiomatic Expressions. Hessel
Haagsma, Johan Bos, Malvina Nissim (LREC 2020). **CC-BY 4.0** (LICENSE
file in the distribution repository).

- Repository: https://github.com/hslh/magpie-corpus
- Paper: http://www.lrec-conf.org/proceedings/lrec2020/pdf/2020.lrec-1.35.pdf
- File used: `MAGPIE_filtered_split_typebased.jsonl` (48,395 instances,
  annotation confidence >= 75%, binary idiomatic/literal labels).
- Underlying sentences are drawn from the British National Corpus; MAGPIE
  redistributes them with its sense annotations under CC-BY 4.0, and this
  project uses them only in that form and quantity (200 sampled sentences
  plus per-type context profiles).
- Attribution: Haagsma, H., Bos, J., & Nissim, M. (2020). MAGPIE
  (CC-BY 4.0). Derived files here (`data/derived/`, `outputs/`) are shared
  under CC-BY 4.0.

## 3. Models

- `qwen2.5:14b` via Ollama (local). Temperature 0, seed 7, deterministic.
- `claude-sonnet-5` via the authenticated Claude CLI (`claude -p`), OAuth
  session, **no API key**. Single-sample (the CLI exposes no temperature);
  raw outputs and per-call cost/latency cached under `outputs/` so every
  number recomputes without re-querying.

`claude-sonnet-5` (not the newer Opus tier) is used deliberately: it is the
instrument the sibling runs in this repository used, so the
commercial-vs-local comparison stays comparable across LEDGER entries.

## 4. Idiom inventory used by the product prototype

`src/idiomguard.py` matches text against the MAGPIE idiom type inventory
(1,756 phrases), which is part of the CC-BY 4.0 dataset above. Any
redistribution of that inventory must carry the MAGPIE attribution.

## Not committed

- `data/raw/MAGPIE_filtered_split_typebased.jsonl` (~45 MB) — CC-BY and
  re-downloadable from the URL above.
- `data/derived/profiles.jsonl` (~3 MB, 6,562 three-sentence BNC windows
  used only as baseline B2's supervision) — regenerated in seconds by
  `prepare_items.py`. Kept out of the repository to avoid redistributing
  more BNC-derived text than the work requires.

Committed: `data/derived/items.jsonl` (the 200 evaluated items) and
`outputs/` (cached model replies, per-call cost and latency, scores). Those
are what make every number reproducible without re-querying either model.
Regenerating baselines additionally needs the raw file above.
