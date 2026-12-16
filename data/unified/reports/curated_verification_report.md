# Curated Bengali–Japanese corpus — semantic verification report

- Total canonical pairs verified one-by-one: **3,481**
- Categories: **very_good 3,014** (86.58%), **medium 377** (10.83%), **rejected 90** (2.59%)
- Input files merged: curated v2 (1,482) + 9 new batches (1,999 unique pairs; 2 exact duplicates skipped; 100 original-ID collisions resolved with fresh canonical IDs).

## Outputs

- All rows with verification fields: `data/unified/curated/ja-bn/curated_ja_bn.jsonl`
- Category folders: `data/unified/curated/ja-bn/by_quality/{very_good,medium,rejected}/curated_ja_bn.jsonl`
- Machine summary: `data/unified/reports/curated_verification_summary.json`

## Method

- Each pair was judged individually in 24 chunks (150 pairs/chunk, last chunk 31) against strict semantic rubric:
  `very_good` = full meaning preserved, fluent natural Bengali, no omission/addition/error;
  `medium` = core meaning preserved but minor non-fatal nuance/fluency/register issues;
  `rejected` = meaning changed/mistranslated, wrong number/name/negation, significant omission/addition,
  unreadable, repetition, or foreign-script/word contamination.
- Deterministic QA checks (`scripts/auto_qa_curated.py`) independently flagged script, foreign-language,
  number-glyph, length-ratio, quote-balance, whitespace, and duplicate anomalies.
- 5 rows with hard foreign-script/word contamination were standardized to `rejected` (details in summary JSON);
  124 rows whose Japanese side ends with Bengali danda `।` instead of `。` were standardized from `very_good` to `medium`.

## Counts by source file

| Source file | Total | very_good | medium | rejected |
|---|---:|---:|---:|---:|
| `Qwen_json_20261215_m08np10o8.json` | 100 | 80 | 5 | 15 |
| `Qwen_json_20261215_s9lsdctof.json` | 101 | 82 | 4 | 15 |
| `bn_ja_pairs_1301_1600.json` | 300 | 273 | 26 | 1 |
| `bn_ja_pairs_1601_1900.json` | 300 | 279 | 21 | 0 |
| `deepseek bn-jp.json` | 299 | 275 | 12 | 12 |
| `deepseek_json_20261215_78a84d.json` | 500 | 331 | 131 | 38 |
| `deepseek_json_20261215_b7586b.json` | 199 | 186 | 7 | 6 |
| `deepseek_json_20261215_bca247.json` | 100 | 14 | 86 | 0 |
| `gpt bn-jp.json` | 100 | 89 | 11 | 0 |
| `v2` | 1482 | 1405 | 74 | 3 |

## Top verification issues

| issue | count |
|---|---:|
| `foreign_script` | 278 |
| `punctuation` | 213 |
| `nuance` | 81 |
| `mistranslation` | 74 |
| `latin_leak` | 42 |
| `awkward` | 37 |
| `addition` | 32 |
| `omission` | 30 |
| `source_error` | 20 |
| `grammar` | 15 |
| `cjk_in_bn` | 15 |
| `foreign_arabic` | 12 |
| `number` | 4 |
| `foreign_hangul` | 4 |
| `negation` | 3 |
| `foreign_devanagari` | 3 |
| `register` | 3 |
| `word_choice` | 2 |
| `meaning_change` | 1 |
| `tense` | 1 |
| `name` | 1 |
| `low_bn_script` | 1 |

## Rejected examples (first 25)

