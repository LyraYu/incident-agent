"""
Central configuration: single place for settings that may change.
Keeping these here means changing the model or data path touches one file.
"""

import os
from pathlib import Path

# --- Project root: this file now lives in src/, so climb one extra level ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# --- Dataset location ---
DATA_PATH = PROJECT_ROOT / "data" / "plant_dataset.xlsx"

# --- LLM model ---
# Defaults below; the evaluation workflow overrides them through environment
# variables to run the same code on a second model tier.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview")
# Gemini 3.x only; set to "none" for flash-lite / 2.x.
_thinking = os.getenv("GEMINI_THINKING_LEVEL", "low")
GEMINI_THINKING_LEVEL = None if _thinking.lower() == "none" else _thinking