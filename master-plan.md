# বাংলা অনুবাদ AI — একক মাস্টারপ্ল্যান

**প্রকল্প:** অনুকম / Anukom  
**লক্ষ্য:** ইংরেজি, চীনা, জাপানি ও কোরিয়ান (এবং পরবর্তীতে আরও ভাষা) থেকে সরল, প্রাঞ্জল, নির্ভুল বাংলায় অনুবাদ — একটি ছোট, একক-কাজের মডেল দিয়ে।  
**সংস্করণ:** ১.০ · ৯ ডিসেম্বর ২০২৬

> এই নথিটিই প্রকল্পের একমাত্র authoritative পরিকল্পনা। `plan.md`, `pranjol-roadmap-bn.md` এবং `bangla-translation-ai-roadmap.md`-এর সব বৈধ সিদ্ধান্ত, ডেটা-কৌশল, প্রশিক্ষণ-রেসিপি, মূল্যায়ন, ডিপ্লয়মেন্ট ও ঝুঁকি এখানে একত্র করা হয়েছে। যেখানে নথিগুলো পরস্পরবিরোধী ছিল, সেখানে একটি সচেতন সিদ্ধান্ত নেওয়া হয়েছে এবং §১৪-এ তার কারণ লিপিবদ্ধ আছে।
>
> **বাস্তবায়ন অবস্থা:** [`reports/STATUS.md`](reports/STATUS.md) · **স্টাইল গাইড:** [`docs/style_guide.md`](docs/style_guide.md)

---

## ০. এক পাতায় পুরো পরিকল্পনা

| প্রশ্ন | চূড়ান্ত উত্তর |
|---|---|
| কী বানাচ্ছি | একটি encoder–decoder NMT মডেল; ইনপুট `en / zh-Hans / ja / ko → bn`; শুধু অনুবাদ, কোনো চ্যাট/কোড/গণিত নয় |
| মূল আকার | **Anukom-Base: ৫৮০M** (mT5-base); Anukom-Small ১৫০–২৫০M (distilled); Anukom-Quality ১.৩B (ঐচ্ছিক) |
| ভিত্তি | শূন্য থেকে প্রিট্রেন **নয়** — প্রমাণিত বহুভাষিক মডেল ফাইন-টিউন + জ্ঞান-ডিস্টিলেশন |
| Teacher | **MADLAD-400-3B-MT** (Apache-2.0), প্রয়োজনে IndicTrans2-1B (MIT) দিয়ে EN→BN বুস্ট |
| Student | **mT5-base (৫৮০M, Apache-2.0)** — লাইসেন্স-নিরাপদ প্রধান পথ |
| গবেষণা-বেসলাইন | NLLB-200-distilled-600M (CC-BY-NC) — শুধু তুলনা ও গবেষণা, বাণিজ্যিক রিলিজে নয় |
| LLM ট্র্যাক | Qwen3 + LoRA শুধু পরীক্ষামূলক ফলব্যাক; প্রধান পথ নয় |
| ডেটার মাত্রা | EN→BN ৫–১০ লাখ পরিষ্কার জোড়া; প্রতিটি CJK ১–৩ লাখ (মানব + সিনথেটিক); গোল্ড ২০–৫০ হাজার |
| প্রশিক্ষণ | Teacher QLoRA → Student distillation/SFT → style SFT → DPO → আকার কমানো |
| মূল্যায়ন | COMET প্রধান, chrF++ সহায়ক, BLEU শুধু diagnostic; ২–৩ জন মানুষের অন্ধ MQM |
| ডিপ্লয় | CTranslate2 INT8 + FastAPI + Gradio; ৪ vCPU VPS-এ চলে |
| সময় | **৮ সপ্তাহে EN→BN MVP, ১২ সপ্তাহে ৪-ভাষা beta, ১৬ সপ্তাহে v1.0** |
| বাজেট | **$১০০–৩০০** (GPU ভাড়া + VPS; ১.৩B ও বড় সিনথেটিক রাউন্ডে $৪০০ পর্যন্ত) |
| লাইসেন্স | নিজের কোড ও ওজন Apache-2.0; MIT কম্পোনেন্ট OK; NC ওজন বা NC-শর্তযুক্ত ডেটা রিলিজে নয় |

**সাফল্যের এক-বাক্য সংজ্ঞা:**  
> একটি ৫৮০M মডেল, যা FLORES+/নিজস্ব গোল্ড সেটে বেসলাইন NLLB-600M-এর চেয়ে কমপক্ষে ১ COMET পয়েন্ট ভালো, সংখ্যা/নাম/নেতিবাচকতা ৯৯%+ অটুট রাখে, এবং CPU-তে সেকেন্ডে এক বাক্য অনুবাদ করে।

---

## ১. লক্ষ্য, সীমানা ও অ-লক্ষ্য

### ১.১ ব্যবহার-কেস

1. সংবাদ ও প্রবন্ধ: EN/ZH/JA/KO → প্রমিত চলিত বাংলা।
2. ওয়েবসাইট/অ্যাপের UI ও সহায়তা-টেক্সট: ছোট বাক্য, ভদ্র রেজিস্টার।
3. প্রযুক্তি-ডকুমেন্টেশন: পরিভাষা-সঙ্গতি ও কোড/URL/placeholder অটুট।
4. দীর্ঘ লেখা (পরবর্তী সংস্করণ): অনুচ্ছেদ/ডকুমেন্ট-স্তরে সংগতি।
5. সাবটাইটেল ও কথোপকথন: সংক্ষিপ্ত, স্বাভাবিক বাক্য।

### ১.২ সীমানা

- ইনপুট: এক থেকে কয়েক বাক্য (v1-এ সর্বোচ্চ ~৫১২ টোকেন); ডকুমেন্ট-মোড v1.5-এ।
- আউটপুট: শুধু বাংলা অনুবাদ। ব্যাখ্যা, সারাংশ, বিকল্প, মন্তব্য নয়।
- ভাষা: v1-এ `en, zh-Hans, ja, ko`; হিন্দি ও অন্যান্য ভাষা পরে।
- ডিকোডিং: deterministic (`do_sample=False`, beam ৪–৫)।
- অজানা নাম: প্রতিষ্ঠিত বাংলা রূপ → ট্রান্সলিটারেশন → প্রয়োজনে মূল লিপি বন্ধনীতে।

### ১.৩ অ-লক্ষ্য (সচেতনভাবে বাদ)

- সাধারণ প্রশ্নোত্তর, চ্যাট, যুক্তি, কোড-জেনারেশন, গণিত।
- শূন্য থেকে বড় প্রিট্রেন; ৭B+ জেনারেল LLM।
- একাধিক target ভাষা; ব্যবহারকারী target বদলাতে পারবে না।
- আবেগ/সৃজনশীল পুনর্লিখন; মূল লেখার বাইরে তথ্য যোগ।
- "সব ভাষা" দাবি — v1-এ চারটি সোর্স ভাষাই পরিমাপযোগ্য পরিসর।

### ১.৪ "প্রাঞ্জল" — লিখিত সংজ্ঞা

| নীতি | করণীয় | এড়াতে হবে |
|---|---|---|
| অর্থ আগে | সব তথ্য, negation, সংখ্যা, তারিখ, নাম, একক, URL অটুট | সুন্দর করতে গিয়ে তথ্য বাদ/যোগ |
| স্বাভাবিক চলিত বাংলা | ছোট সক্রিয় বাক্য, প্রচলিত শব্দ, প্রয়োজনেই বাক্য ভাঙা | ইংরেজি/চীনা/জাপানি ধাঁচের আক্ষরিক passive |
| সরল ≠ শিশুসুলভ | প্রযুক্তিশব্দ সহজ করা, অর্থ না বদলে | কঠিন শব্দ ফেলে অর্থ নষ্ট |
| রেজিস্টার | UI/সহায়তায় `আপনি`; উৎস অন্তরঙ্গ হলে `তুমি` | প্রতি বাক্যে `আপনি`, বা অনুমানভিত্তিক লিঙ্গ/বয়স |
| নাম ও পরিভাষা | প্রতিষ্ঠিত বাংলা রূপ; নাহলে একটাই ট্রান্সলিটারেশন; ব্র্যান্ড/কোড অপরিবর্তিত | একই নামে তিন বানান |
| সংখ্যা | উৎসের সংখ্যা অটুট; বাংলা অঙ্ক চাইলে deterministic post-conversion | মডেলকে সংখ্যা "লিখতে" দেওয়া |
| বিরামচিহ্ন | বাংলা `।`, স্বাভাবিক কমা/প্রশ্ন; list/bullet সংরক্ষণ | ইংরেজি semicolon/quotation-এর আক্ষরিক নকল |
| JA/KO কর্তা-লোপ | প্রসঙ্গ থেকে নিরপেক্ষ কর্তা; অনিশ্চিত হলে কর্তা-হীন স্বাভাবিক বাংলা | অনুমান করে `সে/তিনি/তারা` বসানো |
| ZH গঠন | topic–comment ও measure word বাংলায় প্রাকৃতিকভাবে | `একটি গাড়ি একখানি…` ধরনের আক্ষরিকতা |

