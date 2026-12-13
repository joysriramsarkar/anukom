# Anukom — বর্তমান অবস্থা

**তারিখ:** ১৩ ডিসেম্বর ২০২৬  
**ফেজ:** P1 — mT5 continuation (Apache track) চলছে; NLLB research track থেমে আছে

## সর্বশেষ (১৩ ডিসেম্বর)

- **খ-২ (NLLB v2)** COMPLETE; Kaggle metric **বাতিল** (১৯২-টোকেন repetition loop)। লোকাল en-100 eval: zero-shot **47.03** বনাম v2 **46.62** — v1-এর (42.70) চেয়ে অনেক ভালো, zero-shot-এর সমান। রেসিপি সফল; adapter research-এ রাখা যায়। বিস্তারিত: [`reports/nllb_v2.md`](nllb_v2.md)।
- **ক (mT5 resume)** প্রথম চেষ্টায় (`anukom-train-v1` v10) resume ব্যর্থ হয়েছিল — checkpoint dataset-এ ফাইল flat root-এ ছিল, কোড শুধু `checkpoint-*` সাবফোল্ডার খুঁজছিল, তাই scratch থেকে চলছিল। `find_resume()` ঠিক করে নতুন kernel **`anukom-train-v2`** push করা হয়েছে — log-এ নিশ্চিত `resuming from …/anukom-ckpt-2000` (step 2000 → 3200, বাকি 1200 step ~6.3 ঘণ্টা)। পুরোনো v1 fresh রানটি redundant, উপেক্ষা করা হচ্ছে।

## SFT v1 (mT5)

- Kaggle T4 ×2-এ ২০০০ স্টেপ, ১১.২ ঘণ্টা, CE ২৪.৩ → **৪.৭**, adapter NaN-মুক্ত।
- FLORES devtest (২০০/ভাষা): chrF++ **en ১২.২৫ / zh ১০.৯৬ / ja ১০.৬১ / ko ১১.৭০**।
- NLLB-600M baseline (৪৫.৮৫ / ৩৪.৮৬ / ৩৪.৮৯ / ৩৫.৫৭) থেকে অনেক পিছিয়ে —
  কারণ মডেল মাত্র **০.৬৪ epoch** (৬৪k উদাহরণ) দেখেছে; বাংলা লিখতে শিখেছে, অনুবাদ নয়।
- বিস্তারিত: [`reports/sft_v1_kaggle.md`](sft_v1_kaggle.md)।

## NLLB-600M LoRA (research track)

- ১,৫০০ স্টেপ (৪৮k উদাহরণ), lr 2e-5 → locale-এ **zero-shot-এর চেয়ে খারাপ**।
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
- BPCC — en–bn seed/daily থেকে **১,১৫,১৯৫** জোড়া (পুরো ১৩২ GB নয়)।
- FLORES+ (নির্বাচিত ১০ ফাইল), IN22-Gen (১,০২৪), IN22-Conv (১,৫০৩)।
- FLORES-200 fallback — dev/devtest, ৪ ভাষা × ৯৯৭/১,০১২।

### ডেটা (পরিষ্কার)
- **OPUS en–bn: ৬৪,০২,৫৪৭ জোড়া** (১২ কর্পাস)।
- **OPUS zh/ja/ko–bn: ৮৭,১০,৬৭৫ জোড়া** (২০ কর্পাস); stricter quality filter-এর পর **৬৪,০৭,১১১**।
- Samanantar: ১৫,০০,০০০ জোড়া।
- BPCC: ১,১৫,১৯৫ জোড়া।
- বাংলা Wikipedia: ৩০,০০,০০০ বাক্য।
- মোট interim: ~১.৮ কোটি rows; ৪-ভাষা `research_v1` ও `release_v1` তৈরি।
- `research_v1` ভাষা-বিভাজন: en ৬২.৭২ লাখ, ja ১.৩৪ লাখ, ko ০.৮১ লাখ, zh ০.৭৭ লাখ।
- CJK general ডেটা কম (~২.৯ লাখ); teacher-synthetic ডেটা দিয়ে বাড়াতে হবে।

### ট্রেনিং মিক্স
| মিক্স | Train | Dev | টিয়ার |
|---|---:|---:|---|
| `research_v0` | ৬২,৭২,৪৮৯ | ১,২৭,২০৬ | open+attribution+sharealike+nc+unknown |
| `release_v0` | ৮,১৩,৬৪৮ | ১৬,৩৩৯ | open+attribution+sharealike |
| `research_v1` (৪ ভাষা) | ৬৫,৬৪,৩৪৬ | ১,৩৩,০২৪ | সব টিয়ার |
| `release_v1` (৪ ভাষা) | ১০,৮৮,৩০১ | ২১,৮২২ | open+attribution+sharealike |
| `train_v1_balanced` | ৮,৯১,৮৯৩ | — | en ৬০০k, ja ১৩৩.৮k, ko ৮০.৮k, zh ৭৭.২k |

### Baseline (NLLB-600M CT2 INT8, FLORES+ devtest)
| ভাষা | N | chrF++ | BLEU |
|---|---:|---:|---:|
| en | 1,012 | **45.85** | **15.16** |
| zh | 200 | **34.86** | **6.69** |
| ja | 200 | **34.89** | **6.51** |
| ko | 200 | **35.57** | **7.23** |

বিস্তারিত: `reports/baseline_v0.md`। CJK-এ entity accuracy 78–90% — ফাইন-টিউনের বড় সুযোগ।

### কোড
- নরমালাইজেশন, LID, entity/number check, dedup, decontamination — ১৪টি টেস্ট পাস।
- ডেটা ক্যাটালগ (২৩ উৎস), লাইসেন্স-টিয়ার, ডাউনলোড/ক্লিনিং/মিক্স স্ক্রিপ্ট।
- `master-plan.md`-এ দুই-ট্র্যাক লাইসেন্স নীতি।
- `docs/style_guide.md`, `docs/annotation_spec.md`, `train/train_seq2seq.py`।

### AWS (blocked)
- CLI login OK: (account id omitted), region `ap-southeast-2`, role `AccountFullAccessRole`।
- EC2/S3 এখনো সক্রিয় নয়: `OptInRequired` / `NotSignedUp`।
- G-instance quota: on-demand 0, spot 0 vCPU।
- প্রয়োজন: AWS account Paid Plan-এ upgrade + G quota 8 vCPU increase request।

## পরবর্তী

1. চীনা/জাপানি/কোরিয়ান direct ডেটা ক্লিনিং শেষ → ৪-ভাষা `research_v1` মিক্স।
2. Gold-4B annotation শুরু (প্রথম ২০০ জোড়া)।
3. Cloud GPU বুকিং (A100 40/80GB) — MADLAD teacher ও synthetic data।
4. প্রথম SFT/distillation রাউন্ড (mT5-580M)।
5. BPCC-র বাকি কনফিগ / CCMatrix / NLLB শুধু প্রয়োজন হলে।
