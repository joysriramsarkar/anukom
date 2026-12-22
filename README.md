# অনুকম · Anukom

> একটি ছোট, একক-কাজের বাংলা অনুবাদ AI।  
> ইংরেজি, চীনা, জাপানি ও কোরিয়ান → সরল, প্রাঞ্জল, নির্ভুল বাংলা।

**অবস্থা:** v0.1 — bootstrap + data v0 + baseline  
**মাস্টারপ্ল্যান:** [`master-plan.md`](master-plan.md)  
**বর্তমান অবস্থা:** [`reports/STATUS.md`](reports/STATUS.md)

## এই রিপোতে কী আছে

| ফোল্ডার | কাজ |
|---|---|
| `src/anukom/` | Python প্যাকেজ: ডেটা, মডেল, প্রশিক্ষণ, অনুবাদ, মূল্যায়ন |
| `scripts/` | ডাউনলোড, ক্লিনিং, ডিস্টিলেশন, এক্সপোর্ট |
| `configs/` | মডেল/ট্রেনিং/মূল্যায়ন কনফিগ |
| `data/manifests/` | সব ডেটাসেটের তালিকা, লাইসেন্স, আকার, স্ট্যাটাস |
| `data/raw/` … | আসল ডেটা (git-ignored) |
| `eval/`, `reports/` | বেঞ্চমার্ক ও রিপোর্ট |
| `docs/` | [সেটআপ](docs/SETUP.md), [স্টাইল গাইড](docs/style_guide.md), [অ্যানোটেশন স্পেক](docs/annotation_spec.md), [ক্লাউড GPU](docs/CLOUD_GPU.md), [AWS GPU](docs/AWS_GPU.md) |
| `app.py` | Gradio ডেমো: ডিফল্ট `mT5 500k run2 + LoRA` (Apache ট্র্যাক); পুরোনো mT5 অ্যাডাপ্টার ও `NLLB-600M` (CTranslate2 INT8) তুলনার জন্য |
| `eval/` | chrF++/BLEU + COMET (`eval/eval_comet.py`) মূল্যায়ন |

## দ্রুত শুরু

```bash
# WSL Debian-এ
cd ~/projects/onucom
source .venv/bin/activate

# ডেটা-তালিকা দেখুন
python scripts/catalog.py --markdown

# ছোট eval সেট নামান (HF টোকেন থাকলে)
python scripts/download_eval.py --out data/eval

# OPUS en–bn কর্পাস নামান
python scripts/download_opus.py --priority P0 --keep-zip

# Gated: FLORES+ / IN22 (hf auth login-এর পরে)
bash scripts/download_gated.sh

# CJK → বাংলা direct কর্পাস
python scripts/download_opus_cjk.py
python scripts/prepare_opus_cjk.py
```

## নীতি

- **মান > পরিমাণ।** প্রতিটি ডেটাসেটের উৎস, লাইসেন্স ও ফিল্টার-ভার্সন `data/manifests/`-এ থাকবে।
- **পরিমাপ না করে প্রশিক্ষণ নয়।** FLORES+/IN22/ALT এবং নিজস্ব গোল্ড সেট কখনো ট্রেনে যাবে না।
- **লাইসেন্স-নিরাপদ রিলিজ।** নিজের কোড ও ওজন Apache-2.0; NLLB-র CC-BY-NC ওজন রিলিজে নয়।
- **বড় ফাইল git-এ নয়।** `data/`, `checkpoints/`, `logs/` বাদ।

## লাইসেন্স

কোড ও নিজের মডেল-ওজন: **Apache-2.0**।  
তৃতীয় পক্ষের ডেটা/মডেল তাদের নিজ নিজ লাইসেন্সের অধীন — প্রতিটির রেকর্ড `data/cards/`-এ।
