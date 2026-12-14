"""fastText language identification wrapper (lid.176)."""

from __future__ import annotations

from pathlib import Path

import fasttext

DEFAULT_MODEL = Path(__file__).resolve().parents[3] / "models" / "lid" / "lid.176.ftz"

# fastText uses ISO 639-1-ish labels; map to our short codes.
LABEL_MAP = {
    "en": "en",
    "zh": "zh",
    "ja": "ja",
    "ko": "ko",
    "bn": "bn",
    "hi": "hi",
}


class LangId:
    def __init__(self, model_path: str | Path = DEFAULT_MODEL):
        self.model = fasttext.load_model(str(model_path))

    def predict(self, text: str) -> tuple[str, float]:
        text = " ".join(text.split())
        if not text:
            return "unknown", 0.0
        line = text.replace("\n", " ")
        try:
            labels, scores = self.model.predict(line, k=1)
            raw = labels[0].replace("__label__", "")
            score = float(scores[0])
        except ValueError:
            # fasttext<=0.9.2 is incompatible with NumPy 2.x (copy=False).
            res = self.model.f.predict(line, 1, 0.0, "strict")
            if not res:
                return "unknown", 0.0
            score, raw = res[0]
            raw = raw.replace("__label__", "")
            score = float(score)
        return LABEL_MAP.get(raw, raw), score
