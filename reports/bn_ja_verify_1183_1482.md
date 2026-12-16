# Verification of newly added pairs 1183–1482

**Date:** 2026-12-15
**Input:** `data/good quality/bn_ja_all_by_category.json` (pairs added from `bn_ja_pairs_1001_1300.json`)
**Output tag:** `data/good quality/bn_ja_all_by_category_v2.json`

## Scope and method

- Target: ids **1183–1482** (300 pairs, category `সামাজিক মাধ্যম ও প্রযুক্তি`; sources: হোয়াটসঅ্যাপ=50, ফেসবুক=50, টেলিগ্রাম=50, ইউটিউব=50, সামাজিক মাধ্যম=50, প্রযুক্তি=50).
- The previously verified pairs **1–1182** (1182) are preserved with `verified: true` and `verify_issues: []`.
- Automated checks reuse the verification logic from `scripts/_verify_all_bn_ja.py`: structure, empty/whitespace/newline, duplicate detection, script checks, length-ratio sanity, number/entity preservation, quote/bracket balance, final punctuation, and foreign-script detection.

## Summary

| Check | Result |
|---|---|
| Pairs checked | 300 / 300 |
| Structure (required fields, non-empty, no stray whitespace/newline) | 300 / 300 pass |
| Bengali script in `bn` side (fraction of chars; min 0.750) | 300 / 300 pass |
| Japanese script in `ja` side (fraction of chars; min 0.696) | 300 / 300 pass |
| Length ratio `ja/bn` (min 0.395, median 0.535, max 0.767; sanity band 0.25–1.00) | 300 / 300 pass |
| Exact duplicate `bn` / `ja` / pair (within the 300 or against ids 1–1182) | 0 duplicate rows |
| Quote/bracket balance | 300 / 300 pass |
| Final sentence punctuation | 300 / 300 pass |
| Foreign scripts in wrong side | 300 / 300 pass |
| Numeric glyph preservation | 271 / 300 exact digit match; 29 Bengali number-word forms, all semantically matching (non-fatal) |
| Latin/entity tokens | 29 pairs contain Latin tokens in `ja`; all are platform/product names with Bengali transliterations; 0 Latin tokens in `bn` |
| Sentence-count parity | 293 / 300 equal; 7 split/join differences (non-fatal) |

## Rejected ids

**None (0 rejected).** All 300 pairs passed the hard automated checks and were tagged `verified: true`, `verify_issues: []`.

## Non-fatal notes

- **Number representation (29 pairs):** Japanese uses Arabic digits while Bengali spells the same numbers in words (e.g. id 1192 `11時` ↔ `এগারোটা`; id 1360 `10万人` ↔ `এক লক্ষ`; id 1359 `30分`/`5分` ↔ `আধ ঘণ্টা`/`পাঁচ মিনিট`). Manually checked: all 29 preserve the numbers. ids: 1192, 1198, 1211, 1216, 1224, 1225, 1226, 1233, 1251, 1270, 1275, 1293, 1313, 1317, 1321, 1334, 1344, 1350, 1353, 1359, 1360, 1362, 1363, 1384, 1396, 1402, 1410, 1453, 1479.
- **Sentence boundary differences (7 pairs):** ids 1186, 1223, 1272, 1278, 1403, 1413, 1446; normal Japanese/Bengali sentence splitting/joining, no content loss.
- **Latin/entity tokens:** WhatsApp, Facebook, Telegram, YouTube, Instagram, LinkedIn, TikTok, Reddit, Pinterest, Discord, Snapchat, Threads, LINE, SNS, Wi-Fi, OS, QR, AI; all correspond to the Bengali transliteration/name in `bn`. Mixed token `3D` (id 1453) also matches `থ্রি-ডি`. No Latin strings leaked into `bn`.
- **Register:** 197/300 pairs contain polite です/ます endings; casual dialogue items are consistent with the casual Bengali register.
- **Caveat:** verification for ids 1183–1482 is automated (plus the manual inspection of flagged number/entity cases), not a full human-line-by-line review like the earlier review pass.

## Decision

- Verified: **300/300**; rejected: **0**; kept in corpus: **300/300** (no pairs deleted).
- Canonical v2 file: `data/good quality/bn_ja_all_by_category_v2.json` (original `bn_ja_all_by_category.json` left untouched; every pair tagged with `verified` and `verify_issues`; categories preserved, lists sorted by id).
