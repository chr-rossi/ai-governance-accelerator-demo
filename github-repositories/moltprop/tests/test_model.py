import numpy as np
import pytest

from chemprop_lite.data import QualityThresholds, load_dataset
from chemprop_lite.model import RidgeEnsemble


def _trained(dataset, seed=0):
    df = load_dataset(dataset, QualityThresholds(0.05, 0.10, 40))
    return RidgeEnsemble(n_members=5, seed=seed).fit(df["smiles"].tolist(), df["target"].to_numpy()), df


def test_ensemble_gives_mean_and_uncertainty(dataset):
    model, df = _trained(dataset)
    mean, std = model.predict(df["smiles"].tolist()[:5])
    assert mean.shape == std.shape == (5,)
    assert (std >= 0).all()


def test_same_seed_same_model(dataset):
    a, _ = _trained(dataset, seed=3)
    b, _ = _trained(dataset, seed=3)
    assert np.allclose(a.weights, b.weights)


def test_save_load_roundtrip_without_pickle(dataset, tmp_path):
    model, _ = _trained(dataset)
    path = tmp_path / "m.safetensors"
    model.save(path, {"note": "test"})
    loaded = RidgeEnsemble.load(path)
    assert np.allclose(loaded.weights, model.weights)


def test_tampered_model_is_refused(dataset, tmp_path):
    model, _ = _trained(dataset)
    path = tmp_path / "m.safetensors"
    model.save(path, {})
    path.write_bytes(path.read_bytes() + b"x")
    with pytest.raises(ValueError, match="checksum"):
        RidgeEnsemble.load(path)


@pytest.mark.parametrize("smiles", ["C" * 200, "c1ccccc1" * 20, "N", "CC(=O)OCl"])
def test_robust_to_edge_case_inputs(dataset, smiles):
    """Robustness: long, repetitive and minimal inputs give finite predictions."""
    model, _ = _trained(dataset)
    mean, std = model.predict([smiles])
    assert np.isfinite(mean).all() and np.isfinite(std).all()
