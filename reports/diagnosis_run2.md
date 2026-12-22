# Anukom — ৫০০k run2 এর পর কেন লাভ কম, জাপানিজ COMET নামার কারণ ও পরের করণীয়

**তারিখ:** ২২ ডিসেম্বর ২০২৬ · **প্রেক্ষাপট:** `reports/comet_500k_run2_4000.md` (৫০০k run2: ALL COMET 0.6420, chrF++ 21.27, BLEU 2.21; NLLB 0.8139)

## ১. বাড়ছে না কেন?

1. **ট্রেনিং লস প্লেটো:** run2-এ step 100-এ loss 2.7745 → step 4000-এ 2.7127; ৪,০০০ step-এ মাত্র ~0.06 কমেছে, grad_norm ~1.5–2.0। অর্থাৎ এই ৫০০k ডেটা থেকে মডেল যা শিখতে পারত, প্রায় শিখে ফেলেছে; একই ডেটায় আরও step চালালে লাভ খুব কম।
2. **ডিমিনিশিং রিটার্ন স্পষ্ট:** ১০০k-resume → +১০k step on 500k: COMET +0.0143 (0.6245 → 0.6388); তারপর +৪k step on 500k: COMET মাত্র +0.0032 (0.6388 → 0.6420)। chrF++/BLEU বাড়ছে (+0.75 / +0.36), COMET প্রায় থেমে আছে — অর্থাৎ শব্দ-মিল বাড়ছে, কিন্তু অর্থ-বিশ্বস্ততা (adequacy) বাড়ছে না।
3. **মডেলের সীমা:** mT5-base (৫৮০M) একটি সাধারণ pretrained seq2seq, translation-specialist নয়; LoRA r=32-এ trainable মাত্র 13.57M (2.28%)। অন্যদিকে NLLB-200 distilled 600M শত শত ভাষার massive parallel data-তে ট্রেনিং করা translation-specialist। ৫০০k (~০.৯ epoch) বনাম NLLB-র billions-scale data — COMET-এ ~0.17 ব্যবধান স্বাভাবিক।
4. **ডেটা বড় নয় ও অসম:** ৫০০k-এ en ৮০.৫%, ja ১২.২%, zh ৩.৮%, ko ৩.৬%। চারটি অনুবাদ-দিক এক অ্যাডাপ্টারে শেখানো হচ্ছে; CJK-র প্রতিটি ভাষার ভাগই কম (বিশেষত zh/ko ~৪%)।

## ২. ডেটাগুলো কি ভালো না?

ডেটা একেবারে অকেজো নয়, কিন্তু **পর্যাপ্ত বড় নয়, skewed, noisy ও FLORES-ডোমেইন থেকে আলাদা**:

- ৫০০k pair-ই unique pair; FLORES devtest-এর সাথে source exact overlap = **0** (leakage নেই)।
- **কিন্তু** ১৯,৫৫৩টি source-এর >১টি ভিন্ন target (মোট ৪২,৭১৯ rows, ৮.৫%), ২৩,১৬৬ rows-এ source ডুপ্লিকেট (সর্বোচ্চ ৩১ বার) — inconsistent labels।
- **Fragment-heavy:** en-এর **৩৪.০%** source-এ sentence-ending punctuation নেই; **২১.৪%** source ≤২০ অক্ষর (software/UI/title/তালিকা); ১০% <১৫ অক্ষর। FLORES-এ পূর্ণ Wikipedia/news বাক্য — ডোমেইন mismatch।
- **রুক্ষ number-consistency heuristic** (শব্দে লেখা সংখ্যা ধরা পড়ে না, তাই indicative): en ৮.৭%, ja ১০.৮%, zh ২৪.২%, ko ৮.৪% source/target number multiset অমিল; zh-র ৫.২% row-এ length ratio চরম; ja-র ৮.৩% row-এ newline।
- **ja-র ডেটা মিশ্র:** public_bitext ২৭,৯০১ (৪৫.৭%), MADLAD synthetic ১৮,০১০ (২৯.৫%), Arena AI ১২,১৪৭ (১৯.৯%), verified ৩,০১৪ (৪.৯%) — প্রায় অর্ধেকই synthetic/AI-generated; qualitative scrutiny-তে কিছু ভুল/অদ্ভুত অনুবাদ আছে। `very_good` লেবেল semantic verifier পাস করেছে মাত্র, নেটিভ-কোয়ালিটি নিশ্চয়তা নয়।
- **NFC সমস্যা:** `data/sft_500k_v1.jsonl`-এ decomposed ড়/ঢ়/য় (base+nukta) **৫৯৯,৮৪৬** বার আছে; মডেল ভুল বানান-রূপ শিখছে। প্রেডিকশন NFC করলে পুরোনো ৫০০k-resume-এর chrF++ ১৯.৬৬ → ২০.৫২ বেড়েছে; ট্রেনিং টার্গেট NFC না করা বড় ঘাটতি।
- **ভুলের উদাহরণ (run2 pred vs ref):**
  - en: "4-month-old mice" → "4- মাসের বয়সী বাচ্চা" (mice → children); "Dalhousie University" → "ঢাকা বিশ্ববিদ্যালয়ের ডালহৌশিয়া বিশ্ববিদ্যালয়" (hallucinated "Dhaka University").
  - ja: "4 million people ... Rome" → "400 জনের বেশি মানুষ লন্ডনে আসেন" (4 million → 400, Rome → London)।
  - অর্থাৎ পৃষ্ঠতল Bengali মসৃণ হলেও entity/number/meaning-এ গুরুতর ভুল হচ্ছে; COMET এগুলো কঠোরভাবে ধরে।

