# Anukom — বর্তমান অবস্থা

**তারিখ:** ২২ ডিসেম্বর ২০২৬  
**ফেজ:** P1 — COMET বেসলাইন স্থাপিত; ৫০০k রান2 মূল্যায়িত; license-clean রিলিজ ট্র্যাক প্রস্তুত

## সর্বশেষ (২২ ডিসেম্বর)

- **৫০০k run2 (research-only) মূল্যায়ন:** ৮০০-বাক্যের FLORES+ subset (NFC): ALL COMET **0.6420**, chrF++ **21.27**, BLEU **2.21**; NLLB zero-shot COMET **0.8139**। বিস্তারিত: `reports/comet_500k_run2_4000.md`, `reports/diagnosis_run2.md`।
- **লাইসেন্স-নিরাপদ রিলিজ ট্র্যাক শুরু:** ৫০০k research অ্যাডাপ্টার/ডেটা (Samanantar CC-BY-NC, BPCC/unknown, AI-gen) রিলিজে নয়। `scripts/prepare_sft_release_clean.py` দিয়ে ১৫৪,১৪০ license-clean row (Anuvaad+ALT+WikiMatrix; train ১৫১,০৫৭ / dev ৩,০৮৩) তৈরি; `scripts/train_release_clean.py` বেস mT5-base থেকে নতুন LoRA-র জন্য প্রস্তুত। বিস্তারিত: [`release_clean_plan.md`](release_clean_plan.md), `MODEL_CARD.md`, `NOTICE`, `ATTRIBUTION.md`।
- **Kaggle রিলিজ প্রস্তুতি:** `joysriramsarkar/anukom-data-release-clean`-এ prebuilt split (`sft_release_clean_v1*.jsonl`) আপলোড সম্পন্ন; `kaggle/kernel-release-clean/` স্মোক-টেস্টেড (CPU, ১ step) — license/nukta hard-fail, research checkpoint resume নিষিদ্ধ; quota ফিরলে (২৬ ডিসেম্বর) পুশ করার জন্য প্রস্তুত।
- **বাকি AI-জেনারেটেড CJK চাঙ্ক যাচাই (২২ ডিসেম্বর):** ja ১,০১,৮০০ + ko ১০,০০০ সারি `gemini-decision-2` দিয়ে (ফ্রি multikey): `very_good` **৫৭,১৬৩** | `medium` **৩৩,৩৭৫** | `rejected` **২১,২৬২**; ja-র ১,৫০০ সারি (৩ chunk) ফ্রি-টিয়ার 429-এর কারণে বাকি। ইনপুট/ম্যানিফেস্ট: `data/unified/verification_large/cjk_unverified/`। **en→bn low-tier স্যাম্পল** (২০,০০০): `very_good` মাত্র ৪০৪ (২.০%), `rejected` ১৯,৩০৫ (৯৬.৫%) — তাই বাকি ১৬.২ লাখ না চালানোর পরামর্শ।
- **gold ডেটাসেট v1:** verified `by_quality/very_good` (en-bn + CJK) থেকে confidence ≥0.85, QA-flag, license, 13-gram decontam ও dedup ফিল্টার দিয়ে **৬,৩৭,৯৭৪ সারির research gold** (`data/gold/gold_v1_research.jsonl`: en ৫,৭৮,৬২৩ · ja ২৭,৩৯৮ · ko ১৫,৭৪৫ · zh ১৬,২০৮) এবং তার মধ্যে **৫৪,৫৭৭ সারির release-eligible subset** (`gold_v1_release.jsonl`, শুধু CC-BY-4.0/CC-BY-SA-4.0)। স্ক্রিপ্ট `scripts/build_gold.py`, সারসংক্ষেপ `reports/gold_v1_summary.json`।
- **en→bn `gemini-decision-2` যাচাই ও মার্জ সম্পন্ন (২০ ডিসেম্বর):** `en_bn_labse_high` ৩১,০৮,৩৯১ + `borderline` ২৫,৬৮,৯৬৪ = **৫৬,৭৭,৩৫৫** রো; **১১,৩৫৫/১১,৩৫৫** chunk সম্পন্ন (`decisions/prod`, watchdog)। `data/unified/verified/en-bn/by_quality/`: `very_good` **১৬,৩৯,৪৪৪** (Gemini ১৩,৬০,৫০৬ + legacy Gemma ২,৭৮,৯৩৮), `medium` **১৪,২৪,১৪৫**, `rejected` **২৬,১৩,৭৬৬**। `en_bn_verified.jsonl` (৯,১৮৩) শুধু পুরোনো low-tier সাবসেট, পূর্ণ merge নয়। বাকি: `en_bn_labse_low` ১৬,৩৬,৫৪১, `bn_ja_arena_merged` ১,০১,৩০১, `bn_ja_batches` ১,৯৯৯, `bn_ko` ১০,০০০; `unverified_chunks/en_bn_borderline` পুরোনো stale duplicate।
- **ওয়েব UI:** `app.py`-তে ৫০০k run2 ডিফল্ট, পুরোনো mT5 অ্যাডাপ্টার ও NLLB তুলনার জন্য; সব mT5 ৫০০k/NLLB ইঞ্জিন **research-only** লেবেল করা।
- **রিসার্চ ইঞ্জিন লেবেল:** NLLB-600M CC-BY-NC-4.0; MADLAD-400-3B-MT Apache-2.0 (শিক্ষক হিসেবে ব্যবহৃত, বেস নয় — ৩B খরচের কারণে)।

