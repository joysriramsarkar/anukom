# Release-clean mT5 + CC0 adapter — পরিকল্পনা ও প্রস্তুতি

**তারিখ:** ২২ ডিসেম্বর ২০২৬  
**সিদ্ধান্ত:** রিলিজের জন্য **license-clean mT5-base + নতুন LoRA adapter**; কোড/অ্যাডাপ্টার CC0-1.0, মডেল-ওজন Apache-2.0, ডেটা CC-BY-SA-4.0।  
**কারণ:** NLLB-600M CC-BY-NC-4.0 (রিলিজ অসম্ভব), MADLAD-400-3B Apache-2.0 কিন্তু ৩B ও খরচি; mT5-base Apache-2.0, ৫৮০M, ১৬GB-তে LoRA সম্ভব এবং বেসের সাথে লাইসেন্স-সামঞ্জস্যপূর্ণ।

## ১. যে ডেটা তৈরি হলো

`kaggle/data-release-clean/train_release_clean_mix.jsonl` (অডিটেড: Anuvaad + ALT + WikiMatrix) থেকে:

| ধাপ | সংখ্যা |
|---|---:|
| ইনপুট | ১৫৪,২৯৩ |
| রাখা হয়েছে | **১৫৪,১৪০** |
| বাদ: ছোট source | ১৪৭ |
| বাদ: কম বাংলা | ৪ |
| বাদ: FLORES/IN22 exact overlap | ২ |
| NFC/নুকতা রিপেয়ার | ২,৮৪,৮৭১ |

**Train:** ১,৫১,০৫৭ · **Dev:** ৩,০৮৩

| ভাষা | Train | Dev |
|---|---:|---:|
| en | ১,০৭,৭৯২ | ২,২০০ |
| ja | ২০,৪৫৮ | ৪১৮ |
| zh | ১৮,১৪৭ | ৩৭০ |
| ko | ৪,৬৬০ | ৯৫ |

লাইসেন্স: CC-BY-4.0 ৯৯,৮৭০ · CC-BY-SA-4.0 ৫১,১৮৭ (train)। কর্পাস: Anuvaad ৭৫,১৫২ · ALT ২৪,৭১৮ · WikiMatrix ৫১,১৮৭।

**ফাইল:** `data/sft_release_clean_v1.jsonl`, `data/sft_release_clean_v1.dev.jsonl`, সারসংক্ষেপ `reports/sft_release_clean_v1_summary.json`।

## ২. ট্রেনিং রেসিপি

- বেস: `google/mt5-base` (Apache-2.0), **নতুন** LoRA — ৫০০k research অ্যাডাপ্টার থেকে init নয়।
- LoRA: r=32, alpha=64, dropout=0.05, target modules `q,k,v,o,wi_0,wi_1,wo` → ১৩,৫৬৫,৯৫২ trainable (২.২৮%)।
- Effective batch 32 (৮ × ৪), lr 2e-5, cosine, warmup 150, max_grad_norm 1.0, max_len 256।
- ডিফল্ট ৬,০০০ step ≈ **১.২৭ epoch**; ভাষা-ভার: `en=0.5,ja=0.2,zh=0.2,ko=0.1` (ঐচ্ছিক)।
- ৫০০ step পরপর checkpoint; time-limit দিয়ে budget সুরক্ষা।

**Vast/Kaggle কমান্ড:**

```bash
python scripts/train_release_clean.py \
  --data data/sft_release_clean_v1.jsonl \
  --dev-data data/sft_release_clean_v1.dev.jsonl \
  --model-dir models/mt5-base \
  --output-dir output/anukom-release-clean \
  --precision bf16 --max-steps 6000 \
  --lang-weights en=0.5,ja=0.2,zh=0.2,ko=0.1
```

T4/P100-এ `--precision fp32` নিরাপদ (fp16-এ T5 NaN-এর ইতিহাস আছে)। RTX 5060 Ti-তে bf16।

## ৩. স্মোক টেস্ট (লোকাল CPU)

৮টি train + ৪টি dev row দিয়ে ১ ও ৫ step রান সফল:

- trainable ১৩,৫৬৫,৯৫২ (২.২৮%)।
- প্রথম loss ২১.১৩, grad_norm ~৩,৩০০ — **fresh LoRA-তে স্বাভাবিক** (পুরোনো bn-ja লগেও প্রথম step-এ ৪,১১৮ ছিল, পরে ৩.৭ loss-এ নেমেছিল)।
- ১ step-এ model save, tokenizer save, `run_info.json` — সব ঠিক।
- এটি quality ফলাফল নয়; শুধু স্ক্রিপ্ট/ডেটা পাইপলাইন যাচাই।