**উদাহরণ**

```text
EN : Due to unforeseen circumstances, the event has been postponed indefinitely.
✘  : অপ্রত্যাশিত পরিস্থিতির কারণে অনুষ্ঠানটি অনির্দিষ্টকালের জন্য স্থগিত করা হইয়াছে।
✔  : অপ্রত্যাশিত কারণে অনুষ্ঠানটি স্থগিত করা হয়েছে। নতুন তারিখ এখনো জানানো হয়নি।

ZH : 该功能目前仅对部分地区开放。
✔  : এই সুবিধাটি এখন শুধু কিছু অঞ্চলে পাওয়া যায়।

JA : ご利用前に必ず注意事項をご確認ください。
✔  : ব্যবহারের আগে অবশ্যই সতর্কতাগুলি পড়ুন।

KO : 결제가 완료되면 확인 이메일을 보내드립니다.
✔  : পেমেন্ট সম্পন্ন হলে আমরা একটি নিশ্চিতকরণ ইমেল পাঠাব।
```

এই স্টাইল-চুক্তি একইভাবে ব্যবহৃত হবে: (ক) মানব-অ্যানোটেশন, (খ) teacher prompt, (গ) chosen/rejected preference pair, (ঘ) MQM রুব্রিক — চার জায়গায় একই নিয়ম।

---

## ২. স্থাপত্য ও মডেল-কৌশল

### ২.১ কেন encoder–decoder

| বিকল্প | রায় | কারণ |
|---|---|---|
| **Encoder–decoder (T5/mT5/NLLB/IndicTrans2)** | **প্রধান** | উৎস-বোঝা ও বাংলা-জেনারেশন আলাদা; এক কাজে দক্ষ; হ্যালুসিনেশন কম; CPU-তে দ্রুত |
| Decoder-only LLM + LoRA | পরীক্ষামূলক | CJK বোঝে ভালো, কিন্তু বাংলা টোকেনাইজেশন ব্যয়বহুল ও আউটপুট ধীরে উন্নত হয়; প্রম্পট-শিল্প বাড়তি |
| Scratch tiny Transformer | ভবিষ্যৎ গবেষণা | লাইসেন্স/ডেটা নিয়ন্ত্রণ সবচেয়ে ভালো, কিন্তু গুণমান ঝুঁকি বেশি |

### ২.২ তিনটি ট্র্যাক ও কখন কোনটি

| ট্র্যাক | Base | উদ্দেশ্য | লাইসেন্স | কখন |
|---|---|---|---|---|
| **A — প্রধান (open)** | mT5-base ৫৮০M + MADLAD-3B teacher | রিলিজযোগ্য ৪-ভাষা মডেল | Apache-2.0 | ডিফল্ট |
| **B — দ্রুত গবেষণা** | NLLB-200-distilled-600M/1.3B + LoRA | সবচেয়ে কম খরচে baseline/MVP; গুণমানের ঊর্ধ্বসীমা মাপা | CC-BY-NC | ব্যক্তিগত/গবেষণা; বাণিজ্যিক রিলিজ নয় |
| **C — LLM পরীক্ষা** | Qwen3-1.7B/4B + LoRA | CJK বা document-context-এ A/B | Apache-2.0 (মডেলভেদে) | A-এর CJK দুর্বল হলে |

**নিয়ম:** একটাই রিলিজ-আর্টিফ্যাক্ট — Track A। Track B শুধু baseline, evaluation ও দ্রুত শেখার জন্য। Track C কখনোই v1-এর ব্লকার নয়।

### ২.৩ প্রোডাক্ট আর্কিটেকচার

```mermaid
flowchart LR
  A[ইনপুট] --> B[Unicode NFC + পরিষ্কার]
  B --> C[ভাষা শনাক্ত: fastText]
  C --> D{সোর্স}
  D -->|EN / হিন্দি| E[IndicTrans2-1B ফাইন-টিউন / mT5 EN-হেড]
  D -->|ZH / JA / KO| F[mT5-580M ৪→BN student]
  D -->|অন্যান্য| G[ভবিষ্যৎ: একই mT5]
  E --> H[পোস্ট-প্রসেস + গ্লসারি + যাচাই]
  F --> H
  H --> I[বাংলা আউটপুট]
```

- **v1:** একটি mT5-580M student-ই চার ভাষা সামলাবে; EN→BN-এ IndicTrans2-1B শুধু auxiliary teacher/booster হিসেবে।
- **রাউটিং:** প্রথমে এক মডেলই রাখা হবে (simple deployment)। EN→BN-এ যদি স্পষ্ট ঘাটতি থাকে, তখন IndicTrans2-হেড যোগ হবে — কিন্তু ব্যবহারকারী একই API দেখবে।

### ২.৪ আকার-মই

| সংস্করণ | প্যারামিটার | ব্যবহার | নোট |
|---|---:|---|---|
| Anukom-Small | ১৫০–২৫০M | মোবাইল/এজ, সাবটাইটেল | distilled; গুণমান ছাড় দিতে হবে |
| **Anukom-Base** | **৫৮০M** | সাধারণ ব্যবহার, ওয়েব API | **প্রধান রিলিজ** |
| Anukom-Quality | ১.০–১.৩B | দীর্ঘ লেখা, উচ্চ-গুণমান | ঐচ্ছিক; আলাদা চেকপয়েন্ট |
| Anukom-Quantized | Base-এর INT8/INT4 | CPU/কম RAM | INT8 ডিফল্ট |

**সাইজ-নিয়ম:** "মান আগে, আকার পরে।" ৪-ভাষার জন্য ৪০০M-এর নিচে নামলে CJK-তে ক্ষতি হতে পারে; তাই ৫৮০M-ই মূল লক্ষ্য, ২০০M শুধু distillation-এর পর।

### ২.৫ টোকেনাইজার

- mT5-এর SentencePiece ভোকাবই রাখা হবে — নতুন টোকেনাইজার বানানো v1-এর ঝুঁকি নয়।
- বাংলা fertility (token/word) মাপতে হবে; mT5-এ বাংলা তুলনামূলক ব্যয়বহুল হলে ভবিষ্যৎ সংস্করণে ৩২k shared SentencePiece (bn+en+zh+ja+ko, byte_fallback, character_coverage ≥0.9995) পরীক্ষা।
- IndicTrans2 ব্যবহার করলে `IndicProcessor`-এর pre/post-processing বাধ্যতামূলক।
- টোকেনাইজার ও মডেল ভার্সন একসাথে freeze; embedding resize করলে সেটাও version control-এ।

### ২.৬ সিদ্ধান্ত-ম্যাট্রিক্স

```text
বাণিজ্যিক/ওপেন রিলিজ?
  ├─ হ্যাঁ → Track A: mT5-580M + Apache teacher; NLLB ওজন বাদ
  └─ না   → Track B: NLLB-600M/1.3B দ্রুত baseline, তারপরও A-তে converge

GPU ≤ 24GB?
  ├─ হ্যাঁ → QLoRA/LoRA (teacher 4-bit; student LoRA বা 8-bit)
  └─ না   → 40–80GB: teacher QLoRA comfort + student full FT

CJK গুণমান যথেষ্ট?
  ├─ হ্যাঁ → এক mT5-580M-এ ৪ ভাষা
  └─ না   → pivot synthetic + IndicTrans2/CJK teacher ensemble; শেষ উপায় Qwen3 track

সময় ≤ ৮ সপ্তাহ?
  ├─ হ্যাঁ → শুধু EN→BN MVP (Track B দিয়ে দ্রুত, Track A দিয়ে রিলিজযোগ্য)
  └─ না   → ১৬-সপ্তাহের পূর্ণ ৪-ভাষা পথ
```

