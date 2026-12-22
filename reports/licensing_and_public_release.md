# লাইসেন্স অডিট ও পাবলিক রিলিজ পরিকল্পনা

**তারিখ:** ১৫ ডিসেম্বর ২০২৬ · **প্রশ্ন:** (১) মডেল কি CC0 করা যাবে? (২) পরিষ্কার করা ডেটা Kaggle-এ পাবলিক করা যাবে?

## ১. মডেল CC0 করা যাবে?

**সংক্ষেপে:** পুরো মডেলকে *শুধু CC0* বলা যাবে না — তবে **কোড/অ্যাডাপ্টার CC0 + বেস ও وزن Apache-2.0/CC-BY-4.0** রেখে ব্যবহারিকভাবে সর্বাধিক উন্মুক্ত করা যায়। কারণগুলো:

1. **বেস `google/mt5-base` Apache-2.0** — এর copyright/NOTICE/লাইসেন্স টেক্সট বাদ দেওয়া যাবে না। Apache-2.0 derivative-কে অন্য লাইসেন্সে রাখার অনুমতি দেয়, কিন্তু mT5-এর অংশের attribution ও পেটেন্ট শর্ত বহাল থাকে; তাই "সম্পূর্ণ CC0" দাবি সঠিক হবে না। সঠিক লেবেল: `mT5-base (Apache-2.0) + Anukom delta (CC0)` অথবা পুরো রিলিজ `Apache-2.0`।
2. **ডেটার লাইসেন্সই আসল বাধা:** বর্তমানে চলা ক্লিন রান research-মিক্সে আছে NC (Samanantar CC-BY-NC-4.0, GlobalVoices NC-SA, TED2020 NC-ND), unknown (CCAligned/OpenSubtitles web-mined, BPCC) ও AI-জেনারেটেড curated bn–ja (লাইসেন্স অজানা) — এগুলো দিয়ে তৈরি ওজন CC0 বলা নিরাপদ নয়। এমনকি Track-A release-tier মিক্সেও ছিল CC-BY (Anuvaad/ALT/Tatoeba — attribution লাগে), CC-BY-SA (WikiMatrix), GPL (GNOME/KDE4/Ubuntu) ও research-only QED — ১৫ ডিসেম্বর অডিটে এগুলো শনাক্ত ও বাদ দেওয়া হয়েছে।
3. **CC0-র শর্ত:** CC0 মানে attribution/sharealike কিছুই লাগবে না। আমাদের প্রায় সব ডেটা CC-BY বা CC-BY-SA → মডেল-কার্ড/ATTRIBUTION-এ credit দেওয়া বাধ্যতামূলক; ফলে মডেল-ওজন CC0-তে ছাড়া মানে upstream শর্ত অমান্য করার ঝুঁকি। (NC/unknown/GPL বাদ দিলেও CC-BY-এর attribution থেকে যায়।)
4. **NLLB (CC-BY-NC)** `app.py`-তে এখনো আছে — রিলিজ মডেলে এটি থাকতে পারবে না; Track A mT5 মডেলই একমাত্র রিলিজ-আর্টিফ্যাক্ট।
5. **MADLAD-400-3B শিক্ষক (Apache-2.0)-এর সিন্থেটিক আউটপুট** Track A-তে যোগ করা নিরাপদ (তবে শিক্ষকের লাইসেন্স/উৎস model card-এ উল্লেখ থাকবে)।

**সুপারিশ:** (`master-plan.md`-এর সাথে সঙ্গতিপূর্ণ)
- কোড, স্ক্রিপ্ট, LoRA অ্যাডাপ্টার: **CC0-1.0** (আপনার নিজস্ব অংশ সম্পূর্ণ waiver) — অথবা সবকিছু এক রাখতে চাইলে Apache-2.0।
- মডেল ওজন (mT5-ভিত্তিক) : **Apache-2.0** (বেস mT5-এর সাথে সঙ্গতিপূর্ণ) — অথবা চাইলে **CC-BY-4.0**; সাথে `NOTICE`/`ATTRIBUTION.md` (Anuvaad, ALT, WikiMatrix, FLORES, MADLAD শিক্ষক, OPUS সাইটেশন) ও model card।
- রিলিজ-মডেল ট্রেন করতে হবে **শুধু license-clean ডেটায়** — `kaggle/data-release-clean` (এখন পুনর্গঠিত: Anuvaad + ALT + WikiMatrix মাত্র, ১৫৪,২৯৩ সারি মিক্স; QED/GPL/Tatoeba/NC/unknown বাদ) + ভবিষ্যতের MADLAD synthetic।
- curated bn–ja কর্পাস ও research মিক্স প্রাইভেট/রিসার্চ-টিয়ারে থাকবে; লাইসেন্স অস্পষ্ট থাকলে রিলিজে নয়।