## (১৮ ডিসেম্বর)

- **CJK→বাংলা (`ja/ko/zh`) v2 যাচাই ও সংশোধন সম্পন্ন:** ৫৮,৯৪৬টি সারির মধ্যে **৫৮,৮৯০টি `very_good` (৯৯.৯%)** এবং **৫৬টি `rejected` (০.১%)** (`medium`: ০)। কম্প্রেসড রিলিজ `data/unified/releases/cjk_verified_v2.tar.gz` ও `curated_ja_bn.tar.gz` `origin main`-এ পুশ করা আছে (`ac46be9`)।
- **ইংরেজি→বাংলা (`en-bn`) প্রি-ফিল্টার ও সিম্যান্টিক অগ্রগতি (১৮ ডিসেম্বর পর্যন্ত snapshot; চূড়ান্ত ফলাফল উপরে):**
  - `scripts/filter_clean_en_bn.py`: ৭,৭৫২,০০১টি সারির মধ্যে **৭,৩১৩,৮৯৬টি** পরিষ্কার প্রার্থী, **৪৩৮,১০৫টি** অটো-রিজেক্টেড এবং **৩,৪৬৫টি** স্বয়ংক্রিয়ভাবে সংশোধিত।
  - `scripts/score_en_bn_labse_gpu.py` (`LaBSE fp16`, FLORES devtest calibrated): **১,৯৮৫,৫০১টি** স্কোর হয়েছে (`high`: ১,৪২৫,৮১১ | `borderline`: ৫৪৯,৯০২ | `low`: ৯,৭৮৮); অটো-রিজিউম সাপোর্ট যুক্ত।
  - `en_bn_low` (**৯,৭৮৮টি**): **১০০% সম্পন্ন** (`very_good`: ৯,১৮৩ | `rejected`: ৬০৫)।
  - `en_bn_borderline` (**৫৪৯,৯০২টি**): **৪৭,৭৫০টি (৮.৬৮%)** যাচাই ও সংশোধিত (`ok_very_good`: ১২,৯৮৮ | `repaired_very_good`: ৩৪,৭৪৫ | `rejected`: ১৭); বাকি ৫০২,১৫২টি।
