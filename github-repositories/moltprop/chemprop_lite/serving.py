"""Model serving with redundancy and graceful degradation.

Two distinct model providers: the local ensemble (primary) and a remote backup
endpoint (another deployment of the previous model version, serving.backup_url).
`Predictor.predict` routes to the primary and, on failure or timeout, switches to the
backup; if both are down the caller gets an explicit fallback response that says the
model is unavailable. It never invents a number. Docs: docs/runbooks/MODEL_FAILURE.md.
"""
from __future__ import annotations

import json
import logging
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import monitoring
from .model import RidgeEnsemble
from .schema import PredictionResponse, normalize

log = logging.getLogger(__name__)

CANARY_SMILES = "CCO"            # ethanol: known log solubility around 1.1
CANARY_RANGE = (-1.0, 2.5)


class ModelUnavailable(Exception):
    """A provider could not answer (load error, timeout, bad output)."""


class LocalProvider:
    name = "local-ensemble"

    def __init__(self, model_path: str | Path):
        self.model_path = Path(model_path)
        self._model: RidgeEnsemble | None = None

    def predict(self, smiles: list[str]) -> list[dict]:
        try:
            if self._model is None:
                self._model = RidgeEnsemble.load(self.model_path)
            mean, std = self._model.predict(smiles)
        except (OSError, ValueError, RuntimeError) as exc:
            raise ModelUnavailable(f"local model: {exc}") from exc
        return [{"smiles": s, "prediction": float(m), "uncertainty": float(u)}
                for s, m, u in zip(smiles, mean, std)]


class RemoteProvider:
    name = "remote-backup"

    def __init__(self, url: str, timeout_s: float):
        self.url, self.timeout_s = url, timeout_s

    def predict(self, smiles: list[str]) -> list[dict]:
        req = urllib.request.Request(self.url, data=json.dumps({"smiles": smiles}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:  # explicit timeout
                body = json.loads(resp.read())
        except (urllib.error.URLError, socket.timeout, TimeoutError, json.JSONDecodeError) as exc:
            raise ModelUnavailable(f"remote backup: {exc}") from exc
        return [{"smiles": s, **r} for s, r in zip(smiles, body["results"])]


class CircuitBreaker:
    """Stop calling a provider after `max_failures` in a row, retry after `reset_s`."""

    def __init__(self, max_failures: int, reset_s: float):
        self.max_failures, self.reset_s = max_failures, reset_s
        self.failures, self.opened_at = 0, 0.0

    def allow(self) -> bool:
        if self.failures < self.max_failures:
            return True
        return time.monotonic() - self.opened_at > self.reset_s

    def record(self, ok: bool) -> None:
        self.failures = 0 if ok else self.failures + 1
        if self.failures >= self.max_failures:
            self.opened_at = time.monotonic()


class Predictor:
    def __init__(self, providers: list, alert_threshold: int = 5,
                 breaker_failures: int = 3, breaker_reset_s: float = 30.0):
        self.providers = providers
        self.alert_threshold = alert_threshold
        self.breakers = {p.name: CircuitBreaker(breaker_failures, breaker_reset_s) for p in providers}

    @classmethod
    def from_config(cls, cfg: dict) -> "Predictor":
        s = cfg["serving"]
        providers = [LocalProvider(s["model_path"])]
        if s.get("backup_url"):
            providers.append(RemoteProvider(s["backup_url"], s["timeout_s"]))
        return cls(providers, s["alert_after_failures"], s["breaker_failures"], s["breaker_reset_s"])

    def predict(self, smiles: list[str]) -> list[PredictionResponse]:
        """Route across providers in order; fall back only when all of them fail."""
        for provider in self.providers:
            breaker = self.breakers[provider.name]
            if not breaker.allow():
                continue
            try:
                raw = provider.predict(smiles)
                out = [normalize(r, provider.name) for r in raw]
            except (ModelUnavailable, ValueError, KeyError) as exc:
                breaker.record(ok=False)
                log.warning("provider %s failed, switching: %s", provider.name, exc)
                monitoring.record_model_failure(provider.name, exc, self.alert_threshold)
                continue
            breaker.record(ok=True)
            return out
        return [fallback_response(s) for s in smiles]

    def health_check(self) -> dict:
        """Probe the primary model with a canary molecule, not a static OK."""
        try:
            [r] = self.providers[0].predict([CANARY_SMILES])
        except ModelUnavailable as exc:
            return {"status": "unhealthy", "provider": self.providers[0].name, "error": str(exc)}
        ok = CANARY_RANGE[0] <= r["prediction"] <= CANARY_RANGE[1]
        return {"status": "healthy" if ok else "degraded", "provider": self.providers[0].name,
                "canary_prediction": r["prediction"]}


def fallback_response(smiles: str) -> PredictionResponse:
    """Degraded mode: an honest 'unavailable' answer, never a fabricated prediction."""
    return PredictionResponse(
        smiles=smiles, prediction=None, uncertainty=None, status="fallback", provider="none",
        message="The prediction service is temporarily unavailable. Use the reference "
                "solubility table or submit the molecule for experimental measurement.")