---

## ৩. ডেটা মাস্টারপ্ল্যান

> প্রকল্পের ৭০% শ্রম ডেটায়। "কম মানের ১ কোটি বাক্যের চেয়ে ভালো মানের ৫ লাখ বাক্য বেশি দামি।"

### ৩.১ উৎস ও লাইসেন্স

| উৎস | কী পাওয়া যায় | ব্যবহার | লাইসেন্স/সতর্কতা |
|---|---|---|---|
| **BPCC / BPCC-Human** | ~২৩০M En–Indic bitext; ~২.২M gold; human subsets | EN→BN প্রধান | packaging CC0/CC-BY; মূল লেখার copyright যাচাই |
| **Samanantar** | En–Bn ~৪৯.৭M বাক্য | EN→BN ভলিউম | **CC-BY-NC-4.0**; noisy; source-wise dedup |
| **OPUS** (OpenSubtitles, WikiMatrix, TED, GNOME, KDE, Ubuntu) | বহু ডোমেইন En–Bn | রেজিস্টার-বৈচিত্র্য | সোর্সভেদে আলাদা লাইসেন্স |
| **ALT / Asian Language Treebank** | ~২০k En বাক্য, ১৩ ভাষা; bn/ja/zh আছে, ko নেই | dev/test ও সমান্তরাল | CC BY 4.0; কিছু subset NC-SA |
| **NLLB mined bitext / CCMatrix** | zh–bn, ja–bn, ko–bn candidate | শুধু কঠোর ফিল্টারের পর | web-mined, misaligned, PII সম্ভব |
| **Tatoeba / GlobalVoices** | ছোট, মানুষ-লেখা | প্রাথমিক trial, purity check | সোর্সভেদে CC-BY |
| **FLORES+** | dev ৯৯৭ + devtest ১,০১২ বাক্য, ২০০+ ভাষা | **শুধু evaluation** | CC BY-SA 4.0; ট্রেনে নিষিদ্ধ |
| **IN22-Gen/Conv** | En→Indic benchmark | শুধু evaluation | AI4Bharat শর্ত |
| **নিজস্ব Gold-4B** | ৪ ভাষা × ৮–১০ ডোমেইন × ৫০০–১,০০০ বাক্য | train/dev/test | নিজের মালিকানা; সবচেয়ে দামি |
| **বাংলা মনোলিঙ্গুয়াল** | সংবাদ, উইকি, সাহিত্য (কপিরাইট-মুক্ত), সরকারি নথি | backtranslation, style, continued pretraining | উৎস-লাইসেন্স রেকর্ড |

### ৩.২ পরিমাণের লক্ষ্য (staged, guarantee নয়)

| স্তর | EN→BN | ZH→BN | JA→BN | KO→BN | মোট |
|---|---:|---:|---:|---:|---:|
| **MVP (সপ্তাহ ৮)** | ৫–৮ লাখ | — | — | — | ~৮ লাখ |
| **Beta (সপ্তাহ ১২)** | ৮–১০ লাখ | ১.৫–২ লাখ | ১.৫–২ লাখ | ১–১.৫ লাখ | ~১২ লাখ |
| **v1.0 (সপ্তাহ ১৬)** | ১০–১৫ লাখ | ২–৩ লাখ | ২–৩ লাখ | ১.৫–২ লাখ | ~১৮ লাখ |
| **Gold (মানব-যাচাই)** | ১০–২০k | ৫–১০k | ৫–১০k | ৫–১০k | ২০–৫০k |

- প্রতিটি CJK সংখ্যার অন্তত ৩০–৫০% human-verified বা human-post-edited; বাকি best-of-N synthetic।
- ২,০০০–৪,০০০ বাক্যের **private held-out test** (৪ ভাষা × ৫০০–১,০০০), double-annotated; কখনো ট্রেনে নয়।
- Dev/early-stop: ৪ × ৫০০।

### ৩.৩ ডেটা-স্কিমা

```json
{
  "id": "bpcc-en-bn-000123",
  "src_lang": "en",
  "tgt_lang": "bn",
  "source": "The committee has not yet reached a decision.",
  "target": "কমিটি এখনো সিদ্ধান্ত নেয়নি।",
  "domain": "news",
  "style": "simple",
  "provenance": "human_gold",
  "license": "CC-BY-4.0",
  "qe_score": 0.91,
  "split": "train",
  "hash": "sha1:..."
}
```

- `provenance`: `human_gold | human_postedit | public_bitext | teacher_direct | teacher_pivot | backtranslation`
- `style`: `simple | formal | journalistic | conversational | technical | literary | academic`
- `split`: `train | dev | test`; hash দিয়ে leakage প্রতিরোধ।
- প্রতিটি ফাইলের পাশে `*.meta.json`: উৎস URL, ডাউনলোড তারিখ, লাইসেন্স, ফিল্টার-ভার্সন, সংখ্যা।

### ৩.৪ পরিষ্কার করার পাইপলাইন (ক্রমিক)

```text
raw
 → Unicode NFC + control-char removal + whitespace/punctuation normalize
 → language ID (fastText lid.176) confidence ≥ 0.90
 → length: 1–100 words (train), 3–60 (gold); ratio 0.5–2.0 (0.7–1.4 gold)
 → script check: target ≥ 90% Bengali chars; Latin শুধু অনুমোদিত entity
 → entity/number/date/unit conservation regex
 → LaBSE cosine ≥ 0.75  অথবা  LASER ≥ 1.06
 → MinHash dedup (5-gram, Jaccard 0.8) + exact dedup
 → decontaminate vs FLORES+/IN22/ALT/own-test (13-gram)
 → COMET-QE (CometKiwi) threshold; নিচের ২০–৩০% বাদ
 → human audit ২০০ random pair; threshold calibrate
 → parquet + meta + hash
```

**বাংলা-নির্দিষ্ট যত্ন:** যুক্তাক্ষর ভাঙা, অনুস্বার/চন্দ্রবিন্দুর অসঙ্গতি, রোমান-বাংলা মিশ্রণ, অতিরিক্ত ZWJ/ZWNJ — আউটপুটেও একই যাচাই।

### ৩.৫ সিনথেটিক ডেটা — মূল অস্ত্র

**ক. Teacher direct (CJK→BN)**  
সোর্স মনোলিঙ্গুয়াল → MADLAD-3B (বা ensemble) → ৩–৫টি রূপ → rerank:

```text
score = 0.55 × COMET-QE
      + 0.20 × style-rule pass
      + 0.15 × entity/number conservation
      + 0.10 × length-ratio closeness
```

**খ. Pivot (CJK→EN→BN)**  
শুধু supplement: CJK–EN শক্ত জোড়া → EN পাশে নিজের EN→BN → পুনরায় যাচাই। Pivot ভুল দ্বিগুণ হয়, তাই pivot ডেটা direct-এর চেয়ে কম ওজনে (≤20%)।

**গ. Backtranslation (BN→EN)**  
আসল বাংলা → EN → আবার BN; round-trip LaBSE ≥ 0.90 এবং সংখ্যা/নাম অটুট থাকলে গ্রহণ। এটি EN→BN ভলিউম ও প্রাঞ্জলতা দুই-ই বাড়ায়।

**ঘ. Hard-negative / preference**  
মডেলের শুষ্ক আউটপুট = rejected; মানুষ-সম্পাদিত প্রাঞ্জল = chosen। ৫–১০ হাজার জোড়া।

**ঙ. সতর্কতা:** বাণিজ্যিক API-র আউটপুট দিয়ে প্রতিযোগী মডেল প্রশিক্ষণ অনেক শর্তে নিষিদ্ধ। তাই teacher হবে **ওপেন-ওয়েট** (MADLAD/IndicTrans2/Qwen); API ব্যবহার করলে শর্ত লিখিতভাবে যাচাই।

### ৩.৬ সোনার সেট (Gold-4B)

- ৪ ভাষা × ৮ ডোমেইন (সংবাদ, কথোপকথন, প্রযুক্তি, সাহিত্য, সরকারি, বিজ্ঞান, ব্যবসা, দৈনন্দিন) × ৫০–১০০ বাক্য।
- প্রতিটি অনুবাদ: translate → self-review → second reviewer → adjudication।
- **ট্রেন/ডেভ/টেস্ট আলাদা**; test কখনো train-এ নয়।
- Gold সেট training-এ ৩–৫× oversample; test-এ কেবল held-out অংশ।

