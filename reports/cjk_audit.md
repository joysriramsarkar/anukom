# CJK Corpus Quality Audit — train_100k (১৪ ডিসেম্বর ২০২৬)

**প্রশ্ন:** mT5 যে 100k মিক্সে ট্রেন হয়েছে, তার CJK (zh/ja/ko→bn) অংশ
আসলে কতটা সঠিক অনুবাদ?

## পদ্ধতি (সীমাবদ্ধতাসহ)

- LaBSE ডাউনলোড এই নেটওয়ার্কে অসম্ভব (HF 401, টোকেন নেই) — তাই cached
  **XLM-RoBERTa-large** mean-pooling + PCA-whitening (256d) ব্যবহার করা
  হয়েছে। Raw cosine অকার্যকর (সব ~0.99, anisotropy)।
- Instrument validation (audited bn-ja 300 ভালো জোড়া বনাম shuffled):
  raw AUC 0.79, centered 0.68, **whitened AUC 0.971** (good median 0.30,
  shuffled median 0.00)। Whitened স্কোরই নিচে ব্যবহৃত।
- Per-language calibration: FLORES devtest-এর known-good জোড়া
  (zh/ja/ko/en, 400 করে) — medians: zh 0.349, ja 0.353, ko 0.374, en 0.391।
- নমুনা: train_100k থেকে seeded 2000 zh + 2000 ja + 2000 ko + 1000 en।
- Manual audit: random 75 zh + 75 ja + 75 ko + 50 en হাতে পড়া
  (AI-assisted বিচার; borderline ±few)।

## স্কোর বণ্টন (whitened cosine)

| ভাষা | Audit median | FLORES-good median | <0.15 অনুপাত | <0.20 অনুপাত |
|---|---|---|---|---|
| en (control) | 0.305 | 0.391 | 10% | 20% |
| zh | 0.122 | 0.349 | 58% | 68% |
| ja | 0.150 | 0.353 | 50% | 63% |
| ko | 0.145 | 0.374 | 52% | 65% |

Mixture অনুমান (good = FLORES বণ্টন, bad = shuffled বণ্টন ধরে):
ভালো জোড়ার অনুপাত ≈ en 0.84–0.95, zh 0.33–0.55, ja 0.40–0.62,
ko 0.37–0.60 (threshold-নির্ভর; আসল bad জোড়া shuffled-এর চেয়ে
বেশি স্কোর পায় বলে এগুলো **upper bound**)।

## Manual বিচার (random নমুনা)

| ভাষা | পুরোপুরি সঠিক | আংশিক/খণ্ড | ভুল (অসম্পর্কিত/বিপরীত) |
|---|---|---|---|
| zh (75) | ~29 (39%) | ~10 (13%) | ~36 (48%) |
| ja (75) | ~30 (40%) | ~15 (20%) | ~30 (40%) |
| ko (75) | ~32 (43%) | ~13 (17%) | ~30 (40%) |
| en (50) | ~40 (80%) | ~6 (12%) | ~4 (8%) |

- সব CJK-এর নিচের স্কোরের নমুনা প্রায় সবই **খণ্ডাংশ-মিসম্যাচ**
  (এক শব্দের নাম/টুকরো বনাম অসম্পর্কিত বাংলা টুকরো) — OPUS mined
  bitext-এর ক্লাসিক শব্দ।
- Borderline (0.20–0.45) মিশ্র: ko-তে বেশিরভাগ সঠিক, zh/ja-তে প্রায় অর্ধেক ভুল।
- en-এর সবচেয়ে কম স্কোরের জোড়াগুলোও বেশিরভাগ **সঠিক** (ছোট আক্ষরিক
  বাক্য) — instrument-এর দৈর্ঘ্য-পক্ষপাতের উদাহরণ; CJK-এর ক্ষেত্রেও
  কিছু সঠিক ছোট জোড়া কম স্কোর পায়, তাই manual বিচারই মূল প্রমাণ।

