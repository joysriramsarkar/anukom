# Anukom BN-JA Good-Quality Corpus — canonical backup (v2: 1,482 pairs)

**File:** `bn_ja_all_by_category.json` — 1,482 Bengali–Japanese paragraph
pairs (1,482 unique BN, 1,482 unique JA) in 26 unified categories.
Each record carries `source_category`, `source_file`, `source_id` and
`source_block` from its origin file.

**Origin:** merged 2026-12-14 from 10 source files previously in
`data/good quality/` (jp-bn.json ×200, bn_ja_pairs_300_399 ×100,
bn_ja_pairs_500_700 ×201, bn_ja_pairs_701_1000 ×300,
bn_ja_pairs_1001_1300 ×300 social-media/tech set, and five
Qwen-generated files ×100 each). One byte-identical duplicate file was
deduplicated; one truncated file contributed its 82 complete pairs;
one duplicate BN paragraph (two JA translations) was reduced to the
second translation. The source files were then deleted locally at the
owner's instruction, so **this dataset and the GitHub repo copy are the
canonical copies**.

**Verification:** six review rounds applied (foreign-script leakage,
grammar/word-choice, factual numbers/names, fluency/register, duplicate
removal, full semantic re-read). See `reports/bn_ja_verification.md`
in the GitHub repo (joysriramsarkar/anukom) for the full audit trail.

**Provenance:** corpus is AI-generated/synthetic in origin (see repo
commit "correct bn-ja corpus provenance"). License recorded as "other"
on Kaggle; treat as project-internal until clarified.