### ৩.৭ স্টাইল গাইড

- ২–৩ পৃষ্ঠা, ৫০+ literal↔simple উদাহরণ।
- চার জায়গায় এক: annotation, teacher prompt, preference pair, human rubric।
- পরিভাষা-তালিকা (glossary) আলাদা CSV/JSON: `{source_term, bn_term, do_not_translate, domain}`।
- নাম-নীতিমালা: প্রতিষ্ঠিত বাংলা রূপ → ট্রান্সলিটারেশন → মূল লিপি বন্ধনীতে।

### ৩.৮ ডেটা-গভর্ন্যান্স

- প্রতিটি ডেটাসেটের data card: উৎস, লাইসেন্স, পরিমাণ, ফিল্টার, সীমাবদ্ধতা।
- DVC বা Hugging Face Datasets-এ ভার্সন; `raw → norm → clean → synth → final` প্রতিটি ধাপে hash।
- পরীক্ষামূলক সেটের n-gram fingerprint সংরক্ষণ; নতুন ডেটা এলে decontamination পুনরায়।
- PII scrub: email, ফোন, ঠিকানা; প্রযোজ্য হলে pseudonymize।

### ৩.৯ দুই-ট্র্যাক লাইসেন্স নীতি

প্রকল্পে দুই ধরনের আউটপুট থাকবে — **গবেষণা-মডেল** ও **পরিচ্ছন্ন রিলিজ**। তাই প্রতিটি রেকর্ডে `license_tier` থাকবে:

| টিয়ার | উদাহরণ | গবেষণা-মিক্স | Apache রিলিজ |
|---|---|---|---|
| `open` | নিজের Gold, CC0 | ✅ | ✅ |
| `attribution` | ALT, Tatoeba, CC-BY | ✅ | ✅ (attribution সহ) |
| `sharealike` | Wikipedia, WikiMatrix, FLORES+ | ✅ | শুধু মডেল-ওজন; ডেটা পুনঃবিতরণে শর্ত |
| `nc` | Samanantar, TED2020, GlobalVoices, NLLB | ✅ | ❌ |
| `unknown` | BPCC, OpenSubtitles, CCMatrix, CCAligned | ✅ | ❌ (legal review ছাড়া) |

**নিয়ম:** `data/interim`-এ সব টিয়ার থাকতে পারে; কিন্তু `data/processed/release/` শুধু `open + attribution (+ sharealike নীতি মেনে)` থেকে তৈরি হবে। দুই মিক্স আলাদা ফাইলে, আলাদা hash-এ। রিলিজ-মডেলের model card-এ কোন টিয়ার বাদ দেওয়া হয়েছে তা স্পষ্ট থাকবে।

---

## ৪. প্রশিক্ষণ কারিকুলাম

### ৪.১ ফেজ-ওভারভিউ

| ফেজ | সময় | কাজ | আউটপুট | গেট |
|---|---|---|---|---|
| **P0 — Baseline** | সপ্তাহ ০–১ | স্পেক, স্টাইল গাইড, eval harness, ৪ বেসলাইন | বেসলাইন রিপোর্ট | সব মেট্রিক মাপা |
| **P1 — Data v1** | সপ্তাহ ১–৪ | ডাউনলোড, ক্লিন, ডিডুপ, গোল্ড ৫k, সিনথেটিক পাইলট ১ লাখ | `train_v1`, `dev`, `test` | human audit ≥90% |
| **P2 — Teacher** | সপ্তাহ ৩–৬ | MADLAD QLoRA + best-of-N | teacher v1 + ১–২M সিনথেটিক | QE pass ≥70% |
| **P3 — Student SFT** | সপ্তাহ ৫–৮ | mT5-580M distill/SFT; EN→BN | `anukom-base-en-v1` | EN COMET ≥ baseline+1 |
| **P4 — MVP deploy** | সপ্তাহ ৮ | CT2 INT8 + API + Gradio | **লাইভ EN→BN MVP** | p95 latency gate |
| **P5 — 4-language** | সপ্তাহ ৯–১২ | CJK direct+pivot, balanced retrain, gold oversample | `anukom-base-v0.9` | কোনো ভাষায় collapse নেই |
| **P6 — Style + DPO** | সপ্তাহ ১০–১৩ | style SFT, ৫–১০k preference, DPO/CPO | `anukom-base-style` | human ≥4.0 |
| **P7 — Compress** | সপ্তাহ ১২–১৪ | ২০০M distilled, INT8/ONNX/CT2 | `anukom-small`, `anukom-base-int8` | গুণমান ≤1 COMET drop |
| **P8 — Release** | সপ্তাহ ১৪–১৬ | doc-level eval, model card, v1.0 | GitHub + HF release | সব release gate |

### ৪.২ P0 — বেসলাইন (কোডের আগে)

1. ৪ ভাষার জন্য ১,০০০ করে পরীক্ষার বাক্য (গোপন সেটের অংশ)।
2. চালাও: MADLAD-400-3B, NLLB-600M, IndicTrans2-1B/dist-200M, Google Translate।
3. মাপো: COMET, chrF++, BLEU (diagnostic), length ratio, entity accuracy, human spot-check ৫০টি।
4. ফলাফল: `reports/baseline.md` — এটাই সব উন্নতির তুলনাবিন্দু।

**নিয়ম:** baseline না মেপে কোনো ফাইন-টিউন নয়।

### ৪.৩ P2 — Teacher adaptation (ঐচ্ছিক কিন্তু সুপারিশকৃত)

MADLAD-3B আগে থেকেই শক্তিশালী; তাই প্রথমে **শূন্য-শট** evaluate করো। শুধু নিম্ন-স্কোর ডোমেইনে QLoRA:

```yaml
model:
  name: google/madlad400-3b-mt
  load_in_4bit: true
  bnb_4bit_compute_dtype: bfloat16
  bnb_4bit_quant_type: nf4

lora:
  r: 64
  alpha: 128
  dropout: 0.05
  target_modules: ["q", "k", "v", "o", "wi_0", "wi_1", "wo"]

training:
  learning_rate: 1.0e-4
  num_train_epochs: 2
  per_device_train_batch_size: 2
  gradient_accumulation_steps: 16
  max_source_length: 512
  max_target_length: 512
  lr_scheduler_type: cosine
  warmup_ratio: 0.03
  weight_decay: 0.01
  bf16: true
  gradient_checkpointing: true
  eval_steps: 500
  metric_for_best_model: eval_comet
```

- ডেটা: ২০–৫০k gold + ২–৫ লাখ পরিষ্কার সমান্তরাল, balanced sampling।
- Early stop; ২ এপচের বেশি নয় (বেস-জ্ঞান ক্ষয় এড়াতে)।
- আউটপুট: teacher v1; এটাই সিনথেটিক ডেটার প্রধান ইঞ্জিন।

### ৪.৪ P3 — Student distillation ও SFT

**Student init:** `google/mt5-base` (৫৮০M)।

**ধাপ ক — Continued pretraining (ঐচ্ছিক):** ১–২B টোকেন বাংলা মনোলিঙ্গুয়াল + সমান্তরাল-মিশ্রণ, masked LM বা translation objective। 4090-এ LoRA, A100-তে full FT। লক্ষ্য: বাংলা fluency ও tokenizer-সামঞ্জস্য।

**ধাপ খ — Sequence-level distillation:**

```text
D_kd = { (src, teacher_best_bn) }   # ১–২M, QE-filtered
D_gold = { (src, human_bn) }        # ২০–৫০k, ৩–৫× oversample

Stage A: CE(student, teacher_best) on D_kd        (৭০%)
Stage B: CE(student, human_gold) on D_gold ∪ D_kd (৩০% human)
```

**কনফিগ (mT5-580M, 4090 → LoRA; A100 → full FT):**

```yaml
training:
  method: lora            # 4090; A100-তে method: full
  lora_r: 64
  lora_alpha: 128
  learning_rate: 1.0e-4   # LoRA; full FT: 2e-5
  num_train_epochs: 3
  per_device_train_batch_size: 4
  gradient_accumulation_steps: 16
  max_source_length: 256
  max_target_length: 256
  label_smoothing_factor: 0.1
  bf16: true
  gradient_checkpointing: true
  eval_steps: 500
  save_total_limit: 3
  metric_for_best_model: eval_comet
  early_stopping_patience: 2
```

