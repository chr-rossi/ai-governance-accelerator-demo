import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    """Every test runs in a tmp dir (audit and prediction logs land there) with test keys."""
    monkeypatch.chdir(tmp_path)
    for var in ("CHEMPROP_LITE_API_KEYS", "CHEMPROP_LITE_REVIEWER_KEYS", "CHEMPROP_LITE_ADMIN_TOKENS"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("CHEMPROP_LITE_API_KEYS", "test-user-key")
    monkeypatch.setenv("CHEMPROP_LITE_REVIEWER_KEYS", "test-reviewer-key")
    monkeypatch.setenv("CHEMPROP_LITE_ADMIN_TOKENS", "test-admin-token")
    monkeypatch.delenv("ALERT_WEBHOOK_URL", raising=False)
    yield
    os.chdir(ROOT)


@pytest.fixture
def dataset():
    return ROOT / "data" / "molecules.csv"
