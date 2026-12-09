# Anukom on Kaggle

## ১. API টোকেন

1. Kaggle-এ সাইন ইন করুন → **Settings** → **API**।
2. **Create New Token** → `kaggle.json` ডাউনলোড হবে।
3. WSL-এ রাখুন:

```bash
mkdir -p ~/.kaggle
cp /mnt/c/Users/joysr/Downloads/kaggle.json ~/.kaggle/kaggle.json
chmod 600 ~/.kaggle/kaggle.json
cd ~/projects/onucom
.venv/bin/kaggle datasets list -m
```

> টোকেন চ্যাটে পেস্ট করবেন না; শুধু ফাইলটা রাখুন।

## ২. ডেটা ও কার্নেল

- `kaggle/data/` — ১০০k balanced train + 2k dev + FLORES ২০০/ভাষা (৫৩ MB)।
- `kaggle/kernel/train.py` — mT5-580M LoRA SFT, T4, fp16, ৩০০০ স্টেপ।
- `kaggle/kernel/kernel-metadata.json` — GPU + internet + private।

## ৩. চালানো

```bash
bash scripts/kaggle_run.sh
```

এটি:
1. private dataset `joysriramsarkar/anukom-data-v1` তৈরি/ভার্সন করে
2. script kernel `joysriramsarkar/anukom-train-v1` push করে
3. status দেখায়

## ৪. মনিটর ও আউটপুট

```bash
.venv/bin/kaggle kernels status joysriramsarkar/anukom-train-v1
.venv/bin/kaggle kernels output joysriramsarkar/anukom-train-v1 -p kaggle/output
```

আউটপুট:
- `anukom-base-v1/` — LoRA adapter + tokenizer
- `metrics.json` — চার ভাষার chrF++/BLEU
- `predictions.jsonl`

## ৫. সীমা

- T4 ১৬GB, fp16, batch 1, grad accum 16, max_len 256।
- ৩০০০ স্টেপ ≈ ৪৮k নমুনা (১০০k-এর ~অর্ধেক epoch), ~৩–৬ ঘণ্টা।
- ১২-ঘণ্টা সেশন লিমিটের মধ্যে থাকার জন্য `max_steps` ক্যাপ করা।
- Kaggle GPU কোটা সাধারণত ~৩০ ঘণ্টা/সপ্তাহ।

## ৬. আপনার পুরোনো notebook

`joysriramsarkar/onucom-tranning` pull করতে:

```bash
.venv/bin/kaggle kernels pull joysriramsarkar/onucom-tranning -p kaggle/existing -m
```

নতুন script kernel আলাদা, তাই পুরোনো notebook নষ্ট হবে না।
