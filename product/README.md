# idiomguard (product prototype)

Spin-off of the idiom-disambiguation run. Separate from the scientific
result in the repository root: the verdict there is KILLED-AT-4 for the
commercial instrument, and the figures below are an engineering sketch built
on those numbers, not findings.

## What it does

Smith's own definition is a product spec: an idiom is a phrase which "if
literally translated into another language, would have a different
signification, or sound like nonsense". `product/idiomguard.py` is that check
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

See `COMMERCIAL.md` for the ICP and unit economics. Run from this directory:
`python idiomguard.py --candidates-only --text "..."`.
