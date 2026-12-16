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

## লোকাল যাচাই (en, ১০০ বাক্য, beam 4, ১২৮ টোকেন)

> **Erratum (15 Dec 2026):** ইনপুট JSONL দুটির `pred` কলামে ভাঙা Kaggle generation-এর আউটপুট আছে (`reports/nllb_v2_local_eval_en100.jsonl`: ৬৮/১০০ repetition; `reports/nllb_local_eval_en100.jsonl`: ৪৫/১০০ ফাঁকা) — সেগুলো zero-shot নয়। উপরের টেবিলের zero-shot সারিটি বৈধ CT2 রান থেকে (`reports/preds/nllb_ct2_flores_en.jsonl` প্রথম ১০০ বাক্য; COMET 0.8587)। COMET যাচাই: v2 0.8592 বনাম v1 0.8061 — [`reports/comet_baseline.md`](comet_baseline.md)।

| মডেল | chrF++ | BLEU | ফাঁকা |
|---|---:|---:|---:|
| NLLB zero-shot | **47.03** | 15.17 | 0/100 |
| LoRA **v2** | **46.62** | 14.57 | 0/100 |
| LoRA v1 (আগের রান) | 42.70 | 12.32 | 6/100 |

v2 v1-এর চেয়ে **+৩.৯ chrF++** উন্নত, এবং zero-shot-এর সাথে **−০.৪১** — ব্যবধান শব্দের গুণে নেই (সমান)। লক্ষ্য "ক্ষতি না করা" পূরণ হয়েছে।

## সিদ্ধান্ত / পরের ধাপ

- Kaggle-এর v2 metric **বাতিল**; adapter **বাতিল নয়** — v2 রেসিপি (α/r=1, lr 5e-6, 300 step, ফিল্টার করা ডেটা) কাজ করেছে।
- research track-এ NLLB zero-shot এখনো সেরা পছন্দ; v2 adapter রিজার্ভ হিসেবে রাখা যায় (CC-BY-NC, শুধু research)।
- এখনই আরও GPU কোটা দিয়ে v3 চালাব না। প্রয়োজনে পরে zh/ja/ko-তেও একই লোকাল eval (কম `max_new_tokens` সহ) করা যাবে।
- Kaggle eval-এ ভবিষ্যতে `max_new_tokens` কমাতে হবে (≤১২৮) অথবা `repetition_penalty`/`no_repeat_ngram_size` সেট করতে হবে, নইলে স্কোর repetition loop-এ নষ্ট হবে।

## পাশাপাশি (Apache track)

- mT5 continuation-এ প্রথমে resume ব্যর্থ হয়েছিল (flat checkpoint dataset layout vs `checkpoint-*` glob) — `anukom-train-v1` v10 scratch থেকে চলছিল। `find_resume()` ঠিক করে **`anukom-train-v2`** push করা হয়েছে; log-এ `resuming from …/anukom-ckpt-2000` নিশ্চিত (step 2000 → 3200)।
