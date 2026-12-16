# MADLAD-3B সিনথেটিক ডেটা (প্রথম রান)

**তারিখ:** ১৫ ডিসেম্বর ২০২৬ · **অবস্থা:** COMPLETE · **Kernel:** `joysriramsarkar/anukom-madlad-synth`

## রান

- Teacher: `google/madlad400-3b-mt` (Apache-2.0), T4-এ 4-bit NF4।
- সোর্স: `anukom-data-balanced`-এর ja → ko → zh (মোট ২,৯১,৮৯৩ প্রার্থী), greedy decoding, `max_new_tokens=160`।
- ৮ ঘণ্টার টাইম-বাজেট, প্রতি ব্যাচে ফাইল append (ইনক্রিমেন্টাল সেভ)।

## ফল

| | |
|---|---:|
| মোট লাইন | **৪৫,০২৪** |
| ja | ৪৫,০২৪ (ko/zh এখনো শুরু হয়নি) |
| ফাঁকা target | ৫ |

গড় গতি ~১.৫ লাইন/সেকেন্ড। নমুনা:

```
JA: フランスのパリ、パルク・デ・プランスで行われた2007年ラグビーワールドカップのプールCで、イタリアは31対5でポルトガルを下した。
BN: ২০০৭ সালের রাগবি বিশ্বকাপের গ্রুপ সি ম্যাচে ফ্রান্সের প্যারিসের পার্ক দে প্রিন্সে অনুষ্ঠিত খেলায় ইতালি পর্তুগালকে ৩১-৫ গোলে পরাজিত করে।
```

## গুণমান-অডিট ও ফিল্টার

৪৫,০২৪ লাইনে:

| চেক | ফল |
|---|---|
| ফাঁকা target | ৫ |
| কম বাংলা-স্ক্রিপ্ট (<0.6) | ৬২ |
| সংখ্যা/শতাংশ অমিল | ৫৫৮ (১.২%) |
| দৈর্ঘ্য-অনুপাত (bn/ja) | মিন ০.১৯ · মেড ২.১১ · ম্যাক্স ৬৪ |
| ডুপ্লিকেট target | ৩৬৩ |
| `&quot;`/`apos` আর্টিফ্যাক্ট | ১৩১ |
| repetition loop (ratio > 8) | ১২৮ |

ফিল্টার নিয়ম: ফাঁকা / বাংলা <0.6 / ratio ০.৫–৮-এর বাইরে / `quot`·`apos` আর্টিফ্যাক্ট / ডুপ্লিকেট বাদ → **৪৪,৩১৭ লাইন** (`madlad_synth_bn_clean.jsonl`, ১.৬% বাদ)।

## সীমা ও পরের ধাপ

- ja-এর মোট ১,৩৩,৮৪৮-এর মধ্যে মাত্র ৪৫ হাজার (~৩৪%) হয়েছে; ko (৮০.৮k) ও zh (৭৭.২k) বাকি — পরের কোটা-সেশনে চালাতে হবে।
- আউটপুট `kaggle/output-madlad-synth/madlad_synth_bn.jsonl` (২৬ MB) ও পরিষ্কার সংস্করণ `madlad_synth_bn_clean.jsonl` (gitignored)।
- পরের ধাপ: এই সিনথেটিক (teacher) টার্গেট দিয়ে mT5-এ distillation/SFT — মাস্টারপ্ল্যানের Track A P3।

## সেমান্টিক যাচাই ও ইউনিফায়েড কর্পাসে স্থান

৪৪,৩১৭টি পরিষ্কার সিনথেটিক ja→bn জোড়া pair-by-pair decision-model যাচাই শেষ (Calibrated ensemble):

| ক্যাটাগরি | জোড়া | শতাংশ |
|---|---:|---:|
| `very_good` | ১৮,২৮৩ | ৪১.২৬% |
| `medium` | ১৯,৭০৬ | ৪৪.৪৭% |
| `rejected` | ৬,৩২৮ | ১৪.২৮% |

- Canonical অবস্থান: `data/unified/synthetic/ja-bn/synthetic_ja_bn_verified.jsonl` ও `by_quality/{very_good,medium,rejected}/synthetic_ja_bn.jsonl` (আলাদা synthetic tree; `by_language/ja-bn` পাবলিক পুলে মেশানো হয়নি—license tier `open` ও provenance আলাদা রাখতে)।
- যাচাই ورکস্পেস: `data/unified/verification_large/synthetic/ja-bn/`; রিপোর্ট: `data/unified/reports/synthetic_verification_report.md`; manifest/README-তে রেজিস্টার্ড।
- সব ৪৪,৩১৭ আইডি exactly once যাচাইকৃত, ০ error; target-এর leading-space artifact strip করা হয়েছে।