## ৩. জাপানিজ COMET কমল কেন?

- COMET: ja 0.6367 → 0.6323 (**−0.0044**), কিন্তু একই সময়ে chrF++ 20.42 → **21.43** (+1.01), BLEU 1.42 → **1.81** (+0.39)।
- **পরিসংখ্যানগতভাবে এটি noise/neutral:** ২০০ বাক্যে paired COMET diff = **−0.00437**, SE 0.00502, 95% bootstrap CI **[−0.0141, +0.0054]** (0 ধারণ করে); new>old ৯৫, new<old ১০০, tie ৫ (`reports/ja_comet_paired_run2.json`)। ২০০-বাক্যের সাবসেটে ±০.০১ COMET ওঠানামা স্বাভাবিক।
- Ja-তে কিছু বাক্যে বাক্য-গঠন/শব্দ-মিল ভালো হয়েছে, কিন্তু কয়েকটি বাক্যে সংখ্যা/স্থান-নাম বদলে যাওয়ায় COMET (meaning-heavy) শাস্তি দিয়েছে। ২০০-নমুনার অস্থিরতা + fixed checkpoint-4000 (dev-এর উপর checkpoint select করা হয়নি) — তাই "জাপানিজ খারাপ হয়ে গেছে" বলা যায় না; বরং ja COMET প্লেটোতে, surface metric বেড়েছে।

## ৪. পরের করণীয় (গুরুত্বপূর্ণ ক্রমে)

1. **আগে ডেটা ঠিক করুন, তারপর GPU খরচ করুন:** পুরো SFT ডেটা NFC-নরমালাইজ; conflicting/duplicate source-target পরিষ্কার; fragment/short UI string বাদ বা আলাদা করুন; number/entity-check করা যাচাই করুন; en-এর আধিক্য কমিয়ে ja/zh/ko ব্যালান্স করুন (বা per-language LoRA/অ্যাডাপ্টার)।
2. **NLLB-এর সাথে তুলনায় MADLAD-শিক্ষক synthetic data:** বর্তমান MADLAD synthetic ja ~18k-ই উপকারী দেখাচ্ছে; domain-diverse (news/Wikipedia/encyclopedia) সাইটেশনসহ পরিষ্কার synthetic ডেটা বাড়ান, leakage ও non-Apache সোর্স এড়িয়ে।
3. **মূল্যায়ন পদ্ধতি:** ২০০/ভাষা সাবসেট নয়, পূর্ণ ১,০১২/ভাষা + একাধিক checkpoint/dev split ব্যবহার করে সিদ্ধান্ত নিন; ছোট পার্থক্যকে noise ভাবুন।
4. **ক্যাপাসিটি/রেসিপি:** একই ৫০০k-এ আরও ১০k step-এর বদলে (ক) নতুন পরিষ্কার ডেটা ১–২ epoch, (খ) per-language adapter বা larger LoRA/base (সুযোগমতো), (গ) NLLB distillation পরবর্তী ধাপ — Kaggle-এর ফ্রি GPU quota ২৬ ডিসেম্বর ফেরার পর।
5. **ওয়েব UI:** `app.py` আপডেট করে ডিফল্ট `mT5 500k run2` ও তুলনার জন্য `500k resume`, `mT5-clean`, `NLLB-600M` রাখা হয়েছে; লোকাল RTX 2050-এ `http://localhost:7860`-এ চলছে (`logs/webui.log`)।