- **আনভেরিফায়েড চাঙ্ক:** সব সিম্যান্টিক-আনভেরিফায়েড ডেটা `data/unified/unverified_chunks/`-এ প্রতি ফাইলে ১০,০০০ সারি (`.json`) করে সাজানো হয়েছে (`bn_ko`: ১০,০০০ | `bn_ja_arena_merged`: ১,০১,৩০১ | `bn_ja_batches`: ১,৯৯৯ | `en_bn_borderline`: ৫,০২,১৫২)।
- **ইনফারেন্স ও অ্যাপ আপডেট:**
  - `src/anukom/data/entities.py`-এর `entity_ok()`-তে `scripts/_bn_numbers.py` (`word_numbers`) যুক্ত করা হয়েছে (`2 → দুই`, `1000 → এক হাজার`)।
  - `src/anukom/translation/pipeline.py`-এর `SENT_SPLIT`-এ CJK যতিচিহ্ন (`。`, `！`, `？`) সমর্থন যুক্ত করা হয়েছে।
  - `docs/SETUP.md`-এ clean-install মডেল ওয়েট সেটআপ নির্দেশনা যোগ করা হয়েছে।
- **`data/good quality/` পরিষ্কার ও পুনর্গঠন:** `Zone.Identifier` ফাইল ও ডুপ্লিকেট `arena_claude_bn_ja/` মুছে ফেলা হয়েছে; `batches/` মার্জ করে `unverified/batches_merged.json` (১,৯৯৯ অনন্য পেয়ার) তৈরি করা হয়েছে। `bn_ja_all_unique_merged.json`-এর ৩টি বাংলা দাঁড়ি (`।` → `।`-এর বদলে `。`) এবং `id: 20164` ও `24664`-এর জাপানি অনুবাদ সংশোধন করা হয়েছে।

## (১৫ ডিসেম্বর)

- **COMET বেসলাইন (প্রাইমারি গেট) প্রথমবার মাপা হলো** — `eval/eval_comet.py` (`wmt22-comet-da`), বিস্তারিত: [`reports/comet_baseline.md`](comet_baseline.md)।

  | 시스템 | en | zh | ja | ko | ALL (800) |
  |---|---:|---:|---:|---:|---:|
  | NLLB-600M CT2 INT8 zero-shot | **0.8620** | **0.8026** | **0.8021** | **0.7887** | **0.8139** |
  | mT5 v2 (সেরা Apache) | 0.5695 | 0.5322 | 0.5163 | 0.5326 | 0.5377 |
  | mT5 v1 | 0.5598 | 0.5287 | 0.5015 | 0.5179 | 0.5270 |
  | mT5 balanced (v3) | 0.5286 | 0.5086 | 0.4930 | 0.5104 | 0.5102 |

  NLLB en-1012: 0.8546। NLLB LoRA v2 COMET 0.8592 বনাম zero-shot 0.8587 (en-100) — সমান; v1 0.8061 (ক্ষতিকর)। Apache mT5 v2 গেট থেকে **~০.২৬–০.২৯ COMET পিছিয়ে**। bn–ja: NLLB 0.7945 (n=100) বনাম লোকাল mT5 SFT 0.5668 (n=335, পুরনো held-out)।
