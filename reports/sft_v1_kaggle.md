# Anukom SFT v1 — Kaggle T4 রান (১১ ডিসেম্বর ২০২৬)

## ফলাফল

| ভাষা | chrF++ | BLEU | NLLB-600M baseline |
|---|---|---|---|
| en→bn | **12.25** | 0.32 | 45.85 / 15.16 |
| zh→bn | **10.96** | 0.21 | 34.86 / 6.69 |
| ja→bn | **10.61** | 0.16 | 34.89 / 6.51 |
| ko→bn | **11.70** | 0.26 | 35.57 / 7.23 |

- মডেল: `google/mt5-base` (580M) + LoRA r=32 (13.6M trainable)
- ডেটা: `train_100k.jsonl` (99,943 সারি; en 60k, zh 15k, ja 15k, ko 10k)
- ২০০০ স্টেপ, effective batch 32 (DDP ২×T4), fp32 base + AMP, lr 5e-5
- মোট সময়: **৪০,৪৯৯ সেকেন্ড (১১.২ ঘণ্টা)**, CE ২৪.৩ → ৪.৭
- adapter: `kaggle/output/anukom-base-v1/` (NaN নেই, 13,565,952 প্যারামিটার)

## নির্ণয়

মডেল **বাংলা লিখতে শিখেছে, অনুবাদ করতে শেখেনি**। উদাহরণ:

```
SRC : "We now have 4-month-old mice that are non-diabetic that used to be diabetic," he added.
PRED: তিনি বলেন, "আমরা তিন মাসের মধ্যে তিনটি বাচ্চা আছে।"
```

কিছু ক্ষেত্রে বিষয়বস্তু আংশিক আসে (যেমন "Dr. Ehud Ur … professor of medicine … university" →
"অধ্যাপক ড. ইহাউ র … বিশ্ববিদ্যালয়ের … বিভাগ")। অর্থাৎ attention কাজ করছে, কিন্তু মডেল
অনুশীলিত (undertrained)।

**মূল কারণ — কম্পিউট, ডেটা নয়:**

- T4-এ throughput ≈ ১.৬ উদাহরণ/সেকেন্ড → ১১ ঘণ্টায় মাত্র **~৬৪ হাজার উদাহরণ**
- অর্থাৎ ৯৯,৯৪৩ সারির **০.৬৪ epoch**
- শেষ CE **৪.৭** (perplexity ~১১০) — অনুবাদ মডেলের জন্য এখনো উঁচু (লক্ষ্য ~২.৫)
- ডেটা যাচাইয়ে ৮টির মধ্যে ৬টি পরিষ্কার; ২টি শব্দ-তালিকা ধরনের (যেমন
  `罗宾斯 场 GA` → `রবিন্স ফিল্ড জি`) — এগুলো বাদ দেওয়া দরকার

**গৌণ সমস্যা (ক্ষতিকর নয়):**

- DDP-তে `warmup_steps` ও epoch ২ গুণ হিসেবে গণনা হচ্ছে (200 → 400 স্টেপ)
- `save_total_limit=2`, তাই শুধু `checkpoint-1750` ও `checkpoint-2000` আছে

## যা দরকার

| প্ল্যাটফর্ম | গতি | ১২ ঘণ্টায় উদাহরণ | খরচ |
|---|---|---|---|
| Kaggle T4 ×2 (বর্তমান) | ~1.6/s | ৬৪k | ফ্রি |
| Kaggle T4 ×2 (batch 8, seq 160) | ~2.5–3/s | ১০০–১৩০k | ফ্রি |
| AWS g5.2xlarge (A10G) spot | ~5–6/s | ২০০–২৫০k | ~$6–12 |
| IndiaAI A100 80GB | ~12–15/s | ৫০০–৬৫০k | ₹১,০০০–১,৬০০ (ভর্তুকিতে ~₹৬০০–৯৫০) |

CE ~২.৫-এ পৌঁছাতে আনুমানিক **৩–৫ লাখ উদাহরণ** দরকার → Kaggle T4-এ সম্ভব নয়।

## পরবর্তী অপশন

1. **Kaggle-এ উন্নত কনফিগে আরেক রাউন্ড** (ফ্রি, ~১১ ঘণ্টা) — batch 8 / seq 160 /
   max_steps 3000 / প্রতি ৫০০ স্টেপে dev eval। প্রত্যাশা: chrF ১৮–২৪।
2. **NLLB-600M-তে LoRA** (research track; CC-BY-NC) — শূন্য-শটেই ৪৫.৯,
   ফাইন-টিউনে ৪৭–৫০ সম্ভব। Apache track-এ ব্যবহার করা যাবে না।
3. **A100-তে mT5 পূর্ণ রাউন্ড** (IndiaAI/AWS) — CE ~২.৫, chrF ৩৫–৪৫ প্রত্যাশিত।

## ফাইল

- `kaggle/output/anukom-base-v1/` — চূড়ান্ত adapter + tokenizer
- `kaggle/output/ckpt/checkpoint-2000/` — optimizer/scheduler সহ পূর্ণ checkpoint (resume-যোগ্য)
- `kaggle/output/metrics.json`, `kaggle/output/predictions.jsonl` (৮০০ সারি)