**ভাষা-ব্যালেন্স:** temperature sampling `T=5`, মোটামুটি `en 0.40 · zh 0.20 · ja 0.20 · ko 0.15 · other 0.05`। Gold সেট ৩–৫×।

**Decoding (eval/inference):** beam ৪–৫, `length_penalty=1.0`, `no_repeat_ngram_size=3`, max নতুন টোকেন ২৫৬।

### ৪.৫ P5 — CJK কৌশল

1. **Direct teacher:** CJK → বাংলা সরাসরি; সবচেয়ে ভালো গুণমান।
2. **Pivot:** CJK → EN (শক্ত মডেল) → নিজের EN→BN; ≤20% ওজন।
3. **NLLB-বেসলাইন:** শুধু তুলনা; রিলিজে নয়।
4. **মানব-যাচাই:** প্রতিটি CJK-তে কমপক্ষে ৫k human-checked; না হলে "বিশেষজ্ঞ" দাবি নয়।
5. **Collapse monitor:** প্রতি এপচে ভাষা-ভিত্তিক COMET; কোনো ভাষা ৩ পয়েন্টের বেশি পড়লে সেই ভাষার ডেটা বাড়াও বা ওজন কমাও।

### ৪.৬ P6 — Style SFT ও DPO

**Style SFT:** ২০–৫০k gold simple pair, LR `5e-6–1e-5` (full) বা `5e-5` (LoRA), ২ এপচ, আলাদা dev-এ early stop। লক্ষ্য: আক্ষরিকতা কমানো, রেজিস্টার একরকম করা।

**Preference data:** ৫–১০k triplet `{prompt, chosen (প্রাঞ্জল), rejected (শুষ্ক/আক্ষরিক)}`।

**DPO/CPO:**

```yaml
beta: 0.1
learning_rate: 5.0e-7
num_train_epochs: 1
per_device_train_batch_size: 2
gradient_accumulation_steps: 8
max_length: 512
max_prompt_length: 256
```

- DPO শুধু তখন, যখন style SFT-এর পরও একই ভুল ফিরে আসে।
- সাধারণ chat-alignment নয়; শুধু অনুবাদ-স্টাইল পছন্দ।

### ৪.৭ P7 — Compression

| ধাপ | পদ্ধতি | লক্ষ্য |
|---|---|---|
| Distill | teacher/580M → ২০০M student, sequence-level KD | ≤1 COMET drop |
| Prune | layer pruning + embedding tying | মেমরি কম |
| Quantize | INT8 dynamic (CT2/ONNX) | ~৫০% আকার, ১.৫–২× গতি |
| INT4 | GPTQ/AWQ, শুধু প্রয়োজন হলে | এজ/ব্রাউজার |

**ডিফল্ট রিলিজ:** FP16 ও INT8; INT4 আলাদা "experimental" ট্যাগে।

---

## ৫. মূল্যায়ন ও রিলিজ-গেট

### ৫.১ টেস্ট-সেট (কখনো ট্রেনে নয়)

| সেট | আকার | উদ্দেশ্য |
|---|---|---|
| FLORES+ dev/devtest | ৯৯৭ / ১,০১২ প্রতি ভাষা | আন্তর্জাতিক তুলনা |
| IN22-Gen/Conv | ১,০২৪ / ১,৫০৩ En→Indic | ইংরেজি-কেন্দ্রিক যাচাই |
| ALT test | ~২০k-এর split | এশীয় ভাষা |
| **নিজস্ব Gold-4B test** | ৪ × ৫০০–১,০০০ | আসল রায়; double-annotated |
| **Adversarial set** | ২০০–৪০০ | সংখ্যা, negation, নাম, দীর্ঘ বাক্য, বাংলিশ |
| Doc-level set | ১০ × ৫০০–১,০০০ শব্দ | সংগতি, সর্বনাম, গ্লসারি, ফরম্যাট |

### ৫.২ স্বয়ংক্রিয় মেট্রিক

| মেট্রিক | কী মাপে | গেটে ভূমিকা |
|---|---|---|
| **COMET** (`wmt22-comet-da`) | অর্থ + fluency | **প্রধান** |
| **chrF++** | অক্ষর/শব্দ-স্তর | সহায়ক |
| BLEU | শব্দ-ওভারল্যাপ | শুধু diagnostic |
| COMET-QE (`CometKiwi`) | reference-free গুণমান | ডেটা-ফিল্টার, চূড়ান্ত রায় নয় |
| Entity/number accuracy | সংখ্যা/নাম/তারিখ/URL | কঠোর |
| Length ratio | ০.৮৫–১.১৫ | কঠোর |
| Script compliance | বাংলা অক্ষর, ভাঙা যুক্তাক্ষর | কঠোর |
| Repetition rate | 3-gram পুনরাবৃত্তি | কঠোর |
| Latency | p50/p95 | ডিপ্লয় গেট |

### ৫.৩ মানব-মূল্যায়ন

- ২–৩ জন মাতৃভাষী, মডেলের নাম লুকানো (blind), একই ১০০–２００ বাক্য।
- ৫-পয়েন্ট: adequacy, fluency, simplicity, terminology, format।
- MQM error taxonomy: mistranslation, omission, addition, number, name, register, grammar, punctuation।
- Inter-annotator agreement: Krippendorff's α ≥ 0.67; না হলে rubric পুনঃ-calibrate।
- লক্ষ্য: গড় ≥ ৪.০/৫ (v1.0), ≥ ৩.৮ (MVP)।

### ৫.৪ ডকুমেন্ট-স্তর

- ৫০০–১,০০০ শব্দের ১০টি ডকুমেন্ট (সংবাদ, প্রযুক্তি, সাহিত্য, সরকারি)।
- যাচাই: সর্বনাম/কোরেফারেন্স, পরিভাষা-সঙ্গতি, অনুচ্ছেদ-সংগতি, বুলেট/নম্বর/কোড ব্লক সংরক্ষণ।
- পদ্ধতি: বাক্য-বিভাজন → প্রসঙ্গসহ অনুবাদ (আগের ১–২ বাক্য) → পুনঃজোড়া → গ্লসারি-যাচাই।

### ৫.৫ Release gates

| গেট | শর্ত | ব্যর্থ হলে |
|---|---|---|
| **G0 Baseline** | চার বেসলাইনের রিপোর্ট সম্পূর্ণ | ডেটা/মেট্রিক ঠিক করো |
| **G1 Data** | human audit ≥90% acceptable; decontamination pass | ফিল্টার কড়া করো |
| **G2 EN MVP** | COMET ≥ baseline+1; chrF++ ≥55; entity ≥99%; human ≥3.8; p95 ≤1s | ডেটা/এপচ বাড়াও |
| **G3 4-language** | প্রতিটি CJK COMET ≥0.80; কোনো ভাষায় ≥3 পয়েন্ট collapse নয়; human ≥3.6 | সেই ভাষার ডেটা/ওজন বাড়াও |
| **G4 Style** | human simplicity ≥4.0; literal-pattern <5% | preference data বাড়াও |
| **G5 Release** | EN COMET ≥0.86; CJK ≥0.80; chrF++ ≥58/50; hallucination <1%; INT8 ≤1 COMET drop; p95 CPU ≤1.5s (২০০ শব্দ) | রিলিজ পিছাও, কিন্তু গেট নামাও না |

> সংখ্যাগুলো প্রাথমিক target; প্রথম baseline-এর পর নিজের ডেটায় পুনঃ-calibrate করো। COMET 0–1 স্কেলে; ০.৮৬ = ৮৬/১০০।

### ৫.৬ Error-analysis চক্র

প্রতি রাউন্ডে ২০০ বাক্য হাতে পড়ো; শ্রেণিবিন্যাস করো: শব্দানুবাদ, হ্যালুসিনেশন, সংখ্যা, নাম, সমাস, রেজিস্টার, বিরামচিহ্ন, কর্তা-লোপ। যে শ্রেণিতে সবচেয়ে বেশি ভুল, পরের রাউন্ডের ডেটা সেখানে বাড়াও। COMET বাড়লেও বাংলা কর্কশ হলে ডেটার মানে ফিরে যাও।

---

## ৬. ইনফারেন্স ও ডিপ্লয়মেন্ট

### ৬.১ পাইপলাইন

