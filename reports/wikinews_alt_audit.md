# Wikinews (ALT bn–ja) Review List — Verification & Fixes (১৪ ডিসেম্বর ২০২৬)

**Target files (working copies):** `data/interim/opus_cjk/ja_ALT.jsonl`
(12,788) ও `data/interim/opus_cjk_clean/ja_ALT.jsonl` (12,726)।
**Raw OPUS downloads (`data/raw/opus_cjk/ja-bn/ALT/`) অপরিবর্তিত** —
প্রমাণসহ pristine (zip-vs-extracted hash একই, দেখুন আগের যাচাই)।

তালিকার দাবিগুলো আগে raw (18,083 লাইন bn/ja) ও interim দুই জায়গায়
খুঁজে যাচাই করা হয়েছে (`scripts/_verify_wikinews_list.py`,
`scripts/_verify_wikinews2.py`)। EN মূল বাক্য (ALT en–bn ফাইলের একই
লাইন) দিয়ে তথ্যগত দাবি মেলানো হয়েছে।

## প্রয়োগ করা হয়েছে (interim + clean দুটোতেই)

- **Semantic:** rugby ৩১-৫ গোলে→পয়েন্টে; vitamin D bn ৯২% শতাংশের→৯২ শতাংশের,
  ja 温暖な地域→温帯地域; PG&E bn বাক্য পুনর্গঠন (EN: "originally thought to
  have been a downed commercial aircraft"); Mitch Ben bn+ja; Falkirk bn
  প্রতিপক্ষের মাঠে→ঘরের মাঠে (ja ホーム অনুসরণ করে); সরবরাহ-সংক্রান্ত
  সীমাবদ্ধতা; Paradise গানের শিরোনাম; Newcastle upon Tyne নাম;
  প্রদাহজনিত পেটের রোগ।
- **BN বানান (global):** ~৪৫টি typo-replacement (ব্যাবধানে→ব্যবধানে,
  ফলস্বরুপ→ফলস্বরূপ, সমালচনা→সমালোচনা, ঘটনাস্থlলে→ঘটনাস্থলে ইত্যাদি) +
  প্রমিত-বানান একীকরণ (সরকারী→সরকারি, হিশেব→হিসাব, জিনিশ→জিনিস,
  ইংরাজি→ইংরেজি, প্রধান মন্ত্রী→প্রধানমন্ত্রী, তৈরী→তৈরি, কারনে→কারণে,
  গ্রহন→গ্রহণ, ধারনা→ধারণা, জনগন→জনগণ, মি:/রেপ:/ডা:→বিন্দু ইত্যাদি) —
  মোট ~১,১১২ রেকর্ডে পরিবর্তন।
- **JA:** ?龍斌→郝龍斌, Timi?郡→ティミシュ郡（Timiș郡）,
  যুক্ত-ইংরেজি নামে স্পেস (Pearson Driving Assessments, Voice of America,
  Mac OS X ইত্যাদি), 台湾クオリファイヤ−→ー, I'm Proud of the BBC স্পেস।
- **Formatting (bn):** কমার পর স্পেস সরানো (অবশিষ্ট ৯ রেকর্ড), ল্যাটিন
  অঙ্ক→বাংলা অঙ্ক (136 রেকর্ড), দাড়ির পর স্পেস (318 রেকর্ড),
  `(`-এর আগে স্পেস (25 রেকর্ড) — সব interim-এ এখন ০।

## তালিকায় ছিল, কিন্তু working file-এ নেই (আগেই ফিল্টার হয়ে গেছে)

Raw-এ আছে, interim-এ অনুপস্থিত (cleaning-এ বাদ পড়েছে): Masi ট্রাইব্রেকার,
Bortolussi ja 3点, Hamlin ja misspelling, কেলি বুশ, Ron Paul ১৯৯৮,
Graff ৬৯ অগাস্ট, MedGames ৫৩ সোনা (EN মূল: 57 — ja ঠিক, bn ভুল ছিল),
Qantas সাইরাই, Dell joined sentence, Popov সাল-অমিল, TrES-4 (bn/ja দুটোই)।
এগুলো ট্রেনিং ডেটায় নেই — raw pristine হিসেবেই থাকল।

## ডুপ্লিকেট ও কাটা অংশ

- Kingsway (bn), Falkirk (bn+ja), Jurong (ja) ডুপ্লিকেট raw-এ আছে;
  interim-এ cleaning dedup-এর পর প্রতিটির **একটিমাত্র কপি** আছে (Falkirk দুটোই বাদ) —
  অতিরিক্ত পদক্ষেপের প্রয়োজন নেই।
- Britney Spears নিবন্ধের মাঝখানে কাটা পড়া ও `object:{}` আবর্জনা
  **তালিকা-ইনপুটের** ত্রুটি (reviewer-কে দেওয়া টেক্সট অসম্পূর্ণ ছিল);
  আসল raw bn/ja দুটোই 18,083 লাইনে aligned — alignment ভাঙেনি।

## যাচাইয়ে টিকল না / খোলা রইল

- **Dell দ্বিতীয় বাক্য JA-তে অনুপস্থিত** (raw ALT-তেই): অনুবাদ উদ্ভাবন না করে
  খোলা রাখা হয়েছে; bn-এর জোড়া-লাগা বাক্য দাড়ি-স্পেস সংশোধনে ঠিক হবে
  (রেকর্ড interim-এ থাকলে)।
- **Popov সাল (2015 বনাম 2012):** interim-এ রেকর্ডই নেই — raw-এ অমিল রয়ে গেছে, EN মূল দিয়ে মেলানো বাকি (আগ্রহী হলে পরের ধাপ)।
- **আন্তরীক্ষ** শব্দটি বৈধ বাংলা (আকাশ/বায়ুমণ্ডল অর্থে) — বদলানো হয়নি।
- **হিংসার মুখোমুখি হওয়া** — তালিকার পুরনো/নতুন রূপ দেখতে একই; পরিবর্তন হয়নি।

## যাচাই

পুনঃস্ক্যান: পরিচিত খারাপ স্ট্রিং interim+clean দুটোতেই ০; ল্যাটিন অঙ্ক ০;
সারি সংখ্যা অপরিবর্তিত (12,788 / 12,726); raw ফাইলসমূহ অপরিবর্তিত।

স্ক্রিপ্ট: `scripts/fix_wikinews_alt.py` (+ দুটো verify স্ক্রিপ্ট)।
