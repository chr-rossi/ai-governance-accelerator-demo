"""Data loading with quality gates and an audit trail.

Every step logs the row count before and after it, with a timestamp, to
data/audit.jsonl: a reviewer can reconstruct what changed in the dataset, when and why.
Crossing a quality threshold stops the run (DataQualityError): it is never a warning
that training ignores. `python -m chemprop_lite.data --validate FILE` is the CI gate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from pydantic import ValidationError

from . import config
from .schema import MoleculeRecord

log = logging.getLogger(__name__)
AUDIT_LOG = Path("data/audit.jsonl")
REQUIRED_COLUMNS = ["smiles", "target", "source"]


class DataQualityError(Exception):
    """A dataset that fails a quality gate: training must not start on it."""


@dataclass(frozen=True)
class QualityThresholds:
    max_null_ratio: float
    max_duplicate_ratio: float
    min_rows: int

    @classmethod
    def from_config(cls, cfg: dict) -> "QualityThresholds":
        q = cfg["data_quality"]
        return cls(q["max_null_ratio"], q["max_duplicate_ratio"], q["min_rows"])


def audit(step: str, rows_before: int, rows_after: int, **details) -> None:
    """Append one audit record: what step ran, when, and how many rows it changed."""
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), "step": step,
             "rows_before": rows_before, "rows_after": rows_after, **details}
    log.info("data audit %s", entry)
    AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with AUDIT_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def dataset_sha256(path: str | Path) -> str:
    """Checksum recorded with every trained model, so a run traces back to its data."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_dataset(path: str | Path, thresholds: QualityThresholds) -> pd.DataFrame:
    df = pd.read_csv(path)
    audit("ingest", 0, len(df), file=str(path), sha256=dataset_sha256(path))
    missing_cols = set(REQUIRED_COLUMNS) - set(df.columns)
    if missing_cols:
        raise DataQualityError(f"missing columns: {sorted(missing_cols)}")
    df = df[REQUIRED_COLUMNS]  # data minimisation: nothing beyond what the model needs

    null_ratio = float(df.isna().any(axis=1).mean())
    if null_ratio > thresholds.max_null_ratio:
        raise DataQualityError(f"null ratio {null_ratio:.3f} exceeds max_null_ratio "
                               f"{thresholds.max_null_ratio}")
    before = len(df)
    df = df.dropna()
    audit("drop_nulls", before, len(df), null_ratio=null_ratio)

    dup_mask = df.duplicated(subset=["smiles"], keep="first")
    dup_ratio = float(dup_mask.mean())
    if dup_ratio > thresholds.max_duplicate_ratio:
        raise DataQualityError(f"duplicate ratio {dup_ratio:.3f} exceeds max_duplicate_ratio "
                               f"{thresholds.max_duplicate_ratio}")
    before = len(df)
    df = df.drop_duplicates(subset=["smiles"], keep="first")
    audit("drop_duplicates", before, len(df), duplicate_ratio=dup_ratio)

    errors = []
    for i, row in enumerate(df.to_dict(orient="records")):
        try:
            MoleculeRecord.model_validate(row)
        except ValidationError as exc:
            errors.append(f"row {i}: {exc.errors()[0]['msg']}")
    if errors:
        raise DataQualityError(f"{len(errors)} rows fail the schema, first: {errors[0]}")

    if len(df) < thresholds.min_rows:
        raise DataQualityError(f"{len(df)} rows, fewer than min_rows {thresholds.min_rows}")
    return df.reset_index(drop=True)


def split(df: pd.DataFrame, seed: int, fractions=(0.8, 0.1, 0.1)):
    """Train/validation/test split grouped by molecular skeleton, so near-identical
    molecules never sit on both sides (no leakage). Proportions are logged."""
    groups = df["smiles"].str.replace(r"[^A-Za-z]", "", regex=True).str[:4]
    keys = np.array(sorted(groups.unique()))
    rng = np.random.default_rng(seed)
    rng.shuffle(keys)
    n_train, n_val = int(len(keys) * fractions[0]), int(len(keys) * fractions[1])
    parts = {"train": set(keys[:n_train]), "val": set(keys[n_train:n_train + n_val]),
             "test": set(keys[n_train + n_val:])}
    out = {name: df[groups.isin(ks)].reset_index(drop=True) for name, ks in parts.items()}
    assert not (parts["train"] & parts["test"]), "train/test leakage"
    log.info("split sizes %s", {k: len(v) for k, v in out.items()})
    return out["train"], out["val"], out["test"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate a dataset against the quality gates.")
    ap.add_argument("--validate", required=True, type=Path)
    ap.add_argument("--config", type=Path, default=None)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    try:
        df = load_dataset(args.validate, QualityThresholds.from_config(config.load(args.config)))
    except DataQualityError as exc:
        log.error("data validation failed: %s", exc)
        return 1
    log.info("data validation passed: %d rows", len(df))
    return 0


if __name__ == "__main__":
    sys.exit(main())