```text
Input
 → 01 Normalize: NFC, control chars, whitespace
 → 02 Language ID: fastText lid.176 (en/zh/ja/ko + unknown)
 → 03 Segment: pysbd / IndicNLP (long text)
 → 04 Protect: URLs, emails, numbers, code, placeholders, glossary terms
 → 05 Translate: CT2 INT8, beam 4, deterministic
 → 06 Restore: entities, glossary, punctuation spacing
 → 07 Validate: number/name conservation, script, length, repetition
 → 08 QE (optional): CometKiwi; নিম্ন হলে "review" ফ্ল্যাগ
 → Output
```

### ৬.২ সার্ভিং

| উপাদান | সিদ্ধান্ত |
|---|---|
| রূপান্তর | `ctranslate2` INT8; বিকল্প ONNX Runtime |
| API | FastAPI `POST /v1/translate`, batch, rate limit, timeout |
| UI | Gradio v1; পরে সাধারণ HTML/JS |
| হোস্ট | ৪ vCPU / ৮GB VPS (৫–১২ ডলার/মাস); GPU শুধু ট্রেনিং |
| কনটেইনার | Docker + systemd/nginx + HTTPS |
| মেমরি | INT8 মডেল ~০.৬–১.২GB |
| Latency | ২০ শব্দে p95 ≤৩০০ms; ২০০ শব্দে ≤১.৫s |
| লগ | সম্মতিভিত্তিক; PII ছাড়া; error stream → ডেটা-রাউন্ড |

### ৬.৩ API চুক্তি

```json
POST /v1/translate
{
  "text": "Source text",
  "source_lang": "auto",
  "target_lang": "bn",
  "style": "simple",
  "domain": "general",
  "glossary": {"Artificial Intelligence": "কৃত্রিম বুদ্ধিমত্তা"}
}
```

```json
{
  "translation": "…",
  "source_lang": "en",
  "target_lang": "bn",
  "quality_flag": "ok",
  "latency_ms": 412
}
```

- `target_lang` শুধু `bn`; অন্য মানে 400।
- `style` v1-এ `simple` ডিফল্ট; অন্য মান ignored/experimental।
- গ্লসারি max ৫০ entry; forced decoding বা post-replace।

### ৬.৪ দীর্ঘ টেক্সট

- v1: বাক্য-বিভাজন + ব্যাচ অনুবাদ + পুনঃজোড়া; আগের ১–২ বাক্য প্রসঙ্গ হিসেবে।
- v1.5: ৫১২-টোকেন স্লাইডিং উইন্ডো (১২৮ ওভারল্যাপ), গ্লসারি-নিয়ন্ত্রণ।
- v2: LongT5/LED বা retrieval-based context, যদি ডেটা থাকে।

---

## ৭. প্রকৌশল, রিপো ও MLOps

### ৭.১ রিপো কাঠামো

```text
anukom/
├── README.md
├── LICENSE                     # Apache-2.0 (কোড ও নিজের ওজন)
├── pyproject.toml
├── configs/
│   ├── model.yaml
│   ├── teacher_qlora.yaml
│   ├── student_sft.yaml
│   ├── style_sft.yaml
│   ├── dpo.yaml
│   └── eval.yaml
├── data/
│   ├── raw/                    # DVC/HF, git-ignored
│   ├── norm/
│   ├── clean/
│   ├── synthetic/
│   ├── gold/
│   ├── eval/                   # FLORES+, IN22, ALT, own-test
│   └── cards/                  # data card per source
├── tokenizer/
├── src/
│   ├── data/{download,normalize,clean,filter,dedup,decontaminate,synthesize,pivot}.py
│   ├── models/{teacher,student,tokenizer}.py
│   ├── training/{sft,distill,dpo,callbacks}.py
│   ├── translation/{detect,segment,protect,translate,glossary,postprocess,validate}.py
│   └── evaluation/{comet,chrf,human,mqm,doclevel,report}.py
├── scripts/
│   ├── prepare_data.sh
│   ├── train_teacher.sh
│   ├── train_student.sh
│   ├── distill.sh
│   ├── evaluate.sh
│   └── export_ct2.sh
├── service/
│   ├── api.py
│   ├── ui.py
│   └── Dockerfile
├── tests/
│   ├── test_pipeline.py
│   ├── test_entity.py
│   ├── test_glossary.py
│   └── test_quality.py
├── reports/
│   ├── baseline.md
│   ├── round-01.md
│   └── release-v1.0.md
├── docs/
│   ├── architecture.md
│   ├── style_guide.md
│   ├── data_sources.md
│   ├── evaluation.md
│   └── model_card.md
└── checkpoints/                # git-ignored
```

### ৭.২ টুলচেইন

- Python 3.10+, PyTorch 2.3+, CUDA 12.1+।
- `transformers`, `datasets`, `accelerate`, `peft`, `trl`, `sentencepiece`, `bitsandbytes`।
- `sacrebleu`, `unbabel-comet`, `evaluate`।
- `ctranslate2` বা `optimum[onnxruntime]`, `fastapi`, `gradio`।
- `fasttext` (LID), `pysbd`/`IndicNLP` (segmentation), `datasketch` (MinHash)।
- Experiment tracking: W&B বা TensorBoard; versioning: DVC/HF Datasets।
- CI: lint + unit + ১০০-বাক্য smoke eval (COMET নয়, entity/script/latency)।

### ৭.৩ MLOps ন্যূনতম

- প্রতিটি রানে config + git SHA + ডেটা hash + মেট্রিক লগ।
- চেকপয়েন্ট registry: `anukom-base-en-v1`, `anukom-base-4lang-v0.9`, `anukom-base-style`, `anukom-base-int8`।
- Model card: প্রশিক্ষণ ডেটা, সীমাবদ্ধতা, ভাষা, লাইসেন্স, evaluation সারণি।
- Rollback: আগের INT8 চেকপয়েন্ট এক কমান্ডে।
- Privacy: অনুবাদ-লগ ডিফল্টে সংরক্ষণ নয়; ব্যবহারকারীর সম্মতিতে তবেই।

---

## ৮. সময়রেখা (১৬ সপ্তাহ, সপ্তাহে ১৫–২৫ ঘণ্টা)

| সপ্তাহ | ডেটা | মডেল | মূল্যায়ন/প্রোডাক্ট | মাইলফলক |
|---|---|---|---|---|
| ০ | স্পেক, স্টাইল গাইড v1 | baseline স্ক্রিপ্ট | FLORES+/IN22/ALT নামানো | সব মেট্রিক চালু |
| ১ | ৪ বেসলাইন eval | — | baseline রিপোর্ট | **G0** |
| ২–৩ | OPUS/BPCC ডাউনলোড, ক্লিন | — | human audit ২০০ | ডেটা-ভিত |
| ৪ | Gold ৫k শুরু | teacher শূন্য-শট eval | eval harness CI | **G1** |
| ৫ | synth পাইলট ১ লাখ | MADLAD QLoRA শুরু | — | teacher v1 |
| ৬ | synth ১–২M, best-of-N | teacher v1 শেষ | QE threshold calibrate | ডেটা v1 |
| ৭ | final mix, decontaminate | mT5 SFT/distill | EN eval | **G2 প্রাক-গেট** |
| ৮ | — | EN→BN চেকপয়েন্ট | CT2 INT8 + API + Gradio | **EN→BN MVP লাইভ** |
| ৯–১০ | CJK direct+pivot ২–৪ লাখ | ৪-ভাষা balanced retrain | প্রতি ভাষার COMET | **G3** |
| ১১ | gold ২০–৫০k সম্পূর্ণ | ১.৩B তুলনা (ঐচ্ছিক) | doc-level v1 | ৪-ভাষা beta |
| ১২ | preference ৫–১০k | style SFT + DPO | human eval round 2 | **G4** |
| ১৩ | — | ২০০M distill + INT8 | latency/memory bench | `anukom-small` |
| ১৪ | — | final checkpoint | adversarial + doc-level | **G5 প্রাক-গেট** |
| ১৫ | model/data card | — | রিপো পরিষ্কার, README | release candidate |
| ১৬ | — | — | GitHub + HF প্রকাশ, ব্লগ | **v1.0** |

**মাইলস্টোন নিয়ম:** সপ্তাহ ৮-এ যা-ই থাকুক, MVP লাইভ হবে। পরিপূর্ণতার অপেক্ষায় প্রকল্প থামবে না; ব্যবহারকারীর error-stream-ই পরের রাউন্ডের ডেটা।

---

## ৯. বাজেট ও হার্ডওয়্যার

### ৯.১ হার্ডওয়্যার