- **bn–ja কর্পাস একীভূত ও যাচাইকৃত:** `data/good quality/bn_ja_all_by_category_v2.json` (১,৪৮২ জোড়া, সব `verified`); নতুন ৩০০ জোড়া (1183–1482) ৩০০/৩০০ অটোমেটেড যাচাই পাস ([`bn_ja_verify_1183_1482.md`](bn_ja_verify_1183_1482.md))। `scripts/rebuild_bnja_splits.py` দিয়ে একক স্প্লিট: train 1,246 / dev 118 / test 118; সব leakage চেক শূন্য (আগের ১৫ paragraph-id ও tiny-overlap সমস্যা দূর)।
- **ক্রস-কর্পাস ডিডাপ:** en→bn 7,922,992 → **7,751,907 unique** (2.16% ডুপ); `release_v1`/`balanced` এর en অংশ প্রায় পুরোটাই ওই পুলের সাবসেটই ছিল (নতুন ইউনিক মাত্র 48,990 + 10,050, বেশিরভাগ CJK)। মোট ইউনিক 7,810,947। বিস্তারিত: [`cross_corpus_dedup.md`](cross_corpus_dedup.md), ফাইল: `data/processed/*_dedup.jsonl`।
- **ডকুমেন্ট/হাইজিন:** `reports/dataset_inventory.md` নতুন করে মাপা (skrip `scripts/verify_data_inventory.py`), `data_v1.md` শিরোনাম সংশোধিত, `data/manifests/sources.yaml`-এর অস্তিত্বহীন পাথ বাদ, `kaggle/output-nllb*/INVALID.md` মার্কার যোগ, `README.md`-এর অস্তিত্বহীন `service/` সারি সংশোধিত।
- **MADLAD-3B সিন্থেটিক কার্নেল** (`joysriramsarkar/anukom-madlad-synth`, `kaggle/madlad-synth/generate.py`, commit `7efec2e`) — Kaggle T4-এ **RUNNING** (~08:44 UTC শুরু, ৮ঘণ্টা বাজেট); আউটপুট আসার পর `scripts/prepare_synthetic.py` দিয়ে ফিল্টার/decontam করে মিক্সে যোগ করতে হবে।
- **ক্লিন mT5 রান** (`joysriramsarkar/anukom-train-clean`, `kaggle/kernel-clean/`) — **RUNNING** (research clean mix: ১৭১,০৮১ সারি; effective LR 3e-4, batch 8×accum2, ১১ঘণ্টা টাইম-বাজেট, প্রতি ৫০০ স্টেপে dev-monitor)। ডেটাসেট: `joysriramsarkar/anukom-data-clean`; Track A release-tier মিক্স (`joysriramsarkar/anukom-data-release-clean`, ১৫৮,৯৫১ সারি, NC/unknown টিয়ার বাদ) আলাদাভাবে তৈরি ও আপলোড করা আছে — একসাথে ২টি GPU-সেশন সীমার কারণে release-tier কার্নেল push পরের স্লটে করতে হবে।
- **রোডম্যাপ পর্যালোচনা:** ব্যবহারকারীর দেওয়া LLM-কেন্দ্রিক পরামর্শ বনাম master-plan/বাস্তব সীমা (হার্ডওয়্যার, লাইসেন্স, CPU-গেট) — [`roadmap_review_llm_advice.md`](roadmap_review_llm_advice.md)।
- **লাইসেন্স অডিট ও পাবলিক ডেটাসেট:** QED আসলে research-only (CC-BY নয়) ও GNOME/KDE4/Ubuntu GPL — release-tier থেকে বাদ; Anuvaad CC-BY-4.0 যাচাইকৃত। পাবলিক Kaggle ডেটাসেট: `joysriramsarkar/anukom-bn-clean-open` (৮,১৪,৬২৫ জোড়া; Anuvaad+ALT+WikiMatrix; **CC-BY-SA-4.0**), `anukom-data-release-clean` (১,৫৪,২৯৩; CC-BY-SA-4.0), `anukom-data-clean` (১,৭১,০৮১; Other — mixed upstream, per-row license), `anukom-bnja-goodquality` (১,৪৮২; Other — AI-generated)। Track-A মিক্স পুনর্গঠিত (শুধু license-clean উৎস)। বিস্তারিত: [`licensing_and_public_release.md`](licensing_and_public_release.md)।
- **নতুন স্ক্রিপ্ট:** `scripts/build_clean_mix.py` (en-cap + decontam + optional curated/synthetic মিক্স, Kaggle ডেটাসেট ডির), `scripts/prepare_synthetic.py` (শিক্ষক-আউটপুট ফিল্টার/decontam/dedup), `eval/eval_comet.py`, `scripts/rebuild_bnja_splits.py`, `scripts/dedup_corpora.py`, `scripts/verify_data_inventory.py`।

## (১৩ ডিসেম্বর)

