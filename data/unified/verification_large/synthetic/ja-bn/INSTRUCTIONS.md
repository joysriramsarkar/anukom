# Synthetic ja→bn semantic verification

Judged pair-by-pair (two independent decision models, ensemble):

- `opencode/jev-1.13-free` (provider `opencode`)
- `openrouter/perplexity/pplx-decider-v1.3:free` (provider `openrouter`)

Rubric:
- `very_good`: full meaning preserved (all facts/numbers/negation/entities/nuance), fluent natural Bengali, no omissions or additions.
- `medium`: core meaning mostly preserved, non-fatal issues only (literal/stiff phrasing, small nuance loss, minor awkwardness, minor name/acronym formatting).
- `rejected`: meaning changed or mistranslated, wrong number/entity/negation, significant omission/addition/hallucination, nonsense, foreign-script leak, severe grammar, repetition.

Final label: reject if mean `P(rejected) >= 0.70` (calibrated on a 200-row stratified sample of the
human-audited ja→bn semantics: reject precision 0.97 / recall 0.91, exact 3-way agreement 82.5%);
otherwise choose `very_good` vs `medium` by mean probability. Raw verdicts with both models'
choices and probabilities are stored in `verdicts/verdicts.jsonl`.