## উৎস ও ফিল্টার

- train_100k-এর **সব CJK জোড়া একমাত্র `public_bitext`** উৎস থেকে
  (zh 15,000 / ja 14,943 / ko 10,000) — mined bitext।
- en: BPCC seed 9,935 + BPCC daily 916 + public_bitext 49,149।
- খণ্ডাংশ জোড়া (target wc<3) train_100k-এ বিদ্যমান — অর্থাৎ কঠোর
  `filter_cjk_quality` এই মিক্সে প্রয়োগ হয়নি; `filter_pair`-এর
  দৈর্ঘ্য/স্ক্রিপ্ট চেক এসব পেরিয়ে গেছে।

## সিদ্ধান্ত ও সুপারিশ

1. **CJK ডেটা এই অবস্থায় ট্রেনিংয়ের জন্য অনিরাপদ:** train_100k CJK-এর
   প্রায় অর্ধেকই ভুল/খণ্ড জোড়া। এটাই মডেলের hallucination-এর (যেমন
   উদ্ভট সত্তা-নাম) সরাসরি ব্যাখ্যা।
2. পরের রানের আগে CJK ফিল্টার আবশ্যক: whitened-score ≥ ~0.15–0.20
   (FLORES-good-এর ~91–97% ধরে রাখে) + wc≥3 + দৈর্ঘ্য-অনুপাত। train_100k
   CJK-তে এতে ~17–20k জোড়া টিকবে বলে অনুমান (নমুনা থেকে)।
3. বিকল্প/পরিপূরক: teacher-generated (MADLAD) CJK→bn synthetic corpus,
   quality-filtered — master-plan অনুযায়ী।
4. en অংশ বহুলাংশে পরিষ্কার — en-first controlled run-এর যুক্তি সমর্থিত।

স্ক্রিপ্ট: `scripts/audit_cjk_v2.py`, `scripts/audit_cjk_v3.py`;
নমুনা: `reports/_cjk_manual_sample.txt` (gitignored temp)।

## প্রয়োগ: CJK ফিল্টার করা ফাইল

`scripts/filter_cjk_whitened.py` — train_100k-এর সব CJK জোড়া (39,943)
স্কোর করে threshold **0.20** + target wc≥3 প্রয়োগ করা হয়েছে
(একই whitening pool-এ FLORES calibration পুনঃযাচাই:
good keep-rate zh 93.0% / ja 94.3% / ko 94.5%;
shuffled keep-rate 1.3–2.5%)।

| ভাষা | মোট | রাখা | বাদ (score) | বাদ (wc-only) |
|---|---|---|---|---|
| zh | 15,000 | 5,154 (34%) | 9,846 | 0 |
| ja | 14,943 | 5,677 (38%) | 9,266 | 0 |
| ko | 10,000 | 3,603 (36%) | 6,397 | 0 |
| **CJK মোট** | **39,943** | **14,434 (36%)** | | |

- আউটপুট (gitignored, লোকাল): `data/processed/train_100k_cjk_filtered.jsonl`
  এবং পূর্ণ পরিষ্কার মিক্স `data/processed/train_100k_clean.jsonl`
  (en 60,000 অপরিবর্তিত + filtered CJK 14,434 = **74,434** সারি;
  প্রতিটি CJK রেকর্ডে `align_score` যোগ করা)।
- Borderline যাচাই: সবচেয়ে কম স্কোরে রাখা 24 জোড়া (ভাষা প্রতি 8)
  হাতে পড়ে ~17 গ্রহণযোগ্য (~70%) — threshold-সীমান্তে precision;
  সামগ্রিক kept precision এর চেয়ে বেশি হবে বলে অনুমান (~85%+)।
- wc≥3 আলাদাভাবে কোনো জোড়া বাদ দেয়নি (score-ই ছোট খণ্ডাংশ সরিয়েছে)।
