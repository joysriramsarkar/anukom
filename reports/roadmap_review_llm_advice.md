# রোডম্যাপ পর্যালোচনা — "Many-to-One → সাবলীল বাংলা" LLM-পরামর্শ বনাম Anukom-এর প্রকৃত অবস্থা

**তারিখ:** ১৫ ডিসেম্বর ২০২৬ · **পর্যালোচনার উৎস:** ব্যবহারকারীর দেওয়া ধাপে-ধাপে পরামর্শ (Gemma-2/Qwen-2.5 + QLoRA + back-translation + DPO) · **তুলনা:** `master-plan.md` ও আমাদের পরিমাপকৃত ফলাফল (`comet_baseline.md`, `why_not_learning.md`, `local_gpu_tests.md`)

## সংক্ষিপ্ত রায়

পরামর্শের **দিক (data quality > model, back-translation, SFT→DPO, COMET+মানব মূল্যায়ন, বাংলা-নির্দিষ্ট চ্যালেঞ্জ) সঠিক** এবং এর বড় অংশ আমাদের master-plan-এ ইতিমধ্যেই আছে। কিন্তু এটি **আমাদের প্রকৃত সীমাবদ্ধতা (GPU/বাজেট/লাইসেন্স/CPU-লেটেন্সি গেট) উপেক্ষা করে** লেখা এবং কয়েকটি তথ্যগত ভুল আছে। সরাসরি "Gemma-2-9B/Qwen-2.5-7B QLoRA + 4090/A100" পথে গেলে বর্তমান খরচ/হার্ডওয়্যারে তা চলবে না —而造成 বাস্তব বাধা (mT5-এর কম এক্সপোজার, ভুল LR, নোংরা CJK ডেটা) পরামর্শে অনুপস্থিত।

## ১. যা সঠিক এবং আমরা ইতিমধ্যে করছি

| পরামর্শের পয়েন্ট | আমাদের অবস্থা |
|---|---|
| ডেটার মানই ৯০% | `clean_large_datasets.py` (script/length/whitened/entity/repetition ফিল্টার) + exact dedup + 13-gram decontam + COMET-ভিত্তিক যাচাই — পরিচ্ছন্ন মিক্স তৈরি ও Kaggle-এ আপলোড করা হয়েছে |
| Back-translation = সাবলীলতার গোপন কৌশল | ধারণা সঠিক; আমাদের **৩.০M বাংলা mono বাক্য** (`data/interim/mono/bnwiki.jsonl`) ও Apache-2.0 MADLAD-400-3B শিক্ষক আছে — bn→en/ja/... পিছনের দিকের সিন্থেটিক ডেটা পরবর্তী ধাপে বানানো যায় (এখন কার্নেলে শুধু ja/ko/zh→bn সামনের দিক চলছে) |
| সিন্থেটিক ডেটা (শিক্ষক মডেল) | `kaggle/madlad-synth/generate.py` (MADLAD-400-3B, 4-bit, T4, ৮ ঘণ্টা বাজেট) — **এই মুহূর্তে RUNNING**; আউটপুট আসার পর `scripts/prepare_synthetic.py` (ফিল্টার+ডিডাপ+decontam) দিয়ে পরিষ্কার করা হবে |
| SFT → DPO/ORPO | master-plan-এর P5; **এখনো শূন্য preference pair ও কোনো DPO কোড নেই** — DPO-র আগে ৫–১০ হাজার chosen/rejected জোড়া বানাতে হবে, যা পরের ধাপ (তখন পর্যন্ত SFT-ই অগ্রাধিকার) |
| COMET প্রধান মেট্রিক | ১৫ ডিসেম্বর থেকে মাপা হচ্ছে (`reports/comet_baseline.md`); BLEU/chrF++-এর সীমাবদ্ধতা আমরা হাতেনাতে দেখেছি (mT5-এর chrF++ ১২ কিন্তু COMET ০.৫৪) |
| Tokenizer/লেটেন্সি | mT5 SentencePiece বাংলা যুক্তবর্ণ ঠিকভাবে ডিকোড করে; NLLB CT2 INT8 CPU ~১.০ বাক্য/সে (গেট ≤1s) — পরীক্ষিত |
| বাংলা-নির্দিষ্ট চ্যালেঞ্জ (idiom, আপনি/তুমি register, সাধু-চলিত মিশ্রণ) | বৈধ; master-plan-এর G4 (style) ও `docs/style_guide.md`-এ আছে; বর্তমান ডেটায় register/style ট্যাগ নেই — মানব-যাচাই ও curated টিয়ারে যোগ করতে হবে |

## ২. ভুল বা সংশোধনযোগ্য দাবি