## ৩.১ Kaggle kernel ও ডেটাসেট প্রস্তুতি

- `kaggle/kernel-release-clean/train.py` + `kernel-metadata.json` তৈরি (kernel: `joysriramsarkar/anukom-train-release-clean`, private, GPU T4, fp32, ৬,০০০ step, ভাষা-ভার en=0.5/ja=0.2/zh=0.2/ko=0.1)।
- Kaggle ডেটাসেট `joysriramsarkar/anukom-data-release-clean`-এর নতুন ভার্সনে `sft_release_clean_v1.jsonl` ও `sft_release_clean_v1.dev.jsonl` আপলোড করা হয়েছে, যাতে ক্লাউডে হুবহু অডিটেড স্প্লিট ব্যবহৃত হয় (raw mix থেকে পুনর্গঠনের প্রয়োজন নেই)।
- Hard-fail গার্ড: `license` CC-BY-4.0/CC-BY-SA-4.0 ছাড়া কিছু থাকলে বা decomposed nukta থাকলে ট্রেনিং থেমে যাবে। Resume শুধু নিজের `WORK/ckpt`-এ খোঁজে — `/kaggle/input`-এর কোনো research checkpoint কখনো রিজিউম করে না।
- লোকাল CPU স্মোক টেস্ট: ৮ train + ৪ dev row, ১ step, fp32 — save/metrics/run_info সব সফল (loss ২২.৪৯, শুধু পাইপলাইন যাচাই)।
- Quota ফিরলে (২৬ ডিসেম্বর) পুশ কমান্ড: `.venv/bin/kaggle kernels push -p kaggle/kernel-release-clean`

## ৪. লাইসেন্স ম্যাট্রিক্স

| অংশ | লাইসেন্স | ফাইল |
|---|---|---|
| কোড, স্ক্রিপ্ট, ডকুমেন্টেশন | CC0-1.0 | `LICENSE` |
| LoRA adapter delta | CC0-1.0 | `LICENSE` |
| বেস mT5 + combined weights | Apache-2.0 | `LICENSE-MODEL` |
| Release SFT ডেটা | CC-BY-SA-4.0 (upstream) | `ATTRIBUTION.md` |
| 500k research adapter | Research-only | রিলিজে নয় |
| NLLB-600M | CC-BY-NC-4.0 | রিলিজে নয় |

`NOTICE`-এ mT5 attribution ও research/release বিভাজন লেখা আছে; `MODEL_CARD.md`-এ রিলিজ কার্ডের খসড়া আছে।

## ৫. পরের ধাপ

1. Kaggle GPU quota ২৬ ডিসেম্বর ফিরলে `kaggle/kernel-release-clean` পুশ করে ট্রেনিং চালানো (৬,০০০ step; T4-এ fp32, ১০ ঘণ্টা ৪৫ মিনিটের time-limit সুরক্ষা আছে; OOM হলে ব্যাচ কমে ৪×৮/২×১৬ হবে)।
2. ৮০০-বাক্যের FLORES+ subset-এ chrF++/BLEU/COMET; predictions NFC-normalize।
3. গবেষণার ৫০০k run2-এর সাথে তুলনা — কিন্তু ডেটা-লাইসেন্স ও সাইজ আলাদা বলে আলাদা টেবিলে।
4. Adapter + `LICENSE` + `LICENSE-MODEL` + `NOTICE` + `ATTRIBUTION.md` + `MODEL_CARD.md` একসাথে প্রকাশ।
5. README/app-এ ৫০০k run2 ও NLLB-কে স্পষ্ট **research-only** লেবেল; release adapter এলে ডিফল্ট engine সেটি করা।

## ৬. সীমা

- ১৫৪k ডেটা ৫০০k-এর চেয়ে ছোট; quality কমতে পারে।
- en ৭১%, ko মাত্র ৩% — তাই ভাষা-ভার দরকার।
- WikiMatrix CC-BY-SA share-alike; ডেটা ও derivative-এ attribution/share-alike মানতে হবে।
- এটি প্রকৌশলগত অডিট, আইনি পরামর্শ নয়; বাণিজ্যিক রিলিজের আগে প্রয়োজনে আইনি মত নিন।