- **খ-২ (NLLB v2)** COMPLETE; Kaggle metric **বাতিল** (১৯২-টোকেন repetition loop)। লোকাল en-100 eval: zero-shot **47.03** বনাম v2 **46.62** — v1-এর (42.70) চেয়ে অনেক ভালো, zero-shot-এর সমান। রেসিপি সফল; adapter research-এ রাখা যায়। বিস্তারিত: [`reports/nllb_v2.md`](nllb_v2.md)।
- **ক (mT5 resume)** COMPLETE — `anukom-train-v2` checkpoint-2000 থেকে 3200 পর্যন্ত (~6.3 ঘণ্টা train)। FLORES chrF++: **en 12.64 / zh 11.44 / ja 11.15 / ko 11.95** — v1-এর চেয়ে সামান্য ভালো (+0.25–0.54), কিন্তু NLLB baseline থেকে অনেক পেছনে; BLEU ~0.2–0.3। বিস্তারিত: [`reports/mt5_v2.md`](mt5_v2.md)।

## SFT v1 (mT5)

- Kaggle T4 ×2-এ ২০০০ স্টেপ, ১১.২ ঘণ্টা, CE ২৪.৩ → **৪.৭**, adapter NaN-মুক্ত।
- FLORES devtest (২০০/ভাষা): chrF++ **en ১২.২৫ / zh ১০.৯৬ / ja ১০.৬১ / ko ১১.৭০**।
- NLLB-600M baseline (৪৫.৮৫ / ৩৪.৮৬ / ৩৪.৮৯ / ৩৫.৫৭) থেকে অনেক পিছিয়ে —
  কারণ মডেল মাত্র **০.৬৪ epoch** (৬৪k উদাহরণ) দেখেছে; বাংলা লিখতে শিখেছে, অনুবাদ নয়।
- বিস্তারিত: [`reports/sft_v1_kaggle.md`](sft_v1_kaggle.md)।

## NLLB-600M LoRA (research track)

- ১,৫০০ স্টেপ (৪৮k উদাহরণ), lr 2e-5 → locale-এ **zero-shot-এর চেয়ে খারাপ**।
- Kaggle-এর ২৪.৮৭ chrF++ **অবৈধ** (generation bug — অর্ধেক prediction ফাঁকা)।
- লোকাল ১০০-বাক্য en-এ: zero-shot **47.03** বনাম LoRA **42.70** → সত্যিই degradation।
- বিস্তারিত: [`reports/nllb_v1.md`](nllb_v1.md)।

## সম্পন্ন

### পরিবেশ
- WSL Debian, Python 3.11 venv (`.venv`), ১ TB ডিস্ক (~৮৩০ GB ফ্রি)।
- Core: PyTorch (CPU), Transformers 4.57, Datasets 3.6, PEFT, TRL, CTranslate2, FastAPI, Gradio, fastText, SentencePiece, sacreBLEU, COMET 2.2.7, LaBSE, ONNX Runtime।
- NLLB-600M → CTranslate2 INT8 (৬০০ MB) — CPU inference ~১.০s/বাক্য।
- mT5-base ডাউনলোড (৬.৬ GB); seq2seq training pipeline ১-স্টেপ smoke test পাস।

### ডেটা (ডাউনলোড)
- OPUS en–bn ১২ কর্পাস (~২.৮ GB extracted)।
- Samanantar bn — ৮.৬M pairs, ১.২ GB।
- বাংলা Wikipedia — ৫২৯ MB, ১,৯৩,৩৮১ নিবন্ধ।
- BPCC — en–bn seed/daily থেকে **১,১৫,১৯৫** জোড়া (পুরো ১৩২ GB নয়)।
- FLORES+ (নির্বাচিত ১০ ফাইল), IN22-Gen (১,০২৪), IN22-Conv (১,৫০৩)।
- FLORES-200 fallback — dev/devtest, ৪ ভাষা × ৯৯৭/১,০১২।

