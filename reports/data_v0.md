# Anukom — Data v0 snapshot

Total rows: **7,086,137** across **2** files.

| File | Rows | Src words (mean/p95) | Tgt words (mean/p95) | Ratio p50/p95 | Dup | Tier |
|---|---:|---|---|---|---:|---|
| `data/processed/release_v0_train.jsonl` | 813,648 | 15.1/34.0 | 12.8/29.0 | 0.85/1.33 | 0 | attribution:558,887, sharealike:254,761 |
| `data/processed/research_v0_train.jsonl` | 6,272,489 | 10.5/31.0 | 9.0/28.0 | 0.88/1.33 | 0 | unknown:4,033,499, nc:1,425,863, attribution:558,855, sharealike:254,272 |

## Domains

- `data/processed/release_v0_train.jsonl`: mixed=537,959, encyclopedic=221,109, software=33,652, news=16,504, daily=4,011, education=413
- `data/processed/research_v0_train.jsonl`: web=1,960,318, conversation=1,960,267, mixed=1,949,074, encyclopedic=221,095, news=134,749, software=33,177, speech=9,417, daily=3,981, education=411

## Notes

- Counts are from cleaned interim files; not yet the final training mix.
- NC/unknown tiers must be filtered out of the Apache release mix.
