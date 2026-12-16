# Attribution / sources

`bn_parallel_clean_train.jsonl` (814,625 pairs) is a filtered, deduplicated and
13-gram-decontaminated derivative of the following open-licensed corpora, all
obtained via OPUS (https://opus.nlpl.eu):

| Source corpus | License | Pairs kept (src → bn) | Attribution |
|---|---|---:|---|
| Anuvaad Parallel Corpus (OPUS Anuvaad v1) | CC-BY-4.0 | 536,180 (en) | Project Anuvaad (Tarento / ULCA). Licensed under CC-BY-4.0: https://creativecommons.org/licenses/by/4.0/. https://github.com/project-anuvaad/anuvaad-parallel-corpus |
| ALT — Asian Language Treebank (OPUS ALT) | CC-BY-4.0 | 39,373 (en/ja/zh) | NICT ALT; OPUS page lists CC-BY-4.0. |
| WikiMatrix (OPUS WikiMatrix) | CC-BY-SA-4.0 | 239,072 (en/ja/ko/zh) | Schwenk et al., WikiMatrix (ACL 2021); licensed CC-BY-SA-4.0. |

Eval slices in `eval.zip` (FLORES-200 devtest, 200 sentences per language):
FLORES-200 / FLORES+ (Meta AI, NLLB Team), CC-BY-SA-4.0.

Please also cite OPUS: J. Tiedemann, 2012, *Parallel Data, Tools and Interfaces
in OPUS*, LREC 2012.

## Modifications

Sentence pairs were quality filtered (script, length ratio, alignment score,
garbled-Bengali, repetition and entity/number checks), exact-deduplicated, and
13-gram decontaminated against FLORES-200, IN22 and the curated bn-ja eval.
No sentence text was rewritten.

## Excluded from this publication (license reasons)

- **QED** — QCRI license is "research purpose only" (not CC-BY).
- **GNOME / KDE4 / Ubuntu** — GPL (copyleft; incompatible with CC-BY-SA/CC0).
- **Tatoeba** — CC-BY-2.0-FR (ported attribution license, compatibility not verified).
- **Samanantar / GlobalVoices / TED2020 (NC/ND)** — not redistributable under these terms.
- **CCAligned / OpenSubtitles / BPCC** — unclear/unknown source licenses.
- **Curated bn–ja corpus** — AI-generated, license undetermined (kept private).
