"""Configuration: config/default.yaml, overridden by environment variables, overridden
by CLI arguments (train.py). No threshold is hard-coded in the pipeline itself."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "config" / "default.yaml"

# environment variable -> (section, key)
_ENV = {
    "CHEMPROP_LITE_MAX_NULL_RATIO": ("data_quality", "max_null_ratio"),
    "CHEMPROP_LITE_MAX_DUPLICATE_RATIO": ("data_quality", "max_duplicate_ratio"),
    "CHEMPROP_LITE_MIN_ROWS": ("data_quality", "min_rows"),
    "CHEMPROP_LITE_REVIEW_UNCERTAINTY": ("oversight", "uncertainty_threshold"),
    "CHEMPROP_LITE_PREDICTIONS_ENABLED": ("kill_switch", "predictions_enabled"),
    "CHEMPROP_LITE_BACKUP_URL": ("serving", "backup_url"),
}


def load(path: str | Path | None = None) -> dict:
    cfg = yaml.safe_load(Path(path or DEFAULT_PATH).read_text(encoding="utf-8"))
    for var, (section, key) in _ENV.items():
        raw = os.environ.get(var)
        if raw is None:
            continue
        current = cfg[section].get(key)
        if isinstance(current, bool):
            cfg[section][key] = raw.strip().lower() in {"1", "true", "yes", "on"}
        elif isinstance(current, int):
            cfg[section][key] = int(raw)
        elif isinstance(current, float):
            cfg[section][key] = float(raw)
        else:
            cfg[section][key] = raw
    return cfg
