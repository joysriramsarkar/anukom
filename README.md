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
| `app.py` | Gradio ডেমো: ডিফল্ট `mT5 500k run2` (**research-only**); পুরোনো mT5 অ্যাডাপ্টার ও `NLLB-600M` (CTranslate2 INT8) তুলনার জন্য |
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
- **লাইসেন্স-নিরাপদ রিলিজ।** কোড ও LoRA অ্যাডাপ্টার CC0-1.0; রিলিজ মডেল-ওজন Apache-2.0 (mT5 base); ৫০০k research অ্যাডাপ্টার ও NLLB-র CC-BY-NC ওজন রিলিজে নয়।
- **বড় ফাইল git-এ নয়।** `data/`, `checkpoints/`, `logs/` বাদ।

## রিলিজ ট্র্যাক (license-clean)

- **ডেটা:** `kaggle/data-release-clean/train_release_clean_mix.jsonl` → `data/sft_release_clean_v1.jsonl` (১,৫১,০৫৭ train / ৩,০৮৩ dev; Anuvaad CC-BY-4.0 + ALT CC-BY-4.0 + WikiMatrix CC-BY-SA-4.0)।
- **ট্রেনিং:** `scripts/train_release_clean.py` — বেস mT5-base থেকে **নতুন** LoRA; ৫০০k research অ্যাডাপ্টার থেকে init নয়। Kaggle kernel: `kaggle/kernel-release-clean/` (prebuilt audited split, license/nukta hard-fail, ২৬ ডিসেম্বরের quota-র জন্য প্রস্তুত)।
- **মূল্যায়ন:** ট্রেনিং শেষে FLORES+ ৮০০-বাক্যের subset-এ chrF++/BLEU/COMET; বিস্তারিত `reports/release_clean_plan.md`।

## লাইসেন্স

- কোড, স্ক্রিপ্ট ও LoRA অ্যাডাপ্টার: **CC0-1.0** (`LICENSE`)।
- বেস mT5 + combined model weights: **Apache-2.0** (`LICENSE-MODEL`)।
- Release ডেটা: upstream শর্ত (CC-BY-4.0 / CC-BY-SA-4.0) — `ATTRIBUTION.md`।
- ৫০০k research অ্যাডাপ্টার ও NLLB-600M: **research-only**, রিলিজ আর্টিফ্যাক্টে নয়।

তৃতীয় পক্ষের ডেটা/মডেল তাদের নিজ নিজ লাইসেন্সের অধীন — বিস্তারিত `ATTRIBUTION.md`, `NOTICE` ও `MODEL_CARD.md`-এ।
