# Anukom — বর্তমান অবস্থা

**তারিখ:** ৯ ডিসেম্বর ২০২৬  
**ফেজ:** P0 — bootstrap + data v0

## সম্পন্ন

- WSL Debian-এ প্রকল্প scaffold, git repo, Python 3.11 venv।
- Core stack: torch (CPU), transformers, datasets, peft, trl, ctranslate2, fastapi, gradio, fasttext, sentencepiece, sacrebleu।
- ডেটা-ক্যাটালগ: ২৩টি উৎস, মোট ~১৪৪ GB (BPCC ১৩০ GB সহ)।
- OPUS en–bn ১২টি কর্পাস ডাউনলোড (~২.৮ GB extracted)।
- Samanantar bn (৮.৬M pairs, ১.২ GB) ডাউনলোড; ১.৫M পরিষ্কার জোড়া JSONL।
- বাংলা Wikipedia dump (৫২৯ MB) ডাউনলোড; টেক্সট extraction চলছে।
- নরমালাইজেশন, LID, entity/number check, dedup, decontamination — কোড + টেস্ট।
- `master-plan.md`-এ দুই-ট্র্যাক লাইসেন্স নীতি যুক্ত।

## অপেক্ষমাণ

- `hf auth login` — FLORES+, IN22, BPCC-র জন্য।
- BPCC en–bn স্যাম্পল (টোকেনের পরে)।
- FLORES+/IN22 eval JSONL।
- OPUS ক্লিনিং শেষ হলে consolidated data stats।
- Baseline মডেল ডাউনলোড ও FLORES স্কোর (টোকেনের পরে)।

## পরবর্তী

1. টোকেন লগইন → gated ডেটা।
2. OPUS + Samanantar + Wikipedia মিলিয়ে `data/processed/train_v0`।
3. Baseline: NLLB-600M / IndicTrans2 / MADLAD — FLORES/ALT-এ।
4. স্টাইল গাইড v1 + গোল্ড সেট annotation শুরু।
5. Cloud GPU বুকিং (A100 40/80GB) — teacher/synthetic phase।
