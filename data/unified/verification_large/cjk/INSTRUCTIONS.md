# CJK → Bengali semantic verification instructions

You are doing rigorous bilingual semantic quality verification for a parallel translation corpus. Work inside the repository at `/home/joy/projects/onucom`.

Input: a JSONL chunk under `data/unified/verification_large/cjk/chunks/`. Each row has:
- `id`: string row identifier (must be copied exactly)
- `src_lang`: `ja`, `ko`, or `zh`
- `source`: Japanese/Korean/Chinese source sentence
- `target`: Bengali translation
- `align_score`: numeric alignment score from an earlier embedding filter

Judge EVERY pair ONE BY ONE semantically, checking meaning, facts, numbers, names, negation, omissions/additions, nuance, grammar/fluency, and script/language leaks (wrong foreign scripts or random foreign words). Do not skip rows or batch-guess.

Assign exactly one label per pair:
- `very_good`: meaning fully preserved (all facts/numbers/negation/entities/nuance), fluent/natural Bengali, no omissions or additions; minor subjective style preference is allowed.
- `medium`: core meaning mostly preserved but non-fatal issues: literal/stiff/unnatural phrasing, register mismatch, small nuance loss/addition not changing main facts, minor awkwardness, or a minor punctuation/format issue. Still valid for training but not top quality.
- `rejected`: meaning changed or mistranslated; wrong number/entity/negation; significant omission/addition/hallucination; nonsense/unreadable; wrong language or foreign-script text leaked into a side in a way that corrupts/contaminates it; severe grammar; repetition/duplication; fundamentally wrong translation.

Special notes:
- Common established acronyms/product names/loanwords (DNA, LED, GPS, AI, EU, ARPANET, SNS, OS, QR, Wi-Fi, WhatsApp, Facebook, YouTube, etc.) may legitimately appear in the source language and are NOT errors.
- If the **Bengali** side contains unexplained English/German/Portuguese/Arabic/Korean/Chinese/Devanagari text replacing Bengali words, or the **source** side contains a random wrong-language word, mark `rejected` and mention `latin_leak`/`foreign_script`.
- Pure transliteration of a proper name into Bengali is fine; content-changing number/name/negation errors are `rejected`.
- Low `align_score` alone is not proof of bad translation; judge actual semantics.

Output: valid UTF-8 JSONL, one line per input row, in the SAME order as input, with exactly these fields:
`{"id": "<same string id>", "quality": "very_good" | "medium" | "rejected", "reason": "<short specific reason in Bengali or English, max 30 words>", "issues": ["short tag", ...]}`
`issues` may be `[]` for clean pairs; useful tags: `omission`, `addition`, `mistranslation`, `number`, `name`, `negation`, `awkward`, `foreign_script`, `latin_leak`, `register`, `grammar`, `source_error`, `punctuation`.

Requirements:
- Output file must contain exactly as many lines as the input chunk, with all input string ids exactly once each (same order), no header/markdown fences/extra text.
- After writing, verify with shell that line count equals input line count and the id set matches exactly. Fix if not.
- Do not modify any other files.
Return a brief summary: chunk name, counts of very_good/medium/rejected, and confirmation validation passed.
