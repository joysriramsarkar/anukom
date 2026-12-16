# Anukom — Data v1 snapshot

Total rows: **7,652,647** across **2** files.

| File | Rows | Src words (mean/p95) | Tgt words (mean/p95) | Ratio p50/p95 | Dup | Tier |
|---|---:|---|---|---|---:|---|
| `data/processed/release_v1_train.jsonl` | 1,088,301 | 12.1/31.0 | 11.2/27.0 | 0.94/2.66 | 0 | attribution:761,589, sharealike:326,712 |
| `data/processed/research_v1_train.jsonl` | 6,564,346 | 10.2/31.0 | 8.9/28.0 | 0.9/1.5 | 0 | unknown:4,033,499, nc:1,443,158, attribution:761,466, sharealike:326,223 |

## Domains

- `data/processed/release_v1_train.jsonl`: mixed=715,589, encyclopedic=280,674, software=46,038, news=41,576, daily=4,011, education=413
- `data/processed/research_v1_train.jsonl`: mixed=2,126,577, web=1,960,318, conversation=1,960,267, encyclopedic=280,660, news=159,821, software=45,563, speech=26,748, daily=3,981, education=411

## Source languages

- `data/processed/release_v1_train.jsonl`: en=813,648, ja=125,794, zh=76,590, ko=72,269
- `data/processed/research_v1_train.jsonl`: en=6,272,453, ja=133,830, ko=80,839, zh=77,224

## Cross-corpus dedup outputs (2026-12-15)

Exact normalized-pair dedup outputs produced by `scripts/dedup_corpora.py`; details in `reports/cross_corpus_dedup.md` and `data/processed/dedup_summary.json`:

| Output file | Input rows | Unique rows kept | Dup rate | Note |
|---|---:|---:|---:|---|
| `data/processed/en_bn_dedup.jsonl` | 7,922,992 | 7,751,907 | 2.16% | opus + samanantar_bn_clean + bpcc_bn_clean union |
| `data/processed/release_v1_train_clean_dedup.jsonl` | 842,406 | 48,990 | 94.18% | deduped against en→bn union + itself |
| `data/processed/train_v1_balanced_clean_dedup.jsonl` | 538,006 | 10,050 | 98.13% | deduped against en→bn union + release dedup + itself |

The three outputs are mutually disjoint; combined unique rows = **7,810,947** from **9,303,404** input rows (16.04% duplicate). The earlier 7,922,992 en→bn headline was not a unique count.

## Notes

- The table above is the original Data v1 snapshot; later cleaned mixes (`*_clean`) and dedup outputs are measured in `reports/dataset_inventory.md`.
- NC/unknown tiers must be filtered out of the Apache release mix.
