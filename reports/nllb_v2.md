# Anukom NLLB-600M LoRA v2 — ফলাফল

**তারিখ:** ১৩ ডিসেম্বর ২০২৬ · **অবস্থা:** ব্যর্থ (degenerate output) · **Kernel:** `joysriramsarkar/anukom-nllb-lora-v2` (COMPLETE)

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

**এই সংখ্যাগুলো বিশ্বাসযোগ্য নয়।** prediction-এ ফাঁকা আউটপুট নেই (০/২০০), কিন্তু মডেল বারবার একই চিহ্ন রিপিট করেছে:

```
SRC : "We now have 4-month-old mice ..." he added.
PRED: ।।।।।।।।।।।।।।।।।।

SRC : 他补充道：“我们现在有 4 个月大没有糖尿病的老鼠 ...”
PRED: ANDঃঃঃঃঃঃঃঃঃঃঃঃঃঃঃঃ...
```

zh/ja/ko-এর ঊর্ধ্বমুখী chrF শুধু repeats-এর সাথে বাংলা রেফারেন্সের আংশিক মিল — মডেল কোনো অনুবাদই করেনি।

## আরেকটি সতর্কতা

- ট্রেনিং লস ~১০৬ → ১০০-এর কাছাকাছি থেকে গেছে; v1-এ শেষ হয়েছিল ~৪.৭। অস্বাভাবিক।
- Kaggle image-এ peft 0.21.2 (কাঙ্ক্ষিত 0.22.0), torch 2.11 — library drift-ও সন্দেহজনক।
- eval কোড ঠিকই ছিল (`max_length=None`, beam 4) — degeneration এসেছে মডেল থেকে, eval bug থেকে নয়।

## সিদ্ধান্ত

- **v2 adapter ব্যবহারযোগ্য নয়**; research track (NLLB) এখন থেমে আছে।
- আগের নিয়মই বহাল: en-এ local ১০০-বাক্যে zero-shot **47.03** বনাম v1 LoRA **42.70** — NLLB zero-shot-ই সেরা।
- আরও GPU কোটা খরচ করার আগে v1/v2 পার্থক্য ও label/tokenizer পথ লোকালে reproduce করে কারণ নির্ণয় করতে হবে।

## পাশাপাশি (Apache track)

- mT5 continuation (`joysriramsarkar/anukom-train-v1`) **version 10 push করা হয়েছে**, статуস QUEUED — `checkpoint-2000` থেকে `max_steps=3200` resume, ~৬.৭ ঘণ্টা।
