"""Featurisation and the model: a bagged ensemble of ridge regressors.

The ensemble gives built-in redundancy (one corrupted member does not take the model
down) and an uncertainty estimate: the spread of the members' predictions.

Serialisation is safe by construction: weights are stored with safetensors (tensors
only, no code can run on load), next to a SHA-256 file that is checked before loading.
pickle / joblib are never used for model artefacts.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from safetensors.numpy import load_file, save_file

N_FEATURES = 512


def featurize(smiles: list[str]) -> np.ndarray:
    """Hashed character 1..3-gram counts (a light stand-in for a molecular graph)."""
    x = np.zeros((len(smiles), N_FEATURES))
    for i, s in enumerate(smiles):
        for n in (1, 2, 3):
            for j in range(len(s) - n + 1):
                h = int.from_bytes(hashlib.blake2b(s[j:j + n].encode(), digest_size=4).digest(), "big")
                x[i, h % N_FEATURES] += 1.0
    return x


class RidgeEnsemble:
    def __init__(self, n_members: int = 5, alpha: float = 1.0, seed: int = 0):
        self.n_members, self.alpha, self.seed = n_members, alpha, seed
        self.weights: np.ndarray | None = None   # (members, features + 1)
        self.train_loss: list[float] = []

    def fit(self, smiles: list[str], y: np.ndarray) -> "RidgeEnsemble":
        rng = np.random.default_rng(self.seed)   # reproducible bootstrap
        x = np.hstack([featurize(smiles), np.ones((len(smiles), 1))])
        members, self.train_loss = [], []
        for _ in range(self.n_members):
            idx = rng.integers(0, len(y), len(y))
            xb, yb = x[idx], y[idx]
            w = np.linalg.solve(xb.T @ xb + self.alpha * np.eye(x.shape[1]), xb.T @ yb)
            members.append(w)
            self.train_loss.append(float(np.mean((xb @ w - yb) ** 2)))
        self.weights = np.stack(members)
        return self

    def predict(self, smiles: list[str]) -> tuple[np.ndarray, np.ndarray]:
        """Mean prediction and uncertainty (std across ensemble members, voting by averaging)."""
        if self.weights is None:
            raise RuntimeError("model not trained")
        x = np.hstack([featurize(smiles), np.ones((len(smiles), 1))])
        per_member = x @ self.weights.T
        return per_member.mean(axis=1), per_member.std(axis=1)

    def save(self, path: str | Path, metadata: dict) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        save_file({"weights": self.weights}, str(path),
                  metadata={"alpha": str(self.alpha), "seed": str(self.seed)})
        path.with_suffix(".sha256").write_text(_sha256(path), encoding="utf-8")
        path.with_suffix(".json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "RidgeEnsemble":
        path = Path(path)
        expected = path.with_suffix(".sha256").read_text(encoding="utf-8").strip()
        if _sha256(path) != expected:
            raise ValueError(f"checksum mismatch for {path}: refusing to load a tampered model")
        from safetensors import safe_open  # noqa: PLC0415 - header metadata only
        with safe_open(str(path), framework="numpy") as fh:
            meta = fh.metadata()
        weights = load_file(str(path))["weights"]   # safetensors: never unpickles
        model = cls(n_members=weights.shape[0], alpha=float(meta["alpha"]), seed=int(meta["seed"]))
        model.weights = weights
        return model


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