| পরামর্শে যা বলা হয়েছে | বাস্তবতা / সংশোধন |
|---|---|
| "NLLB-200 ডেটাসেট/মডেল ব্যবহার করুন" | NLLB-200 ওজন **CC-BY-NC-4.0** — master-plan-এর Track A রিলিজে নিষিদ্ধ (শুধু research baseline); NC মডেলের সিন্থেটিক আউটপুটও Apache রিলিজে মেশানো যাবে না। আমাদের baseline NLLB শুধু তুলনার জন্য। |
| "mT5 বা mBART-50 দীর্ঘ প্রসঙ্গ/সৃজনশীলতায় দুর্বল" | বাক্য-স্তরের NMT-তে দীর্ঘ প্রসঙ্গ/সৃজনশীলতা প্রাসঙ্গিক নয়। আসল পার্থক্য: **mT5 masked-LM (MT-pretrained নয়)** — তাই massive exposure লাগে; **mBART-50 (MIT) ও MADLAD-400 (Apache-2.0) MT-pretrained** — এগুলো Track A-র জন্য ভালো বিকল্প। |
| "Gemma-2 (9B/27B), Aya-23, Qwen-2.5, Llama-3.1 বেস" | লাইসেন্স: Gemma-2 = **Gemma Terms of Use** (OSI ওপেন নয়), Aya-23 = **CC-BY-NC** (রিলিজে অনুপযুক্ত), Llama = **Community License**; শুধু **Qwen-2.5 (Apache-2.0)** Track A-র সাথে সঙ্গতিপূর্ণ। কিন্তু ৭B+ LLM **CPU-তে ১ বাক্য/সেকেন্ড গেট ভাঙে** (৪-vCPU-তে چند সেকেন্ড/বাক্য) এবং রিলিজ-টার্গেট ৫৮০M — তাই LLM可作为 별도 research ট্র্যাক, Track A-র প্রতিস্থাপন নয়। |
| "FLORES-200 ডেটাসেট ট্রেনিংয়ে ব্যবহার করুন" | FLORES-200/FLORES+ **শুধুই eval**; প্রকল্পের নিয়মে ট্রেনিং নিষিদ্ধ। আমরা বরং ১৩-gram decontam চালিয়ে release-মিক্স থেকে ৪টি contaminated en সারি বাদ দিয়েছি। |
| "Tatoeba ব্যবহার করুন" | en–bn Tatoeba মাত্র ~৫.৭k, ছোট ও অনিয়মিত — smoke test-এ সীমিত। |
| "সিঙ্গেল RTX 4090/A100-তে Unsloth + QLoRA" | আমাদের কাছে নেই: লোকাল **RTX 2050 4GB**, AWS ব্লকড (G-quota 0, **$20 hard cap**), Kaggle ১×T4 16GB ~৩০ GPU-ঘণ্টা/সপ্তাহ। T4-তে 7–9B QLoRA টেকনিক্যালি সম্ভব কিন্তু ধীর (~ mT5-base LoRA-র চেয়ে ১০–২০× ধীর), ১২ ঘণ্টায় ৫–১০ হাজার উদাহরণের বেশি নয়। |
| "GPT-4o/Claude 3.5 Sonnet দিয়ে সিন্থেটিক ডেটা" | কোনো API কী নেই, খরচের সীমা $20; Apache শিক্ষক **MADLAD-400-3B** দিয়ে একই কাজ চলছে। |
| "DPO-তে ৫–১০ হাজার chosen/rejected" | এখন ০ জোড়া; "Google Translate-স্টাইল আক্ষরিক অনুবাদ" rejected বানানো যুক্তিসঙ্গত, কিন্তু প্রথমে SFT ভিত্তি দরকার (বর্তমান mT5 COMET ০.৫৪)। |

## ৩. পরামর্শের বড় ফাঁক — যা আমাদের ডেটা বলে

আমাদের রানের প্রমাণ (`why_not_learning.md`, `local_gpu_tests.md`, `comet_baseline.md`):

