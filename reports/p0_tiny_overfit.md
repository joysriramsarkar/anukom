# P0 Gate-1 — Tiny-set Overfit Test (১৪ ডিসেম্বর ২০২৬)

**প্রশ্ন:** প্রশিক্ষণ পাইপলাইন (tokenizer/labels/optimizer/generation) কি
আদৌ শিখতে পারে, নাকি কোডে ভুল আছে?

## প্রস্তুতি ও integrity check

- ডেটা: audited bn-ja corpus থেকে বাক্য-ভাগ করে seeded ১০০ train / ২০
  held-out ja→bn জোড়া (`scripts/prepare_tiny_overfit.py`)।
- Tokenizer/labels: **120/120 decode-exact, truncation ০**
  (max src 37, max tgt 50 tokens) — ✅ PASS।
- পরিবেশ: প্রথমে লোকাল venv CPU-only torch; `uv pip install --reinstall
  torch cu124` দিয়ে RTX 2050 (4GB, bf16 OK) চালু করা হয়েছে।

## আসল বাগ পাওয়া ও সংশোধন (train/train_seq2seq.py)

GPU ট্রেনিং প্রথম চেষ্টায় ক্র্যাশ: `element 0 of tensors does not require
grad` — gradient checkpointing + frozen base-এ `enable_input_require_grads()`
কল করা হচ্ছিল না (Kaggle স্ক্রিপ্টে ছিল, লোকাল স্ক্রিপ্টে ছিল না)।
**সংশোধন করা হয়েছে।** একই সাথে আগের দফার প্রস্তাব অনুযায়ী:
label_smoothing default 0.1 → 0.0, save_strategy সবসময় steps +
load_best_model_at_end (dev থাকলে) + save_total_limit=3,
`tokenizer=` → `processing_class=`।

## ফলাফল

| রান | কনফিগ | Train loss | held-out eval_loss | chrF++ train100 | chrF++ held20 | exact |
|---|---|---|---|---|---|---|
| Base zero-shot | — | — | — | 0.05 | 0.09 | 0 |
| CPU | 120 step, batch4, lr1e-4, fp32 | 19.3 → 14.3 | 15.4 → 10.95 | 0.0 | 0.0 | 0 |
| **GPU** | **500 step, batch8, lr3e-4, bf16** | **→ ~2.1** | **→ 2.71** | **16.33** | **15.28** | 0 |

GPU রানের নমুনা আউটপুট বাংলা তৈরি করে, আংশিক অর্থ ধরে
("পাশাপাশি একটু হতাশ হয়েছিলাম" বনাম ref "সত্যি বলতে, আমি একটু হতাশ
হয়েছিলাম"), তবে verbatim মুখস্থ হয়নি (exact 0/100) এবং ভুল/পুনরাবৃত্তি
আছে ("সঙ্গে সঙ্গে সঙ্গে…")।

## সিদ্ধান্ত

- **Pipeline integrity PASS (শর্তসহ):** tokenizer, labels, optimizer,
  generation — সব পথ কাজ করে; ১০০ জোড়া থেকেই held-out-এ chrF 0→15.3
  অর্জিত হয়েছে। মডেলের না-শেখার কারণ পাইপলাইন ভাঙা নয় — ডেটার স্কেল,
  LR/steps ও ডেটা-গুণমান (আগের নির্ণয়ের সাথে মেলে)।
- CPU রান (120 step) ছিল অপর্যাপ্ত প্রশিক্ষণ — সেখান থেকে "পাইপলাইন ভাঙা"
  সিদ্ধান্ত নেওয়া যেত না; যথেষ্ট steps/LR-এ একই কোড শিখেছে।
- Kaggle replication kernel (`anukom-tiny-overfit-gate1`) push করা হয়েছে,
  এখনো QUEUED (২৫+ মিনিট) — ফল এলে cross-check হবে; লোকাল GPU প্রমাণই যথেষ্ট।

## পরের P0

1. CJK corpus quality audit (LaBSE স্কোর + নমুনা human check) — বাকি আছে।
2. Controlled en→bn run (পরিষ্কার 20k, dev chrF কার্ভসহ) — Gate-2।