### ডেটা (পরিষ্কার)
- **OPUS en–bn: ৬৪,০২,৫৪৭ জোড়া** (১২ কর্পাস)।
- **OPUS zh/ja/ko–bn: ৮৭,১০,৬৭৫ জোড়া** (২০ কর্পাস); stricter quality filter-এর পর **৬৪,০৭,১১১**।
- Samanantar: ১৫,০০,০০০ জোড়া।
- BPCC: ১,১৫,১৯৫ জোড়া।
- বাংলা Wikipedia: ৩০,০০,০০০ বাক্য।
- মোট interim: ~১.৮ কোটি rows; ৪-ভাষা `research_v1` ও `release_v1` তৈরি।
- `research_v1` ভাষা-বিভাজন: en ৬২.৭২ লাখ, ja ১.৩৪ লাখ, ko ০.৮১ লাখ, zh ০.৭৭ লাখ।
- CJK general ডেটা কম (~২.৯ লাখ); teacher-synthetic ডেটা দিয়ে বাড়াতে হবে।

### ট্রেনিং মিক্স
| মিক্স | Train | Dev | টিয়ার |
|---|---:|---:|---|
| `research_v0` | ৬২,৭২,৪৮৯ | ১,২৭,২০৬ | open+attribution+sharealike+nc+unknown |
| `release_v0` | ৮,১৩,৬৪৮ | ১৬,৩৩৯ | open+attribution+sharealike |
| `research_v1` (৪ ভাষা) | ৬৫,৬৪,৩৪৬ | ১,৩৩,০২৪ | সব টিয়ার |
| `release_v1` (৪ ভাষা) | ১০,৮৮,৩০১ | ২১,৮২২ | open+attribution+sharealike |
| `train_v1_balanced` | ৮,৯১,৮৯৩ | — | en ৬০০k, ja ১৩৩.৮k, ko ৮০.৮k, zh ৭৭.২k |

### Baseline (NLLB-600M CT2 INT8, FLORES+ devtest)
| ভাষা | N | chrF++ | BLEU |
|---|---:|---:|---:|
| en | 1,012 | **45.85** | **15.16** |
| zh | 200 | **34.86** | **6.69** |
| ja | 200 | **34.89** | **6.51** |
| ko | 200 | **35.57** | **7.23** |

বিস্তারিত: `reports/baseline_v0.md`। CJK-এ entity accuracy 78–90% — ফাইন-টিউনের বড় সুযোগ।

### কোড
- নরমালাইজেশন, LID, entity/number check, dedup, decontamination — ১৪টি টেস্ট পাস।
- ডেটা ক্যাটালগ (২৩ উৎস), লাইসেন্স-টিয়ার, ডাউনলোড/ক্লিনিং/মিক্স স্ক্রিপ্ট।
- `master-plan.md`-এ দুই-ট্র্যাক লাইসেন্স নীতি।
- `docs/style_guide.md`, `docs/annotation_spec.md`, `train/train_seq2seq.py`।

### AWS (blocked)
- CLI login OK: (account id omitted), region `ap-southeast-2`, role `AccountFullAccessRole`।
- EC2/S3 এখনো সক্রিয় নয়: `OptInRequired` / `NotSignedUp`।
- G-instance quota: on-demand 0, spot 0 vCPU।
- প্রয়োজন: AWS account Paid Plan-এ upgrade + G quota 8 vCPU increase request।

## পরবর্তী

1. চীনা/জাপানি/কোরিয়ান direct ডেটা ক্লিনিং শেষ → ৪-ভাষা `research_v1` মিক্স।
2. Gold-4B annotation শুরু (প্রথম ২০০ জোড়া)।
3. Cloud GPU বুকিং (A100 40/80GB) — MADLAD teacher ও synthetic data।
4. প্রথম SFT/distillation রাউন্ড (mT5-580M)।
5. BPCC-র বাকি কনফিগ / CCMatrix / NLLB শুধু প্রয়োজন হলে।
