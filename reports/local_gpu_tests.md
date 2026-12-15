# Local GPU Small Test Suite (RTX 2050) — ১৪ ডিসেম্বর ২০২৬

**Harness:** `scripts/_local_gpu_tests.py` — এক প্রসেসে ধারাবাহিক রান,
প্রতিটিতে fresh mT5-base + LoRA, শেষে generation chrF (beam 4)।
ডেটা: Gate-1-এর একই 100 train / 20 held-out ja→bn জোড়া।

## ফলাফল

| টেস্ট | কনফিগ | Train loss (প্রথম→শেষ) | chrF++ train100 | chrF++ held20 | exact |
|---|---|---|---|---|---|
| overfit8 | 8 জোড়া, 200 step, lr 3e-4 | 13.69 → **0.80** | 11.04 | 7.79 | 2/100 |
| lr 3e-5 | 100 জোড়া, 250 step | 18.27 → 15.85 | 0.05 | 0.00 | 0 |
| lr 1e-4 | 100 জোড়া, 250 step | 17.67 → 6.91 | 1.42 | 1.23 | 0 |
| lr 3e-4 (both) | 100 জোড়া, 250 step | 13.59 → 3.25 | **14.03** | **12.56** | 0 |
| enc-only | lr 3e-4, 250 step | 19.05 → 17.50 | 0.02 | 0.00 | 0 |
| dec-only | lr 3e-4, 250 step | 13.98 → 3.59 | 10.07 | 10.09 | 0 |

প্রসঙ্গ: Gate-1 GPU রান (একই ডেটা, lr 3e-4, 500 step, both) দিয়েছিল
train chrF 16.33 / held 15.28 — এই স্যুইটের lr3e-4/250-step ফল তারই
কাছাকাছি (সামঞ্জস্য ✓)।

## সিদ্ধান্ত

1. **Memorization capacity আছে (Gate A/C PASS):** 8 জোড়ায় loss 0.8-এ
   নেমেছে — tokenizer/labels/optimizer পথ সম্পূর্ণ কাজ করে।
2. **LR নির্ধারক:** 250 স্টেপে 3e-5 ≈ কিছুই না, 1e-4 সামান্য, 3e-4 কার্যকর।
   (নোট: এখানকার arg-LR × α/r=2 = কার্যকর adapter LR; Kaggle v1 ছিল
   arg 5e-5 → কার্যকর 1e-4 — এই স্যুইটের lr3e-5 ও lr1e-4-এর মাঝামাঝি।)
3. **Decoder LoRA-ই মূল:** decoder-only ≈ both-এর 70–80% শেখে;
   encoder-only কার্যত কিছুই শেখে না (হিমায়িত decoder/head বাংলা
   আউটপুট-বণ্টন বদলাতে পারে না)।
4. Full fine-tune লোকাল 4 GB-তে Adam state-এর কারণে সম্ভব নয় —
   Kaggle T4 (16 GB)-তে পরের P0 ধাপ হিসেবে বাকি আছে।

প্রতি রান ~4–5 মিনিট (eval generationসহ)।
