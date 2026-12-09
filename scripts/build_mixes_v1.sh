#!/usr/bin/env bash
# Build the 4-language v1 mixes after the CJK quality filter.
#
# The mined CCMatrix/MultiCCAligned/OpenSubtitles CJK shards are dominated by
# religious text and/or corrupted Bengali; keep them out of the general mix.
# They can be re-added later behind a COMET-QE + domain filter.
set -euo pipefail
cd "$(dirname "$0")/.."

EXCLUDE="opus_cjk/,opus_cjk_clean/zh_CCMatrix,opus_cjk_clean/ja_CCMatrix,opus_cjk_clean/ko_CCMatrix,opus_cjk_clean/ja_MultiCCAligned,opus_cjk_clean/ko_MultiCCAligned,opus_cjk_clean/ja_OpenSubtitles,opus_cjk_clean/ko_OpenSubtitles"

.venv/bin/python scripts/build_train_mix.py \
  --policy research --out data/processed/research_v1 \
  --exclude "$EXCLUDE" --max-per-corpus 2000000

.venv/bin/python scripts/build_train_mix.py \
  --policy release --out data/processed/release_v1 \
  --exclude "$EXCLUDE" --max-per-corpus 2000000
