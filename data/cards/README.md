# Data cards

প্রতিটি ডেটাসেটের জন্য একটি কার্ড থাকবে। কার্ডে অন্তত:

- নাম, উৎস URL/HF ID, ডাউনলোড তারিখ
- ভাষা ও দিক (en→bn, zh→bn, …)
- লাইসেন্স ও `license_tier`
- পরিমাণ (raw pairs, cleaned pairs, rejected)
- ফিল্টার/নরমালাইজেশন ভার্সন
- সীমাবদ্ধতা ও জানা সমস্যা
- ব্যবহারের অনুমতি (research / release / both)

কার্ড তৈরি হবে `scripts/catalog.py --json` ও কর্পাস-স্পেসিফিক summary থেকে।  
মেশিন-রিডেবল মূল তালিকা: [`../manifests/sources.yaml`](../manifests/sources.yaml)।
