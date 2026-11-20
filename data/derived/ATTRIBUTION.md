# Attribution for derived data

The files in this directory (`items.jsonl`, `items_matched.jsonl`,
`item_flags.json`) and the model outputs in `../../outputs/` contain
sentences, idiom types, labels and annotations taken from, or computed on,
MAGPIE:

> Haagsma, H., Bos, J., & Nissim, M. (2020). MAGPIE: A Large Corpus of
> Potentially Idiomatic Expressions. *Proceedings of LREC 2020*, 279-287.
> https://github.com/hslh/magpie-corpus (CC-BY 4.0)

Sentences originate in the British National Corpus. Changes made here:
sampling and pairing of instances, a `canon` field (surface similarity of the
span to the dictionary form), flags for distant matches, and
(in `../../outputs/`) model scores. No endorsement by the MAGPIE authors is
implied.

These derived files are released under CC-BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Reuse must keep this notice.
`profiles*.jsonl` (more BNC-derived text) is regenerated locally and is not
committed.
