# কেন মডেল শিখতে পারছে না — নির্ণয় (১৪ ডিসেম্বর ২০২৬)

## সিদ্ধান্ত এক লাইনে

mT5 শিখতে পারছে না প্রধানত **কম্পিউট-স্বল্পতায় মাত্র ~১০২k উদাহরণ দেখেছে**
(≈1 epoch, CJK ভাষায় মাত্র ১০–১৫k করে), সঙ্গে **CJK ডেটার শব্দ**
(zh-তে ২৮% দৈর্ঘ্য-অসঙ্গত জোড়া) — continuation-এ decayed LR-এ একই ডেটা
আরও দেখানোয় লাভ প্রায় শূন্য (+0.25–0.54 chrF)।

## প্রমাণ-সারণি

| | mT5 v1 | mT5 v2 (continuation) | NLLB zero-shot |
|---|---|---|---|
| দেখা উদাহরণ | 64k (0.64 ep) | 102k (~1.02 ep) | — (pretrained MT) |
| CE loss | 24.3 → 4.7 | ~119 (logged, ≈4.7) স্থির | — |
| chrF++ en/zh/ja/ko | 12.25/10.96/10.61/11.70 | 12.64/11.44/11.15/11.95 | 45.85/34.86/34.89/35.57 |

- v2 predictions (800): ফাঁকা ০, কিন্তু গড় দৈর্ঘ্য রেফারেন্সের **৪৫–৪৯%**,
  "তিনি বলেন"-দিয়ে শুরু ১০–১৫%, hallucinated entity (নিউইয়র্ক বিশ্ববিদ্যালয়,
  ল্যাহরিশ বিশ্ববিদ্যালয়) — বাংলা লিখতে শিখেছে, অর্থ জোড়া দিতে পারেনি।
- v2 লগ: resume-এ LR 1.67e-5 থেকে decay; loss ~118–120-এ স্থির — plateau।

## ডেটা যাচাই (train_100k.jsonl, 99,943)

- বণ্টন: en 60,000 (60%), zh 15,000, ja 14,943, ko 10,000 — CJK প্রতিটি ১০–১৫%।
- zh সোর্স দৈর্ঘ্য median মাত্র ১৩ অক্ষর (খণ্ডাংশ); দৈর্ঘ্য-অনুপাত 0.3–3-এর
  বাইরে: zh ২৮%, ja ১০%, ko ১২%।
- নমুনা মিসম্যাচ: ko "더블 슈피리어 스위트" (hotel নামখণ্ড) →
  bn "ব্ল্যাকটাউন অলিম্পিক পার্ক" — সম্পূর্ণ অসম্পর্কিত জোড়া (OPUS mined শব্দ)।

## কনফিগ (kaggle/kernel/train.py)

- LoRA r=32, α=64, targets q/k/v/o/wi_0/wi_1/wo — 13.6M trainable (2.3%);
  embedding/LM-head হিমায়িত। base = mT5 LM (MT-trained নয়)।
- per_device_batch=1 × grad_accum=16 × 2 GPU; gradient checkpointing on;
  fp32+AMP on T4 → 1.6 উদাহরণ/সেকেন্ড (11 ঘণ্টায় 64k)।
- eval_strategy="no" — ট্রেনিং চলাকালে কোনো dev যাচাই নেই;
  continuation-এ cosine horizon 3200 হওয়ায় resumed LR ~1.5e-5 থেকে decay।

## NLLB বিপরীত শিক্ষা

শক্তিশালী MT মডেলকে বেশি LR/স্টেপ (v1: কার্যকর 4e-5, 48k) দিলে জ্ঞান ভাঙে
(−4.3 chrF); মৃদু রেসিপিতে (v2: α/r=1, lr 5e-6, 300 step) ক্ষতি নেই
(46.62 বনাম zero-shot 47.03, en-100)। অর্থাৎ দুর্বল LM-কে দরকার massive
exposure, শক্তিশালী MT-কে দরকার সূক্ষ্ম হাত।

## কী করলে শিখবে

1. উদাহরণ ৫–১০ গুণ বাড়ানো: ডিস্কে `release_v1` (1,088,301) ও
   `train_v1_balanced` (891,893) ইতিমধ্যে তৈরি — দরকার A10G/A100-শ্রেণির GPU
   বা batch/group_by_length দিয়ে T4 throughput বাড়ানো; CE ~2.5-তে ~৩–৫ লাখ
   উদাহরণ দরকার (sft_v1 রিপোর্টের হিসাব)।
2. CJK ফিল্টার: দৈর্ঘ্য-অনুপাত/script/alignment-score দিয়ে zh/ja/ko শব্দ বাদ।
3. Continuation নয়, fresh cosine cycle; প্রতি ২৫০–৫০০ স্টেপে dev chrF,
   সেরা checkpoint সংরক্ষণ।
4. ভাষা ভারসাম্য: CJK upsample (ja/ko/zh ×2–3) বা en downsample।
5. LoRA rank বাড়ানো বা full fine-tune; বিকল্পভাবে MT-pretrained ব্যাকবোন
   (MADLAD teacher পরিকল্পনা / research track-এ NLLB)।
6. নতুন good-quality bn–ja ১১৮২ অনুচ্ছেদ: ja-এর dev-gold হিসেবে রাখা;
   ট্রেনিংয়ে নিলে বাক্য-ভেঙে anneal-এ upweight — বাল্ক মিক্সে এর ওজন নগণ্য।

বর্তমান অবস্থা (১৪ ডিসেম্বর যাচাই): `anukom-train-v2` ও
`anukom-nllb-lora-v2` দুটোই COMPLETE — কোনো Kaggle রান চলছে না।