- id 186 (`v2`, orig 186): শেষ বাক্যে 'মূল ভাষা' বলা হয়েছে; মূল অর্থ অনূদিত ভাষাতেই লেখা মনে হওয়া—ধারণাটি উল্টে গেছে।
- id 693 (`v2`, orig 693): «একই তারিখে» (same date)-এর বদলে «এক তারিখে» লেখা হয়েছে, যার অর্থ «১ তারিখে»; মূল অর্থ ও তথ্য বিকৃত।
- id 1065 (`v2`, orig 1065): মাঝের বাক্যে ভুল অনুবাদ: অপেক্ষার দিন স্মৃতি হবে বলা হয়েছে, অথচ মূল অর্থ আজকের সাধারণ দিনই স্মরণীয় হবে।
- id 1486 (`Qwen_json_20261215_m08np10o8.json`, orig 2003): Japanese side is contaminated with Latin ‘finally’ and Chinese ‘人們’.
- id 1492 (`Qwen_json_20261215_m08np10o8.json`, orig 2009): English ‘everywhere’ left in Latin script inside Bengali sentence.
- id 1493 (`Qwen_json_20261215_m08np10o8.json`, orig 2010): English ‘seal’ left in Latin script instead of Bengali ‘সিল/মুদ্রা’.
- id 1500 (`Qwen_json_20261215_m08np10o8.json`, orig 2017): Chinese character ‘长’ leaked into Bengali text (‘চেয়ে长 হয়’).
- id 1508 (`Qwen_json_20261215_m08np10o8.json`, orig 2025): জাপানি অংশে সরলীকৃত চীনা অক্ষর '马' (兵马俑); উৎস দূষিত।
- id 1513 (`Qwen_json_20261215_m08np10o8.json`, orig 2030): বাংলা বাক্যে ইংরেজি শব্দ 'decisive' অনুপ্রবিষ্ট; ভাষা দূষিত।
- id 1533 (`Qwen_json_20261215_m08np10o8.json`, orig 2050): বাংলায় দেবনাগরী 'कई' অনুপ্রবিষ্ট ('কয়েক' হওয়া উচিত); স্ক্রিপ্ট লিক।
- id 1537 (`Qwen_json_20261215_m08np10o8.json`, orig 2054): জাপানি অংশে ইংরেজি 'remained' অনুপ্রবিষ্ট; উৎস দূষিত।
- id 1539 (`Qwen_json_20261215_m08np10o8.json`, orig 2056): জাপানি বাক্যে চীনা ধাঁচের '勝利的あと' (অস্বাভাবিক); ভাষা লিক।
- id 1541 (`Qwen_json_20261215_m08np10o8.json`, orig 2058): বাংলায় ইংরেজি 'already' অনুপ্রবিষ্ট; ভাষা দূষিত।
- id 1558 (`Qwen_json_20261215_m08np10o8.json`, orig 2075): বাংলায় ইংরেজি 'decisive' অনুপ্রবিষ্ট; ভাষা দূষিত।
- id 1560 (`Qwen_json_20261215_m08np10o8.json`, orig 2077): জাপানি অংশে চীনা শব্দ '日期' (তারিখ) অনুপ্রবিষ্ট; উৎস দূষিত।
- id 1562 (`Qwen_json_20261215_m08np10o8.json`, orig 2079): বাংলায় ইংরেজি 'promulgated' অনুপ্রবিষ্ট; ভাষা দূষিত।
- id 1566 (`Qwen_json_20261215_m08np10o8.json`, orig 2083): জাপানি অংশে চীনা '半个' (সরলীকৃত '个') অনুপ্রবিষ্ট; উৎস দূষিত।
- id 1572 (`Qwen_json_20261215_m08np10o8.json`, orig 2089): সংখ্যা ভুল: জাপানি '一億' = ১০ কোটি, বাংলা 'কোটি' = ১ কোটি।
- id 1588 (`Qwen_json_20261215_s9lsdctof.json`, orig 2105): বাংলায় ইংরেজি 'today' অনুপ্রবিষ্ট; ভাষা দূষিত।
- id 1590 (`Qwen_json_20261215_s9lsdctof.json`, orig 2107): '大量死' (বিপুল মৃত্যু) অনূদিত হয়েছে 'গণহত্যা' হিসেবে; অর্থ পরিবর্তন।
- id 1598 (`Qwen_json_20261215_s9lsdctof.json`, orig 2115): জাপানি অংশে চীনা '新的な' (নতুন) অনুপ্রবিষ্ট; উৎস দূষিত।
- id 1608 (`Qwen_json_20261215_s9lsdctof.json`, orig 2125): জাপানি অংশে চীনা অক্ষর/শব্দ '用它い' অনুপ্রবিষ্ট; উৎস দূষিত।
- id 1613 (`Qwen_json_20261215_s9lsdctof.json`, orig 2130): জাপানি অংশে চীনা রূপ '欧洲' (জাপানি '欧州/ヨーロッパ'); উৎস দূষিত।
- id 1628 (`Qwen_json_20261215_s9lsdctof.json`, orig 2145): বাংলায় ইংরেজি 'East India' অনুপ্রবিষ্ট; ভাষা দূষিত।
- id 1631 (`Qwen_json_20261215_s9lsdctof.json`, orig 2148): '外からの支え' (buttress) অনূদিত 'বাইরের ঠেকনা' (ঠিকানা) হিসেবে; অর্থ ভুল।
