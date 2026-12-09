# অনুকম — বড় ডেটার তালিকা

_হালনাগাদ: ৯ ডিসেম্বর ২০২৬_

## স্টোরেজ পরিকল্পনা

| জায়গা | অবস্থা | ব্যবহার |
|---|---|---|
| WSL ext4 (`/home/joy/projects/onucom`) | ১ TB, ~৮৩৯ GB ফ্রি | **প্রাথমিক** — raw + interim + processed |
| External SSD ৫০০ GB | এখন কানেক্টেড নয় | ব্যাকআপ / আর্কাইভ (পরে) |
| Google Drive (৪–৫ অ্যাকাউন্ট) | rclone সেটআপ হয়নি | ম্যানিফেস্ট, মডেল কার্ড, ছোট আর্টিফ্যাক্ট, চেকপয়েন্ট ব্যাকআপ |

## ডাউনলোড সম্পন্ন (পাবলিক)

| ডেটাসেট | ধরন | আকার (আর্কাইভ) | লোকাল | স্ট্যাটাস |
|---|---|---:|---:|---|
| OPUS en–bn (১২ কর্পাস) | parallel | ~০.৬৩ GB | ~২.৮ GB extracted | ✅ |
| OPUS zh/ja/ko–bn (২০ কর্পাস) | parallel | ~০.৫২ GB | ~২.৭ GB extracted | ✅ (৬.৪M cleaned) |
| Samanantar bn | parallel | ১.২ GB | ১.২ GB | ✅ |
| বাংলা Wikipedia dump | monolingual | ৫২৯ MB | ৫২৯ MB | ✅ |
| ALT | parallel/eval | ২.৪ MB | ১১ MB | ✅ |
| OpenSubtitles en–bn | parallel | ২১৯ MB | ৯৫৭ MB | ✅ |
| WikiMatrix en–bn | parallel | ৩১ MB | ১৩৭ MB | ✅ |
| CCAligned en–bn | parallel | ৩০০ MB | ১.৩ GB | ✅ |
| Anuvaad en–bn | parallel | ৭৪ MB | ৪২৪ MB | ✅ |
| GlobalVoices, GNOME, KDE4, Ubuntu, QED, TED2020, Tatoeba | parallel | ~৪৩ MB | ~১২৬ MB | ✅ |

**পরিষ্কার interim:** OPUS en–bn ৬৪.০ লাখ, OPUS CJK ৬৪.০৭ লাখ, Samanantar ১৫ লাখ, BPCC ১,১৫,১৯৫, বাংলা Wikipedia ৩০ লাখ বাক্য।

## ডাউনলোড বাকি (টোকেন/শর্ত দরকার)

| ডেটাসেট | ধরন | আকার | কেন দরকার |
|---|---|---:|---|
| **BPCC en–bn** | parallel | ১৩০ GB (পুরো) | ✅ ১,১৫,১৯৫ জোড়া স্যাম্পল |
| **FLORES+** | eval | ৩৬৫ MB | ✅ নির্বাচিত ১০ ফাইল |
| **IN22-Gen/Conv** | eval | ~১৩ MB | ✅ ১,০২৪ + ১,৫০৩ |

## ঐচ্ছিক / বড় (পরে)

| ডেটাসেট | ধরন | আকার | নোট |
|---|---|---:|---|
| CulturaX bn | monolingual | ~৫ GB (bn shard) | ২০ TB total; gated |
| NLLB mined en–bn | parallel | ৩.২ GB | ৬.২ কোটি জোড়া; NC — গবেষণা |
| CCMatrix en–bn | parallel | ৫৯২ MB | ১ কোটি জোড়া; noisy |
| OSCAR 23.01 bn | monolingual | ~৩ GB | gated manual |
| নিজের Gold-4B | gold | ~৫০ MB | ২০–৫০k মানব-যাচাই |

## লাইসেন্স-টিয়ার

- `open` / `attribution` → Apache রিলিজে ব্যবহারযোগ্য।
- `sharealike` → মডেল-ওজনে ব্যবহার; ডেটা পুনঃবিতরণে শর্ত।
- `nc` (Samanantar, TED2020, GlobalVoices, NLLB) → শুধু গবেষণা-মিক্স।
- `unknown` (BPCC, OpenSubtitles, CCMatrix, CCAligned) → legal review ছাড়া রিলিজে নয়।

পূর্ণ মেশিন-রিডেবল তালিকা: [`sources.yaml`](sources.yaml)।  
মানব-পাঠযোগ্য অটো-টেবিল: [`DOWNLOADS.md`](DOWNLOADS.md)।
