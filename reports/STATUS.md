# Anukom — বর্তমান অবস্থা

**তারিখ:** ৯ ডিসেম্বর ২০২৬  
**ফেজ:** P0 — bootstrap + data v0 + baseline

## সম্পন্ন

### পরিবেশ
- WSL Debian, Python 3.11 venv (`.venv`), ১ TB ডিস্ক (~৮৩০ GB ফ্রি)।
- Core: PyTorch (CPU), Transformers 4.57, Datasets 3.6, PEFT, TRL, CTranslate2, FastAPI, Gradio, fastText, SentencePiece, sacreBLEU।
- Eval: COMET 2.2.7, Sentence-Transformers (LaBSE), ONNX Runtime।
- NLLB-600M → CTranslate2 INT8 (৬০০ MB) — CPU inference ~১.১s/বাক্য।

### ডেটা (ডাউনলোড)
- OPUS en–bn ১২ কর্পাস (~২.৮ GB extracted)।
- Samanantar bn — ৮.৬M pairs, ১.২ GB।
- বাংলা Wikipedia — ৫২৯ MB, ১,৯৩,৩৮১টি নিবন্ধ।
- BPCC — en–bn seed/daily থেকে **১,১৫,১৯৫** পরিষ্কার জোড়া (পুরো ১৩২ GB নয়)।
- FLORES+ (নির্বাচিত ১০ ফাইল), IN22-Gen (১,০২৪), IN22-Conv (১,৫০৩)।
- FLORES-200 fallback — dev/devtest, ৪ ভাষা × ৯৯৭/১,০১২।

### ডেটা (পরিষ্কার)
- Samanantar: ১.৫M জোড়া।
- বাংলা Wikipedia: **৩০ লাখ** বাক্য।
- BPCC: ১,১৫,১৯৫ জোড়া।
- OPUS: ~৫M+ জোড়া (ক্লিনিং চলছে)।
- মোট interim: ~১০M+ rows।

### Baseline (NLLB-600M CT2 INT8, FLORES+ EN devtest)
- ২০০ বাক্যে: **chrF++ ৪৫.৮৪, BLEU ১৩.৫৭**, ~১.১s/বাক্য (CPU)।
- পূর্ণ ১,০১২ বাক্য + zh/ja/ko ২০০ করে চলছে।

### কোড
- নরমালাইজেশন, LID, entity/number check, dedup, decontamination — ১৪টি টেস্ট পাস।
- ডেটা ক্যাটালগ (২৩ উৎস), লাইসেন্স-টিয়ার, ডাউনলোড/ক্লিনিং/মিক্স স্ক্রিপ্ট।
- `master-plan.md`-এ দুই-ট্র্যাক লাইসেন্স নীতি।

## পরবর্তী

1. OPUS ক্লিনিং শেষ → `research_v0` ও `release_v0` মিক্স।
2. FLORES+/IN22-এ চার ভাষার baseline সম্পূর্ণ।
3. স্টাইল গাইড v1 + Gold-4B annotation spec।
4. Cloud GPU (A100 40/80GB) — MADLAD teacher / synthetic data।
5. প্রথম SFT/distillation রাউন্ড।
