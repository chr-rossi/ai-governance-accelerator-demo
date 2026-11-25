import json
from pathlib import Path

import pandas as pd
import pytest

from chemprop_lite.data import DataQualityError, QualityThresholds, load_dataset, split

OK = QualityThresholds(max_null_ratio=0.05, max_duplicate_ratio=0.10, min_rows=40)


def test_real_dataset_passes_and_is_audited(dataset):
    df = load_dataset(dataset, OK)
    assert len(df) >= 40
    steps = [json.loads(line)["step"] for line in Path("data/audit.jsonl").read_text().splitlines()]
    assert steps == ["ingest", "drop_nulls", "drop_duplicates"]


def test_null_ratio_above_threshold_stops_the_run(tmp_path, dataset):
    df = pd.read_csv(dataset)
    df.loc[:20, "target"] = None
    bad = tmp_path / "bad.csv"
    df.to_csv(bad, index=False)
    with pytest.raises(DataQualityError, match="null ratio"):
        load_dataset(bad, OK)


def test_duplicates_above_threshold_stop_the_run(tmp_path, dataset):
    df = pd.read_csv(dataset)
    bad = tmp_path / "dup.csv"
    pd.concat([df, df.head(40)]).to_csv(bad, index=False)
    with pytest.raises(DataQualityError, match="duplicate ratio"):
        load_dataset(bad, OK)


def test_out_of_range_target_fails_the_schema(tmp_path, dataset):
    df = pd.read_csv(dataset)
    df.loc[0, "target"] = 99.0
    bad = tmp_path / "range.csv"
    df.to_csv(bad, index=False)
    with pytest.raises(DataQualityError, match="schema"):
        load_dataset(bad, OK)


def test_split_has_no_leakage_and_is_reproducible(dataset):
    df = load_dataset(dataset, OK)
    a = split(df, seed=1)
    b = split(df, seed=1)
    assert all(x.equals(y) for x, y in zip(a, b))
    assert not set(a[0]["smiles"]) & set(a[2]["smiles"])