## ২. ডেটা লাইসেন্স অডিট (release_v1_train_clean, 842,406 সারি)

| উৎস কর্পাস | সারি | লাইসেন্স (যাচাই) | পাবলিক রিলিজ? |
|---|---:|---|---|
| Anuvaad | 536,180 | **CC-BY-4.0** — OPUS পেজ ও upstream GitHub `LICENSE` দুটোতেই নিশ্চিত (১৫ ডিসে.) | ✅ CC-BY-SA-4.0 ডেটাসেটে (attribution সহ) |
| WikiMatrix | 239,072 | CC-BY-SA-4.0 | ✅ (share-alike প্রযোজ্য) |
| ALT | 39,402 | CC-BY-4.0 (OPUS পেজ) | ✅ (decontam-এর পর 39,373) |
| KDE4 | 12,287 | GPL (copyleft) | ❌ CC-BY-SA/CC0-এর সাথে অসঙ্গতিপূর্ণ — বাদ |
| GNOME | 9,424 | GPL/LGPL | ❌ — বাদ |
| Tatoeba | 3,495 | CC-BY-2.0-FR (ported) | ⚠️ সামঞ্জস্য যাচাই হয়নি — বাদ |
| Ubuntu | 2,153 | GPL | ❌ — বাদ |
| QED | 393 | **QCRI: research-only** (OPUS পেজে "made public for RESEARCH purpose only"; আগের manifest-এ ভুলভাবে CC-BY ট্যাগ ছিল) | ❌ — বাদ, manifest সংশোধিত |

**Release-মিক্সের বাইরের tier (research মিক্স `train_v1_balanced_clean`):** Samanantar (CC-BY-NC-4.0), GlobalVoices (NC-SA), TED2020 (NC-ND — derivative বিতরণে সীমা), CCAligned/OpenSubtitles (unknown/web-mined), BPCC (packaging CC-BY-4.0, source varies) → পাবলিক ডেটাসেটে নেই। Curated bn–ja (AI-জেনারেটেড, license unknown) → প্রাইভেট/রিসার্চ।

## ৩. যা করা হলো (১৫ ডিসেম্বর ২০২৬)

- **`scripts/build_public_dataset.py`** — release_v1_train_clean থেকে শুধু যাচাইকৃত অনুমোদিত উৎস (Anuvaad + ALT + WikiMatrix) নিয়ে:
  - **৮,১৪,৬২৫ জোড়া** (`bn_parallel_clean_train.jsonl`, ৪৯৩ MB) — en 770,330 (Anuvaad 536,180 + ALT 16,459 + WikiMatrix 217,691), ja 20,945, zh 18,589, ko 4,761 [সূত্র: `data/processed/public_open_summary.json`]
  - exact-dedup (০ ডুপ), 13-gram decontam (ALT-এর ২৯ সারি বাদ), per-row verified `license` কলাম
  - `eval.zip` — FLORES-200 devtest ২০০/ভাষা (CC-BY-SA-4.0)
  - `ATTRIBUTION.md` (উৎস, লাইসেন্স লিংক, পরিবর্তনের নোট, সাইটেশন, বাদ দেওয়ার কারণ) ও `README.md` (ডেটাসেট কার্ড)
  - Kaggle ডেটাসেট: **`joysriramsarkar/anukom-bn-clean-open`**, লাইসেন্স **CC-BY-SA-4.0**, পাবলিক (`private: False`, status `ready`; Kaggle CLI-তে `kaggle datasets create -p kaggle/data-public-open -u` লাগে — metadata-র `isPrivate` একা যথেষ্ট নয়) — https://www.kaggle.com/datasets/joysriramsarkar/anukom-bn-clean-open
