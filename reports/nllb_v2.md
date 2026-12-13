# Anukom NLLB-600M LoRA v2 — ফলাফল

**তারিখ:** ১৩ ডিসেম্বর ২০২৬ · **অবস্থা:** Kaggle eval ব্যর্থ, মডেল সম্ভবত ঠিক আছে (যাচাই চলছে) · **Kernel:** `joysriramsarkar/anukom-nllb-lora-v2` (COMPLETE)

## যা চালানো হয়েছে

| | v1 (ব্যর্থ) | v2 |
|---|---|---|
| LR | 2e-5 | 5e-6 |
| α/r | 2 (α=64) | **1 (α=32)** |
| স্টেপ | 1500 | 300 |
| ডেটা | 99,943 | 99,943 → **95,169** (ফিল্টার করা) |
| eval | ভাঙা (ফাঁকা) | `max_length=None`, beam 4 |

Kaggle-এ ~৫৩ মিনিট (ট্রেন ৪০ মিনিট + eval ২৮ মিনিট)। আউটপুট `kaggle/output-nllb2/`-এ নামানো হয়েছে।

## ফলাফল (FLORES devtest, ২০০ বাক্য/ভাষা)

| ভাষা | v2 chrF++ | zero-shot baseline |
|---|---:|---:|
| en | **21.35** | 45.85 |
| zh | 35.46 | 34.86 |
| ja | 51.49 | 34.89 |
| ko | 43.31 | 35.57 |

**এই সংখ্যাগুলো বিশ্বাসযোগ্য নয়।** prediction-এ ফাঁকা আউটপুট নেই (০/২০০), কিন্তু generation বারবার একই চিহ্ন রিপিট করেছে:

```
SRC : "We now have 4-month-old mice ..." he added.
PRED: ।।।।।।।।।।।।।।।।।।

SRC : 他补充道：“我们现在有 4 个月大没有糖尿病的老鼠 ...”
PRED: ANDঃঃঃঃঃঃঃঃঃঃঃঃঃঃঃঃ...
```

zh/ja/ko-এর ঊর্ধ্বমুখী chrF শুধু repeats-এর সাথে বাংলা রেফারেন্সের আংশিক মিল — মডেল কোনো অনুবাদই করেনি।

## কিন্তু মডেল নিজে ঠিক আছে

একই checkpoint-300 adapter লোকালে (float32, `max_new_tokens=80`) লোড করে দেখা গেছে:

```
SRC : The government announced new measures to tackle the economic crisis.
PRED: সরকার অর্থনৈতিক সংকট মোকাবেলায় নতুন ব্যবস্থা ঘোষণা করেছে।

SRC : This is a test sentence.
PRED: এটা একটা পরীক্ষার বাক্য।
```

অর্থাৎ **degeneration Kaggle eval-এর ১৯২-টোকেন generation loop** — মডেলের ওজন নষ্ট হয়নি। Kaggle eval-এ repetition penalty ছিল না; ছোট `max_new_tokens`-এ ঠিক কাজ করে।

অন্য সতর্কতা:
- ট্রেনিং লস ~১০৬ → ১০০-এর কাছাকাছি থেকে গেছে; v1-এ শেষ হয়েছিল ~৪.৭। অস্বাভাবিক — তবে ওজন থেকে ভালো আউটপুট আসায় logging/metric-এর পার্থক্য হতে পারে।
- Kaggle image-এ peft 0.21.2 (কাঙ্ক্ষিত 0.22.0), torch 2.11 — library drift সন্দেহজনক।

## সিদ্ধান্ত / পরের ধাপ

- Kaggle-এর v2 metric **বাতিল**; কিন্তু adapter **বাতিল নয়**।
- en-এ ১০০ বাক্যে লোকাল eval চলছে (`scripts/_nllb_v2_eval_en100.py`, beam 4, ১২৮ টোকেন) — v1-এর সাথে তুলনীয় সংখ্যা পাওয়া যাবে (v1: zero-shot 47.03 বনাম LoRA 42.70)।
- ওই সংখ্যা এলে সিদ্ধান্ত: v2 রাখব কি zero-shot-ই সেরা। আগে Kaggle-এ v3 রান করব না।
- Kaggle eval-এ ভবিষ্যতে `max_new_tokens` কমাতে হবে (≤১২৮) অথবা `repetition_penalty`/`no_repeat_ngram_size` সেট করতে হবে।

## পাশাপাশি (Apache track)

- mT5 continuation (`joysriramsarkar/anukom-train-v1`) **version 10 push করা হয়েছে**, статуস QUEUED — `checkpoint-2000` থেকে `max_steps=3200` resume, ~৬.৭ ঘণ্টা।