1. **mT5-এর মৌলিক দুর্বলতা: LM-only, MT-pretrained নয়** → শেখার জন্য অনেক বেশি এক্সপোজার দরকার (আনুমানিক ৩–৫ লাখ উদাহরণ)। আগের রানগুলো মাত্র ৬৪k–১০২k দেখেছিল (০.৬–১ epoch)।
2. **LR ভুল ছিল:** লোকাল sweep-এ effective 3e-4 শেখে, effective 1e-4 (আগের Kaggle রান) প্রায় কিছুই শেখে না। নতুন ক্লিন রানে arg 1.5e-4 × α/r=2 = কার্যকর 3e-4 দেওয়া হয়েছে।
3. **CJK ডেটা নোংরা ছিল** (৪০–৪৮% ভুল): v3 balanced রান পুরনো unfiltered ফাইল পড়েছিল; ক্লিন মিক্স ট্রেনিংয়ে ঢোকানোই হয়নি।
4. **COMET-এ ব্যবধান:** NLLB ০.৮১৩৯ বনাম সেরা mT5 ০.৫৩৭৭ — ২৯ COMET পয়েন্ট। এটাই আসল লক্ষ্য।
5. **পরীক্ষার জন্য এবং কম খরচে সবচেয়ে সম্ভাবনাময় বিকল্প যা পরামর্শে নেই:** Apache/MIT **MT-pretrained ব্যাকবোন** — MADLAD-400-825M/450M (Apache-2.0) বা mBART-50 (MIT) — mT5-এর বদলে। mT5-এর পূর্ণ epoch শেষেও COMET ~০.৬–০.৭ থাকলে এটি হওয়া উচিত পরের Track A পরীক্ষা, LLM নয়।

## ৪. আমাদের সীমায় পরামর্শের গ্রহণযোগ্য রূপ

| পরামর্শের ধাপ | আমাদের বাস্তবায়ন |
|---|---|
| ধাপ ১ বেস মডেল | mT5-base Track A (চলমান ক্লিন রান, effective LR 3e-4); এরপর MADLAD-400-825M/mBART-50 MT-pretrained পরীক্ষা; Qwen2.5-7B QLoRA = শুধু ভবিষ্যৎ Track C (নতুন ২৪GB GPU বাজেট পেলে) |
| ধাপ ২ ডেটা | (ক) Track A release-tier পরিষ্কার মিক্স: `kaggle/data-release-clean` — **১৫৮,৯৫১ সারি** (en 109,989 + ja 23,549 + zh 18,589 + ko 6,824; attribution/sharealike only; decontam-এ ৪ সারি বাদ); (খ) research ক্লিন মিক্স: `kaggle/data-clean` (১৭১,০৮১ সারি, ২,৭৪৪ curated bn–ja সহ) — চলমান কার্নেল এটিই ব্যবহার করছে; (গ) MADLAD সিন্থেটিক → `prepare_synthetic.py` → মিক্সে যোগ (Track A-তে বৈধ, শিক্ষক Apache) |
| ধাপ ৩ ট্রেনিং | LoRA r32 α64, eff LR 3e-4, batch 8×accum2 (OOM হলে 4×4→2×8 fallback), fp16+grad-ckpt, cosine 5200 step, ১১ঘণ্টা time-budget, প্রতি ৫০০ স্টেপে ৬৪-বাক্য dev chrF মনিটর, FLORES-200 চার ভাষার eval+preds |
| ধাপ ৩ (DPO) | স্থগিত — প্রথমে SFT COMET উন্নত হোক; তারপর বাংলা-বিশিষ্টি/register ভিত্তি করে ৫–১০k preference pair বানিয়ে DPO/ORPO |
| ধাপ ৪ বাংলা চ্যালেঞ্জ | idiomatic/register/সাধু-চলিত: ডেটাসেটে register-ট্যাগিং ও curated সাহিত্য/সংবাদ টিয়ার যোগ করা; human MQM ও style guide ফেজে |
| ধাপ ৫ মূল্যায়ন | COMET (wmt22-comet-da) প্রতিবার; মানব MQM নমুনা; LLM-as-judge অফলাইনে সম্ভব নয় (API নেই) |

## ৫. অগ্রাধিকার তালিকা (আপডেটেড)

1. **চলমান ক্লিন mT5 রান** (`joysriramsarkar/anukom-train-clean`, research clean mix) শেষ হলে predictions নামিয়ে COMET + chrF++ মূল্যায়ন; `monitor.jsonl`-এর dev chrF++ বক্ররেখা দেখা।
2. **MADLAD সিন্থেটিক** (`joysriramsarkar/anukom-madlad-synth`) শেষ হলে `scripts/prepare_synthetic.py` → পরিষ্কার synthetic → ক্লিন মিক্সে যোগ।
3. **Track A release-tier রান** (dataset `joysriramsarkar/anukom-data-release-clean`, ১৫৮,৯৫১ সারি) — Kaggle-এর একসাথে ২টি GPU-সেশন সীমার কারণে কার্নেল আপডেট আটকে আছে; স্লট খালি হলে push করতে হবে।
4. mT5 পূর্ণ epoch-এর পরও COMET গেট থেকে অনেক দূরে থাকলে **MADLAD-400-825M / mBART-50** MT-pretrained Track A পরীক্ষা।
5. LLM পথ (Qwen2.5-7B QLoRA) — বাজেট/২৪GB GPU পেলে আলাদা Track C, কখনো v1-এর ব্লকার নয়।