- **Track-A রিলিজ-মিক্স পুনর্গঠিত** (`scripts/build_clean_mix.py`): শুধু পাবলিক-অনুমোদিত ৮১৪,৬২৫ সারি থেকে en-cap ১১০k → **১,৫৪,২৯৩ সারি** (en 109,998 / ja 20,945 / zh 18,589 / ko 4,761); `joysriramsarkar/anukom-data-release-clean` (প্রাইভেট) v3-এ আপলোড; আগের মিক্সে থাকা GPL/QED সারি বাদ।
- **manifest সংশোধিত:** `data/manifests/sources.yaml` — QED → research-only (tier unknown), Anuvaad → CC-BY-4.0 (verified)।
- **প্রাইভেটই থাকল:** `anukom-data-clean` (research মিক্স — NC/unknown/curated), `anukom-data-balanced`, `anukom-bnja-goodquality` (AI-Gen, license unknown)।

## ৪. আরও পাবলিক করতে চাইলে

- **NC/রিসার্চ pack (অপশনাল):** শুধু যাচাইকৃত NC/SA/attribution সারি (Samanantar, GlobalVoices, known-tier public_bitext; TED2020 ND ও unknown বাদ) 별도 ডেটাসেটে **CC-BY-NC-SA-4.0**-এ প্রকাশ করা যায় — বললে `scripts/build_public_dataset.py`-এ একটি `--tier nc` মোড যোগ করে দেব।
- **bn–ja curated কর্পাস:** আপনি যদি নিশ্চিত করতে পারেন যে এটি আপনার নিজের তৈরি/মালিকানাধীন, তাহলে আলাদা ডেটাসেটে (উদাহরণ CC-BY-4.0/CC0) প্রকাশ করা যেতে পারে; অন্যথায় প্রাইভেট রাখাই নিরাপদ।
- **CC0 মডেল দাবি:** বাস্তবসম্মত রিলিজ লেবেল = "Code/adapters: CC0-1.0 · Model weights: Apache-2.0 (base mT5) with ATTRIBUTION/NOTICE"।

## ৫. সব পরিষ্কার করা ডেটাসেট এখন পাবলিক (১৫ ডিসেম্বর ২০২৬)

ব্যবহারকারীর অনুরোধে (কোনো একটা নির্দিষ্ট ওপেন লাইসেন্সে নয়, "যে লাইসেন্সেই সম্ভব" — অর্থাৎ Kaggle-এর **Other (specified in description)** দিয়ে, যেখানে প্রতিটি সারির নিজস্ব upstream লাইসেন্স JSONL-এর ভেতরে `license` / `license_tier` / `corpus` / `provenance` ফিল্ডে সংরক্ষিত):

| Kaggle ডেটাসেট | আকার | পাবলিক? | লাইসেন্স ফিল্ড | দ্রষ্টব্য |
|---|---:|---|---|---|
| `joysriramsarkar/anukom-bn-clean-open` | 814,625 | ✅ | CC-BY-SA-4.0 | Anuvaad+ALT+WikiMatrix; ATTRIBUTION সহ |
| `joysriramsarkar/anukom-data-release-clean` | 154,293 | ✅ | CC-BY-SA-4.0 | Track-A clean SFT মিক্স (একই ৩ উৎসের subset + FLORES eval) |
| `joysriramsarkar/anukom-data-clean` | 171,081 | ✅ | Other (mixed/upstream) | research clean মিক্স — per-row license metadata; NC/ND/GPL/unknown/AI-gen সারি সহ, শর্ত: upstream শর্ত মানতে হবে ও takedown-on-request |
| `joysriramsarkar/anukom-bnja-goodquality` | 1,482 | ✅ | Other | AI-generated curated bn–ja কর্পাস; license undetermined, research/eval use |