| কাজ | ন্যূনতম | আরামদায়ক |
|---|---|---|
| Teacher QLoRA (৩B) | ১× RTX 4090 ২৪GB (৪-bit, seq 512) | ১× A100 40/80GB |
| Student SFT (৫৮০M) | ১× RTX 4090 ২৪GB (LoRA) | ১× A100 40GB (full FT) |
| Synthetic inference | ১× A100 80GB (batch) | ২× A100 |
| Deployment | ৪ vCPU / ৮GB VPS (CPU) | ৮ vCPU |

### ৯.২ বাজেট (অনুমান, ডিসেম্বর ২০২৫-এর দর)

| খাত | নিম্ন ($) | উচ্চ ($) |
|---|---:|---:|
| Teacher synthetic ১–২M (self-hosted) | ৩০ | ৮০ |
| Teacher QLoRA (A100/4090) | ১০ | ৩০ |
| Student SFT/distill (৪ রাউন্ড) | ১০ | ৪০ |
| DPO + style | ৩ | ১০ |
| Evaluation (COMET কয়েক রাউন্ড) | ৫ | ১৫ |
| Experiment buffer | ২০ | ৬০ |
| VPS (৪ মাস) | ২০ | ৫০ |
| **মোট** | **~১০০** | **~৩০০** |

- ১.৩B, বড় সিনথেটিক রাউন্ড ও A100-ভিত্তিক full FT যোগ হলে $৪০০ পর্যন্ত।
- Kaggle/Colab ফ্রি টিয়ার দিয়ে trial-রাউন্ড আরও সস্তা।
- **নিয়ম:** বাজেটের সিংহভাগ ডেটা ও মূল্যায়নে, GPU-তে নয়।

---

## ১০. ঝুঁকি ও প্রতিকার

| ঝুঁকি | লক্ষণ | প্রতিকার |
|---|---|---|
| **লাইসেন্স** | NLLB ওজন বাণিজ্যিক রিলিজে ঢুকে গেছে | Track A-তে mT5; NLLB শুধু গবেষণা; প্রতিটি ডেটাসেটের লাইসেন্স-পাতা |
| **Teacher API শর্ত** | আউটপুট দিয়ে প্রতিযোগী মডেল প্রশিক্ষণ নিষিদ্ধ | ওপেন-ওয়েট teacher; API হলে শর্ত লিখিতভাবে যাচাই |
| **CJK ডেটা-শূন্যতা** | ZH/JA/KO গুণমান কম, hallucination বেশি | direct teacher + pivot supplement + ≥৫k human-checked per ভাষা |
| **বাংলা টোকেনাইজেশন** | fertility বেশি, context কম | mT5 ভোকাব রাখা; ভবিষ্যতে ৩২k custom; fertility মাপা |
| **হ্যালুসিনেশন** | উৎসে নেই এমন তথ্য | gold-ভারী SFT; entity/number gate; MQM; low-QE ডেটা বাদ |
| **সংখ্যা/নাম ড্রিফট** | সংখ্যা/নাম বদল | protect/restore + regex validation + glossary |
| **রেজিস্টার-মিশ্রণ** | সাধু ↔ চ্যাট টোন | একরকম রেজিস্টারের ডেটা; style tag; human rubric |
| **দীর্ঘ-টেক্সট অসংগতি** | সর্বনাম/পরিভাষা বদল | doc pipeline + গ্লসারি + context window |
| **ডেটা দূষণ** | টেস্ট স্কোর অস্বাভাবিক HIGH | 13-gram decontamination + held-out test |
| **Overfit** | train loss কম, dev COMET কম | early stop, dropout, ডেটা বাড়াও, ২–৩ এপচ |
| **Scope creep** | চ্যাট/সারাংশ/কোড যোগ হচ্ছে | non-goals মেনে চলো; API schema কঠোর |
| **"আরেকটু ভালো" ফাঁদ** | রিলিজ পিছিয়ে যাচ্ছে | সপ্তাহ ৮-এ MVP বাধ্যতামূলক; গেট নামাও, তারিখ নয় |

---

## ১১. লাইসেন্স ও কমপ্লায়েন্স

| উপাদান | লাইসেন্স | বাণিজ্যিক | সিদ্ধান্ত |
|---|---|---|---|
| MADLAD-400-3B-MT | Apache-2.0 | ✅ | teacher হিসেবে ব্যবহার |
| mT5-base | Apache-2.0 | ✅ | student init ও রিলিজ |
| IndicTrans2 (1B/dist-200M) | MIT | ✅ | EN→BN booster/fallback |
| NLLB-200 | CC-BY-NC-4.0 | ❌ | শুধু baseline/গবেষণা |
| BPCC | CC0/CC-BY-4.0 (packaging) | ✅ শর্তসহ | মূল লেখার স্বত্ব যাচাই |
| Samanantar | CC-BY-NC-4.0 | ❌ | শুধু গবেষণা-মিক্স |
| OPUS কর্পাস | সোর্সভেদে | সোর্সভেদে | প্রতিটি আলাদা রেকর্ড |
| FLORES+ | CC BY-SA 4.0 | ✅ | শুধু evaluation |
| CPython/লাইব্রেরি | Apache/MIT/BSD | ✅ | সব ক্ষেত্রে |
| নিজের কোড/ওজন | **Apache-2.0** | ✅ | v1.0 রিলিজ |

**নীতি:**
1. NC ওজন বা NC-শর্তযুক্ত ডেটা কখনো নিজের রিলিজ-ওজনে মেশানো হবে না।
2. প্রতিটি ডেটাসেটের উৎস, তারিখ, লাইসেন্স, ফিল্টার-ভার্সন `data/cards/`-এ।
3. সিনথেটিক আউটপুটের লাইসেন্স teacher-এর শর্তের অধীন; ওপেন-ওয়েট teacher-এ ঝুঁকি কম।
4. মডেল কার্ডে স্পষ্ট: "গবেষণা/সাধারণ ব্যবহার; আইনি/চিকিৎসা/নিরাপত্তা-সংক্রান্ত লেখায় মানব-পর্যালোচনা আবশ্যক।"

---

## ১২. প্রথম ১৪ দিনের কংক্রিট চেকলিস্ট

- [ ] দিন ১: Python venv, `transformers peft datasets evaluate sacrebleu torch fastapi ctranslate2`; HF অ্যাকাউন্ট।
- [ ] দিন ১: `master-plan.md` + `docs/style_guide.md` v1 (২০টি literal↔simple উদাহরণ)।
- [ ] দিন ২: ৪ ভাষার ১,০০০ বাক্যের গোপন টেস্ট-সেট v0 (প্রতি ভাষায় ২৫০)।
- [ ] দিন ২: MADLAD/NLLB/IndicTrans2/Google Translate বেসলাইন চালাও; COMET+chrF++ রেকর্ড।
- [ ] দিন ৩: FLORES+ dev/devtest, IN22, ALT আলাদা ফোল্ডারে; decontamination fingerprint।
- [ ] দিন ৪: ২০০ বাক্যের human audit; COMET-QE threshold calibrate।
- [ ] দিন ৫: OPUS/BPCC ডাউনলোড স্ক্রিপ্ট; `normalize → LID → ratio → script → dedup` চালু।
- [ ] দিন ৬: Gold-4B annotation spec (৪ ভাষা × ৮ ডোমেইন × ১০০ dev)।
- [ ] দিন ৬: গোল্ড সেটের প্রথম ২০০ জোড়া হাতে বানানো শুরু।
- [ ] দিন ৭: ৫০k বিশুদ্ধ জোড়ায় mT5 LoRA smoke-test (১ এপচ, ০.৫ ঘণ্টা)।
- [ ] দিন ৮: Teacher শূন্য-শট বনাম QLoRA-র সম্ভাব্য লাভ মাপা।
- [ ] দিন ৯: সিনথেটিক পাইলট ১০k; best-of-N rerank pipeline।
- [ ] দিন ১০: entity/number/script/length validator; API skeleton।
- [ ] দিন ১১: প্রথম eval রিপোর্ট `reports/round-01.md`।
- [ ] দিন ১২: ডেটা-শ্রেণিবিন্যাস খাতা (শব্দানুবাদ/হ্যালুসিনেশন/সংখ্যা/নাম/রেজিস্টার)।
- [ ] দিন ১৩: ৫k synthetic + gold mix-এ SFT round 2।
- [ ] দিন ১৪: **Go/No-Go:** baseline-এর সাপেক্ষে উন্নতি છે? কোনো ভাষায় collapse নেই? — তারপর সপ্তাহ ৩-এর পরিকল্পনা।

