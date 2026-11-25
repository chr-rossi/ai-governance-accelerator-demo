"""Training entry point.

    chemprop-lite-train --data data/molecules.csv --out models/model.safetensors \
        [--seed 0] [--max-null-ratio 0.05] [--max-duplicate-ratio 0.02] [--min-rows 50]

The run is refused if the data fail a quality gate, if a member's training loss is
anomalous, or if the test metrics miss the minimum thresholds of config/default.yaml
(documented in docs/MODEL_CARD.md). The model is saved with the dataset checksum, the
seed and the metrics, so every model traces back to the exact data it used.
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import __version__, config
from .data import DataQualityError, QualityThresholds, dataset_sha256, load_dataset, split
from .model import RidgeEnsemble

log = logging.getLogger(__name__)


def metrics(y: np.ndarray, pred: np.ndarray) -> dict:
    rmse = float(np.sqrt(np.mean((y - pred) ** 2)))
    ss_res, ss_tot = float(np.sum((y - pred) ** 2)), float(np.sum((y - y.mean()) ** 2))
    return {"rmse": rmse, "r2": 1 - ss_res / ss_tot if ss_tot else 0.0}


def main(argv=None) -> int:
    cfg = config.load()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("models/model.safetensors"))
    ap.add_argument("--seed", type=int, default=cfg["training"]["seed"])
    ap.add_argument("--max-null-ratio", type=float, default=cfg["data_quality"]["max_null_ratio"])
    ap.add_argument("--max-duplicate-ratio", type=float, default=cfg["data_quality"]["max_duplicate_ratio"])
    ap.add_argument("--min-rows", type=int, default=cfg["data_quality"]["min_rows"])
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO)

    thresholds = QualityThresholds(args.max_null_ratio, args.max_duplicate_ratio, args.min_rows)
    try:
        df = load_dataset(args.data, thresholds)
    except DataQualityError as exc:
        log.error("training refused: %s", exc)
        return 1
    train, val, test = split(df, seed=args.seed)

    t = cfg["training"]
    model = RidgeEnsemble(n_members=t["ensemble_size"], alpha=t["alpha"], seed=args.seed)
    model.fit(train["smiles"].tolist(), train["target"].to_numpy())
    if max(model.train_loss) > t["max_train_loss"]:
        log.error("anomalous training loss %.3f > %.3f: possible poisoned or drifted data",
                  max(model.train_loss), t["max_train_loss"])
        return 1

    pred, _ = model.predict(test["smiles"].tolist())
    scores = metrics(test["target"].to_numpy(), pred)
    log.info("test metrics %s", scores)
    if scores["r2"] < t["min_r2"] or scores["rmse"] > t["max_rmse"]:
        log.error("model below the release thresholds (min_r2=%s, max_rmse=%s): not saved",
                  t["min_r2"], t["max_rmse"])
        return 1

    model.save(args.out, {
        "model_version": __version__, "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.data), "dataset_sha256": dataset_sha256(args.data),
        "seed": args.seed, "split_sizes": [len(train), len(val), len(test)],
        "metrics": scores, "train_loss": model.train_loss,
        "approved_by": None,  # set by the Model Owner on release, see docs/runbooks/MODEL_RELEASE.md
    })
    log.info("model saved to %s", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
