"""HTTP API (stdlib only): authentication, rate limiting, input limits, kill switch.

Routes
  POST /predict                  API key; batch of SMILES -> PredictionResponse list
  GET  /health                   probes the model with a canary molecule
  GET  /metrics                  Prometheus text (failures, reviews, latency)
  POST /review/<id>/decision     reviewer key; approve / reject / override with reason
  POST /admin/kill-switch        admin token; {"enabled": false} stops all predictions

Secrets come from the environment (see .env.example), never from the repository.
Errors reach the caller as a generic message with a request id; details stay in the
server log. Inputs and outputs are logged as SHA-256 digests plus the prediction, and
purged after logging.retention_days (privacy: no raw structures kept beyond need).
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import threading
import time
import uuid
from functools import wraps
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pydantic import ValidationError

from . import config, monitoring
from .oversight import ReviewQueue
from .schema import PredictionRequest, PredictionResponse
from .serving import Predictor

log = logging.getLogger(__name__)
MAX_BODY_BYTES = 32_768   # larger bodies are rejected with 413, never truncated


class State:
    def __init__(self, cfg: dict, predictor: Predictor | None = None, queue: ReviewQueue | None = None):
        self.cfg = cfg
        self.predictor = predictor or Predictor.from_config(cfg)
        self.queue = queue or ReviewQueue.from_config(cfg)
        self.predictions_enabled = cfg["kill_switch"]["predictions_enabled"]
        self.rate = RateLimiter(cfg["api"]["requests_per_minute"])
        self.prediction_log = Path(cfg["logging"]["prediction_log"])


class RateLimiter:
    """Fixed window per API key: at most N requests per minute."""

    def __init__(self, per_minute: int):
        self.per_minute, self.windows, self._lock = per_minute, {}, threading.Lock()

    def allow(self, key: str) -> bool:
        window = int(time.time() // 60)
        with self._lock:
            w, n = self.windows.get(key, (window, 0))
            n = n + 1 if w == window else 1
            self.windows[key] = (window, n)
        return n <= self.per_minute


def _keys(var: str) -> list[str]:
    return [k for k in os.environ.get(var, "").split(",") if k]


def _authorized(token: str | None, var: str) -> bool:
    return bool(token) and any(hmac.compare_digest(token, k) for k in _keys(var))


def require(var: str):
    """Decorator: the bearer token must be one of the keys in env `var` (RBAC by key set)."""
    def wrap(fn):
        @wraps(fn)
        def inner(state, headers, body, *args):
            token = (headers.get("Authorization") or "").removeprefix("Bearer ").strip()
            if not _authorized(token, var):
                return 401, {"error": "unauthorized"}
            return fn(state, headers, body, *args)
        return inner
    return wrap


@require("CHEMPROP_LITE_API_KEYS")
def predict(state: State, headers, body):
    if not state.predictions_enabled:
        return 503, {"status": "disabled", "message": "Predictions are switched off by an operator."}
    if not state.rate.allow(headers.get("Authorization", "")):
        return 429, {"error": "rate limit exceeded"}
    try:
        req = PredictionRequest.model_validate_json(body)
    except ValidationError as exc:
        return 422, {"error": "invalid input", "detail": [e["msg"] for e in exc.errors()][:5]}
    started = time.perf_counter()
    results = [state.queue.submit(p, req.use_case) for p in state.predictor.predict(req.smiles)]
    monitoring.latencies.append(time.perf_counter() - started)
    monitoring.incr("requests_total")
    _log_predictions(state, req, results)
    return 200, {"results": [r.model_dump() for r in results]}


@require("CHEMPROP_LITE_REVIEWER_KEYS")
def review_decision(state: State, headers, body, item_id: str):
    data = json.loads(body or b"{}")
    operator = sha256(headers["Authorization"].encode()).hexdigest()[:12]  # pseudonymous id
    item = state.queue.decide(item_id, operator, data.get("decision", ""), data.get("reason", ""))
    return 200, {"review_id": item.id, "status": item.status.value}


@require("CHEMPROP_LITE_ADMIN_TOKENS")
def kill_switch(state: State, headers, body):
    """Privileged: only admin tokens can stop or restart predictions."""
    enabled = bool(json.loads(body or b"{}").get("enabled", False))
    state.predictions_enabled = enabled
    log.warning("kill switch: predictions_enabled=%s", enabled)
    monitoring.send_alert("kill switch toggled", {"predictions_enabled": enabled}, "critical")
    return 200, {"predictions_enabled": enabled}


def _log_predictions(state: State, req: PredictionRequest, results: list[PredictionResponse]) -> None:
    state.prediction_log.parent.mkdir(parents=True, exist_ok=True)
    with state.prediction_log.open("a", encoding="utf-8") as fh:
        for s, r in zip(req.smiles, results):
            fh.write(json.dumps({"ts": time.time(), "input_sha256": sha256(s.encode()).hexdigest(),
                                 "use_case": req.use_case, "status": r.status,
                                 "prediction": r.prediction, "uncertainty": r.uncertainty,
                                 "provider": r.provider, "review_id": r.review_id}) + "\n")


def purge_prediction_log(path: Path, retention_days: int) -> int:
    """Drop log lines older than the retention period; returns how many were removed."""
    if not path.exists():
        return 0
    cutoff = time.time() - retention_days * 86_400
    lines = path.read_text(encoding="utf-8").splitlines()
    keep = [ln for ln in lines if json.loads(ln)["ts"] >= cutoff]
    path.write_text("".join(ln + "\n" for ln in keep), encoding="utf-8")
    return len(lines) - len(keep)


def handle(state: State, method: str, path: str, headers: dict, body: bytes):
    """Pure request handler: (status, json body). Never leaks an internal error."""
    if len(body) > MAX_BODY_BYTES:
        return 413, {"error": f"request body larger than {MAX_BODY_BYTES} bytes"}
    try:
        if method == "POST" and path == "/predict":
            return predict(state, headers, body)
        if method == "GET" and path == "/health":
            h = state.predictor.health_check()
            return (200 if h["status"] == "healthy" else 503), h
        if method == "POST" and path.startswith("/review/") and path.endswith("/decision"):
            return review_decision(state, headers, body, path.split("/")[2])
        if method == "POST" and path == "/admin/kill-switch":
            return kill_switch(state, headers, body)
        return 404, {"error": "not found"}
    except Exception:  # noqa: BLE001 - logged with a request id, generic message to the caller
        request_id = uuid.uuid4().hex[:8]
        log.exception("request %s failed", request_id)
        return 500, {"error": "internal error", "request_id": request_id}


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    cfg = config.load()
    state = State(cfg)
    purge_prediction_log(state.prediction_log, cfg["logging"]["retention_days"])

    class Handler(BaseHTTPRequestHandler):
        def _serve(self, method):
            if self.path == "/metrics":
                return self._send(200, monitoring.prometheus_text(), "text/plain")
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(min(length, MAX_BODY_BYTES + 1))
            status, payload = handle(state, method, self.path, dict(self.headers), body)
            self._send(status, json.dumps(payload), "application/json")

        def _send(self, status, text, ctype):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("X-AI-Generated", "true")
            self.end_headers()
            self.wfile.write(text.encode())

        def do_GET(self):
            self._serve("GET")

        def do_POST(self):
            self._serve("POST")

    host, port = cfg["api"]["host"], cfg["api"]["port"]
    log.info("serving on %s:%s", host, port)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
