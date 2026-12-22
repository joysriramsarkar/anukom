# English → Bengali semantic verification instructions

Input: JSONL rows from `data/unified/by_language/en-bn/en_bn.jsonl` (7,752,001 pairs).
Each row has `source` (English) and `target` (Bengali). Because 94 `id` values are
duplicated in this corpus, verification is keyed by 0-based global `row_index`
(line number in the canonical file), not by `id`.

Judge EVERY pair ONE BY ONE semantically, checking meaning, facts, numbers, names,
negation, omissions/additions, nuance, grammar/fluency, and script/language leaks.
Do not skip rows or batch-guess.

Labels:
- `very_good`: meaning fully preserved (all facts/numbers/negation/entities/nuance),
  fluent/natural Bengali, no omissions or additions; minor subjective style preference allowed.
- `medium`: core meaning mostly preserved but non-fatal issues: literal/stiff/unnatural
  phrasing, register mismatch, small nuance loss/addition not changing main facts,
  minor awkwardness, or minor punctuation/format issue. Still valid for training.
- `rejected`: meaning changed or mistranslated; wrong number/entity/negation; significant
  omission/addition/hallucination; nonsense/unreadable; wrong language or foreign-script
  text leaked into a side in a way that corrupts/contaminates it; severe grammar;
  repetition/duplication; fundamentally wrong translation.

Special notes:
- Common established acronyms/product names/loanwords (DNA, LED, GPS, AI, EU, ARPANET,
  SNS, OS, QR, Wi-Fi, WhatsApp, Facebook, YouTube, etc.) may legitimately appear and are
  NOT errors.
- If the Bengali side contains unexplained English/foreign text replacing Bengali words,
  or the English source contains a random wrong-language word, mark `rejected`.
- Pure transliteration of a proper name into Bengali is fine; content-changing
  number/name/negation errors are `rejected`.

Automated prompt/output schema (`en-bn-compact-v1`):
- The corpus is split into fixed-size chunks (default 100 rows) and each chunk is sent
  to the model in sub-batches of 10 rows (`scripts/run_en_bn_verification.py`).
- Each sub-batch prompt lists rows as:
  `[n] EN: ...` then `BN: ...` on the next line, where `n` is 0-based within the
  sub-batch prompt.
- The model returns ONLY compact line verdicts in order:
  - `n|V` for very_good
  - `n|M|short specific reason` for medium
  - `n|R|short specific reason` for rejected
- Worker parsing accepts optional brackets around `n` and also accepts legacy JSONL lines
  `{"n":...,"quality":...,"reason":...,"issues":[]}`. Missing/duplicate rows are
  re-prompted in smaller repair rounds; unresolved sub-batches fail and are retried by
  chunk-level attempts with backoff.
- Each completed chunk is written atomically to
  `verdicts/shard_XXX/en_XXXXX.jsonl` with one line per canonical input row in order:
  `{"row_index": global_row_index, "id": ..., "quality": "very_good|medium|rejected", "reason": "...", "issues": [...]}`.
- Verdicts are provisional until `scripts/finalize_en_bn_verification.py` validates and
  merges all chunks.
