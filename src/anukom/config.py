"""Shared configuration and paths."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
SYNTHETIC = DATA / "synthetic"
GOLD = DATA / "gold"
EVAL = DATA / "eval"
MANIFESTS = DATA / "manifests"
CONFIGS = ROOT / "configs"
MODELS = ROOT / "models"
CHECKPOINTS = ROOT / "checkpoints"
REPORTS = ROOT / "reports"

LANG_MAP_PATH = CONFIGS / "lang_map.yaml"


def lang_map() -> dict:
    with LANG_MAP_PATH.open(encoding="utf-8") as f:
        return yaml.safe_load(f)["languages"]


def lang_code(lang: str, family: str) -> str:
    """Map a short code (en/zh/ja/ko/bn) to a model/benchmark-specific code."""
    return lang_map()[lang][family]
