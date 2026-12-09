# অনুকম — Gold-4B অ্যানোটেশন স্পেসিফিকেশন

**সংস্করণ:** ১.০ · ৯ ডিসেম্বর ২০২৬  
**লক্ষ্য:** ৪ ভাষা × ৮ ডোমেইন × ৫০–১০০ বাক্য = ২০,০০০–৫০,০০০ মানব-যাচাইকৃত "সরল প্রাঞ্জল বাংলা" জোড়া।

---

## ১. গঠন

| ভাষা | ডোমেইন | বাক্য/ডোমেইন | মোট (লক্ষ্য) |
|---|---|---:|---:|
| en | ৮ | ১০০ | ৮০০ |
| zh | ৮ | ৭৫ | ৬০০ |
| ja | ৮ | ৭৫ | ৬০০ |
| ko | ৮ | ৭৫ | ৬০০ |
| **প্রতি রাউন্ড** | | | **২,৬০০** |
| **৮–২০ রাউন্ড** | | | **২০,৮০০–৫২,০০০** |

**ডোমেইন:** সংবাদ, কথোপকথন, প্রযুক্তি, সাহিত্য, সরকারি/আইনি, বিজ্ঞান/স্বাস্থ্য, ব্যবসা/অর্থ, দৈনন্দিন/সেবা।

---

## ২. উৎস-নির্বাচন

- মূল বাক্য **মানব-লেখা**, মেশিন-অনুবাদ নয়।
- লাইসেন্স-স্পষ্ট; উৎস URL/ID সংরক্ষণ।
- FLORES+/IN22/ALT-এর বাক্য **নয়** (দূষণ এড়াতে)।
- প্রতি ডোমেইনে বৈচিত্র্য: দৈর্ঘ্য ৫–৬০ শব্দ, কিছু কঠিন বাক্য (negation, সংখ্যা, নাম, একক)।
- PII সরানো বা pseudonymize।

---

## ৩. স্কিমা

```json
{
  "id": "gold4b-en-news-0001",
  "src_lang": "en",
  "tgt_lang": "bn",
  "source": "…",
  "target": "…",
  "literal_baseline": "…",
  "domain": "news",
  "style": "simple",
  "style_version": "1.0",
  "difficulty": "easy|medium|hard",
  "tags": ["numbers", "negation", "proper_noun"],
  "annotator": "A1",
  "reviewer": "R2",
  "status": "draft|reviewed|adjudicated|gold",
  "provenance": "human_gold",
  "license": "CC-BY-4.0",
  "license_tier": "open",
  "split": "train|dev|test",
  "created_at": "2026-12-09"
}
```

- `split`: ৮০% train, ১০% dev, ১০% test; **test কখনো train/dev-এ নয়**।
- `literal_baseline`: ঐচ্ছিক — একটি আক্ষরিক/দুর্বল সংস্করণ, preference pair-এর rejected হিসেবে ব্যবহারযোগ্য।

---

## ৪. ওয়ার্কফ্লো

```text
1. Source selection + license check
2. Machine draft (optional; teacher/NLLB)
3. Annotator: simple-Bangla translation + self-check
4. Reviewer: blind review against source + style guide
5. Adjudication: disagreements resolved by third reviewer
6. Automated checks: numbers/names/script/length/duplication
7. Freeze + hash + split assignment
```

**নিয়ম:** একই বাক্যের annotator ও reviewer একই ব্যক্তি নয়। Adjudication ছাড়া `gold` статус নয়।

---

## ৫. গুণমান-যাচাই

### স্বয়ংক্রিয়
- সংখ্যা/URL/ইমেল/শতাংশ অটুট (`entity_ok`)
- বাংলা script ratio ≥ ০.৯
- length ratio ০.৭–১.৪ (gold-এ কঠোর)
- duplicate hash
- FLORES+/IN22/ALT 13-gram decontamination

### মানব
- ৫-পয়েন্ট: অর্থ, প্রবহমানতা, সরলতা, পরিভাষা, তথ্য-অখণ্ডতা।
- গড় ≥ ৪.০; কোনো মানদণ্ডে ≤ ২ নয়।
- দুই reviewer-এর মধ্যে Krippendorff's α ≥ ০.৬৭; না হলে rubric পুনঃ-calibrate।

---

## ৬. থ্রুপুট ও সময়

| কাজ | গতি | ২,৬০০ জোড়ায় |
|---|---|---|
| Draft + self-check | ২৫–৪০/দিন | ~৬৫–১০০ দিন-ব্যক্তি |
| Blind review | ৮০–১২০/দিন | ~২২–৩৩ দিন-ব্যক্তি |
| Adjudication | ১৫০–২০০/দিন | ~১৩–১৭ দিন-ব্যক্তি |

**দ্রুত পথ:** প্রথম রাউন্ডে ২,৬০০ জোড়া (প্রতি ভাষায় ৬৫০), তারপর সপ্তাহে ৫০০–১,০০০ যোগ। ২০,০০০-এ পৌঁছাতে ৪–৬ মাস (পার্ট-টাইম)।

---

## ৭. Preference pair (DPO)

প্রতি ১০টি gold জোড়ার মধ্যে ২–৩টিতে:

```json
{
  "prompt": "Translate to simple Bengali: …",
  "chosen": "…প্রাঞ্জল…",
  "rejected": "…আক্ষরিক/শুষ্ক…",
  "source": "…",
  "src_lang": "en",
  "domain": "news"
}
```

- `rejected` হতে পারে মডেলের আসল আউটপুট, অথবা human-written literal baseline।
- `chosen` অবশ্যই gold-মানের; ভুল/অসম্পূর্ণ নয়।
- ৫,০০০–১০,০০০ জোড়া DPO-র জন্য যথেষ্ট।

---

## ৮. ফাইল ও সংরক্ষণ

```text
data/gold/
├── en/news.jsonl
├── en/tech.jsonl
├── zh/news.jsonl
├── …
├── preference_pairs.jsonl
├── adjudication_log.jsonl
└── MANIFEST.json
```

- প্রতি ফাইলে `split`, `license`, `style_version`, hash।
- `MANIFEST.json`: মোট সংখ্যা, ভাষা/ডোমেইন বিভাজন, annotator/reviewer, তারিখ।
- Git-এ শুধু ছোট sample; পুরো gold DVC/HF Datasets-এ।

---

## ৯. গোপন টেস্ট সেট

- ৪ ভাষা × ৫০০–১,০০০ বাক্য, double-annotated + adjudicated।
- কখনো train/dev-এ নয়; এমনকি few-shot prompt-এও নয়।
- আলাদা ফোল্ডার `data/gold/test/`, আলাদা hash, আলাদা অ্যাক্সেস।
- প্রকাশের আগে শুধু aggregate score; raw test নয়।

---

*Gold-4B প্রকল্পের সবচেয়ে দামি সম্পদ। ১০,০০০ নিখুঁত জোড়া ১০ লাখ সন্দেহভাজন জোড়ার চেয়ে বেশি দামি।*