**কেন "সব এক লাইসেন্সে" (যেমন CC0/CC-BY) নয়:** Kaggle-এর লাইসেন্স ফিল্ড একটি *গ্রান্ট* — আমরা শুধু সেই ডেটার লাইসেন্স দিতে পারি যার মালিকানা/অধিকার আমাদের। Anuvaad (CC-BY-4.0), WikiMatrix (CC-BY-SA-4.0), Samanantar (CC-BY-NC-4.0), TED2020 (NC-ND), GPL কোড-কর্পাস, unknown web-mined ও AI-gen কর্পাসের ওপর আমাদের রিলাইসেন্স করার অধিকার নেই; তাই এগুলোর জন্য একমাত্র সৎ উপায় **"Other" + per-row upstream license/provenance + takedown notice**। প্রথম দুটি ডেটাসেটে শুধু সেই সারিগুলোই আছে যেগুলো CC-BY-SA-4.0-এর সাথে সামঞ্জস্যপূর্ণ, তাই সেখানে স্পষ্ট CC-BY-SA-4.0 গ্রান্ট দেওয়া গেছে।

> আইনি নোট: এটি প্রকৌশলগত অডিট, আইনি পরামর্শ নয় — রিলিজের আগে প্রয়োজনে আইনি মতামত নিন।

## ৬. AI-জেনারেটেড ডেটার কপিরাইট প্রশ্ন (২২ ডিসেম্বর ২০২৬)

প্রশ্ন ছিল: প্রম্পট দিয়ে তৈরি ডেটা তো "আমার" — সেগুলো CC0/CC-BY করা যাবে না কেন?

- **প্রম্পট-আউটপুটে কপিরাইট থাকতে পারে, কিন্তু পুরোটার ওপর পূর্ণ অধিকার দাবি করা যায় না।** মানব-লেখকত্ব সাধারণত প্রম্পটের সৃজনশীল নির্বাচন/সাজানোর মধ্যে সীমিত (মার্কিন যুক্তরাষ্ট্রে শুধু মানব-লিখিত অংশ সুরক্ষিত; অন্যান্য বিচারব্যবস্থায় ভিন্ন)। তাই "এটি আমি তৈরি করেছি, এটা আমার CC0" বলা নিরাপদ নয়।
- **প্রোভাইডারের শর্ত আলাদা绷।** অনেক মডেল-প্রোভাইডার আউটপুট ব্যবহারের অনুমতি দেয়, কিন্তু ব্যবহার-নীতি (প্রতিদ্বন্দ্বী মডেল ট্রেনিং নিষেধ ইত্যাদি) ও attribution-শর্ত থাকতে পারে; provider-terms যাচাই না করে রিলাইসেন্স করা যায় না।
- **শিক্ষক-মডেলের লাইসেন্স ওজনের জন্য, আউটপুটের জন্য নয়।** MADLAD Apache-2.0 হলেও তার জেনারেট করা সারি স্বয়ংক্রিয়ভাবে Apache-2.0 নয়।
- **NC সারি:** কর্পাসটি যদি ঘোষিতভাবে CC-BY-NC হয় (Samanantar/NLLB), তবে সেই সূত্র থেকে আসা বা সেই শর্তে বিতরণ করা সারি NC-ই থাকবে; AI-জেনারেটেড হলেও নয়-বাণিজ্যিক সীমা মুছে যায় না।
- **unknown-provenance:** শর্তই অজানা → মেনে চলা অসম্ভব → রিলিজে নয়, শুধু research; per-row `license`/`provenance` মেটাডেটা রাখতে হবে।
- **ব্যবহারিক নিয়ম:** (১) প্রতিটি সারির উৎস/লাইসেন্স মেটাডেটা রাখো; (২) যে ডেটার অধিকার আছে কেবল সেটাই রিলিজ করো; (৩) AI-জেনারেটেড সারি রিলিজ করতে হলে provider-terms clearance + upstream contamination নেই — এটা নিশ্চিত করে নিজের মালিকানার লাইসেন্সে ছাড়ো; অন্যথায় "Other + upstream terms + takedown" পথে।
- এআই-জেনারেটেড curated bn–ja কর্পাস তাই `anukom-bnja-goodquality`-তে "Other" লেবেলে research/eval ব্যবহারে রাখা হয়েছে, রিলিজ-SFT মিক্সে নয়।

> এটি প্রকৌশলগত অডিট, আইনি পরামর্শ নয়।