---

## ১৩. সিদ্ধান্ত-গেট (এক নজরে)

```text
সপ্তাহ ১   G0: চার বেসলাইনের সংখ্যা আছে?
সপ্তাহ ৪   G1: ২০০-বাক্য human audit ≥90%? decontamination pass?
সপ্তাহ ৮   G2: EN→BN COMET ≥ baseline+1, chrF++ ≥55, entity ≥99%?
           ├─ হ্যাঁ → MVP লাইভ; CJK শুরু
           └─ না  → ডেটা/এপচ বাড়াও; তারিখ পিছাও, গেট নয়
সপ্তাহ ১২  G3: প্রতিটি CJK ≥0.80 COMET, collapse নেই?
           ├─ হ্যাঁ → style/DPO
           └─ না  → সেই ভাষার human/synthetic ডেটা বাড়াও
সপ্তাহ ১৪  G4: human ≥4.0, literal <5%?
সপ্তাহ ১৬  G5: সব release gate pass?
           ├─ হ্যাঁ → v1.0
           └─ না  → v0.9 beta, ত্রুটি তালিকা সহ প্রকাশ
```

**গেট নামানো যাবে, কিন্তু মাপা বন্ধ করা যাবে না।**

---

## ১৪. কোন দ্বন্দ্ব কীভাবে মিটেছে

| পূর্ববর্তী পরিকল্পনায় দ্বন্দ্ব | এখানে সিদ্ধান্ত | কারণ |
|---|---|---|
| Base: MADLAD+mT5 vs NLLB-600M vs Qwen3 vs mT5-small | **mT5-580M প্রধান; NLLB গবেষণা; Qwen3 পরীক্ষামূলক** | লাইসেন্স-নিরাপদ, ৪ ভাষা, CPU-বান্ধব, এক রিলিজ |
| আকার: ৩০০–৬০০M vs ১৫০–২৫০M vs ১.৩B | **৫৮০M base; ২০০M distilled; ১.৩B ঐচ্ছিক** | গুণমান-আকার ভারসাম্য; ৪ ভাষায় ২০০M ঝুঁকিপূর্ণ |
| সময়: ৬ vs ৮ vs ১২ vs ১৬ সপ্তাহ | **৮ সপ্তাহ MVP, ১২ beta, ১৬ v1.0** | বাস্তবসম্মত; আগেভাগে রিলিজ |
| ডেটা: ৫ লাখ vs ১ কোটি | **EN ১০–১৫ লাখ, CJK ২–৩ লাখ each** | মান > পরিমাণ; staged |
| Teacher: MADLAD vs Qwen2.5-72B vs API | **MADLAD-3B self-hosted; IndicTrans2 booster** | খরচ, শর্ত, লাইসেন্স |
| Eval: COMET 0.82 vs 85–90 | **0–1 স্কেলে ≥0.86 EN, ≥0.80 CJK; baseline-relative gate** | স্কেল পরিষ্কার; relative gate ন্যায্য |
| Training: LLaMA-Factory vs HF Trainer | **HF Seq2SeqTrainer + PEFT/TRL প্রধান** | seq2seq-এ সরাসরি নিয়ন্ত্রণ; LLaMA-Factory শুধু LLM ট্র্যাকে |
| Deployment: ONNX vs CT2 vs TensorRT | **CTranslate2 INT8 ডিফল্ট; ONNX বিকল্প** | CPU-তে দ্রুত, NLLB/mT5 সমর্থন |
| রিলিজ: Apache vs NC | **Apache-2.0 কোড/ওজন; NC বাদ** | ভবিষ্যৎ বাণিজ্যিক পথ খোলা |
| স্টাইল: SFT vs DPO alone | **Style SFT প্রথমে, DPO শেষ চাপ** | SFT ভিত না হলে DPO অস্থির |

---

## ১৫. সংজ্ঞা (সংক্ষিপ্ত)

| শব্দ | অর্থ |
|---|---|
| **seq2seq** | ইনপুট-ক্রম → আউটপুট-ক্রম স্থাপত্য; NMT-এর স্বাভাবিক রূপ |
| **LoRA / QLoRA** | মূল ওজন freeze রেখে ছোট adapter শেখা; QLoRA = 4-bit base |
| **Distillation** | বড় teacher-এর আউটপুট ছোট student-কে শেখানো |
| **Pivot** | সরাসরি জোড়া না থাকলে মধ্যবর্তী ভাষা (EN) দিয়ে সেতু |
| **DPO / CPO** | chosen/rejected জোড়া থেকে পছন্দ-শিক্ষা |
| **COMET / chrF++ / BLEU** | নিউরাল / অক্ষর-স্তর / শব্দ-স্তর অনুবাদ-মেট্রিক |
| **COMET-QE / CometKiwi** | রেফারেন্স ছাড়া গুণমান-অনুমান; ডেটা-ফিল্টারে |
| **MQM** | Multidimensional Quality Metrics — ত্রুটি-শ্রেণিভিত্তিক মানব-মূল্যায়ন |
| **CT2** | CTranslate2 — দ্রুত, কম-মেমোরির ইনফারেন্স ইঞ্জিন |
| **NFC** | Unicode normalization; বাংলা যুক্তাক্ষর-অসঙ্গতি এড়াতে |
| **Fertility** | প্রতি শব্দে টোকেন-সংখ্যা; বাংলা টোকেনাইজেশনের ব্যয়-সূচক |
| **Hallucination** | উৎসে নেই এমন তথ্য যোগ করা — সবচেয়ে বড় অপরাধ |

---

## ১৬. তথ্যসূত্র

1. NLLB Team — *Scaling Neural Machine Translation to 200 Languages*, Nature 2024; `facebook/nllb-200-distilled-600M` model card (CC-BY-NC-4.0)।
2. AI4Bharat — **IndicTrans2**: GitHub, TMLR paper, distilled checkpoints (MIT)।
3. Google — **MADLAD-400**: `google/madlad400-3b-mt` (Apache-2.0), arXiv:2309.04662।
4. Google — **mT5**: `google/mt5-base` (Apache-2.0)।
5. **BPCC / IN22** dataset card, AI4Bharat।
6. **Samanantar**, TACL 2022।
7. **ALT / Asian Language Treebank**, NICT (CC BY 4.0)।
8. **FLORES+**, `openlanguagedata/flores_plus` (evaluation only)।
9. **OPUS** collection, `opus.nlpl.eu`।
10. **COMET / CometKiwi**, Unbabel; WMT24 Metrics Shared Task।
11. Kim & Rush — *Sequence-Level Knowledge Distillation*, 2016।
12. Sennrich et al. — *Back-translation*, 2016।
13. **M2M100-418M / SMaLL-100** model cards (MIT) — বিকল্প student।
14. Hugging Face — PEFT, TRL, Transformers seq2seq guides; CTranslate2 NLLB conversion guide।
15. OpenAI Terms of Use — API output দিয়ে প্রতিযোগী মডেল প্রশিক্ষণ-সংক্রান্ত শর্ত (ব্যবহারের আগে যাচাই)।

---

## ১৭. শেষ কথা

এই প্রকল্পের সাফল্য **ডেটার গুণে ৮০%**, বাকি ২০% আর্কিটেকচার ও রেসিপি। একটি ৫৮০M মডেলও বাংলায় বড় সাধারণ মডেলের কাছাকাছি বা তার চেয়ে ভালো হতে পারে — যদি তার পাঠ্যপুস্তক (ডেটা) সোনার মানের হয়, মাপকাঠি সৎ হয়, আর প্রতি রাউন্ডে এক ধাপ করে ওঠা যায়।

**তিনটি অলঙ্ঘনীয় নিয়ম:**

1. **মাপো, তারপর ট্রেন করো।** baseline ছাড়া কোনো রাউন্ড নয়।
2. **মান আগে, আকার পরে।** ছোট মডেলের জন্য গুণমান বিসর্জন নয়।
3. **সপ্তাহ ৮-এ রিলিজ।** ব্যবহারকারীর কণ্ঠই পরের ডেটা-রাউন্ডের সত্যিকারের স্পেসিফিকেশন।

> এক কাজ, নিখুঁত করা। বড় মডেলের সমুদ্রে ছোট ডুবন্ত নৌকা নয় — এক পথের নিখুঁত নাবিক।
