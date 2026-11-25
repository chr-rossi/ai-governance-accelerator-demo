"""Runtime monitoring: failure counters, drift detection, resource usage and alerts.

Metrics are exposed in Prometheus text format on /metrics (api.py). Alerts go to the
webhook in ALERT_WEBHOOK_URL (Slack or PagerDuty Events API compatible); when it is
not set they are logged at ERROR level, which the log shipper forwards to the SIEM.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.request
from collections import Counter, deque

import numpy as np

log = logging.getLogger(__name__)

_lock = threading.Lock()
counters: Counter = Counter()          # e.g. model_failure_count, requests_total
latencies: deque = deque(maxlen=1000)  # seconds, last 1000 requests


def incr(name: str, by: int = 1) -> None:
    with _lock:
        counters[name] += by


def send_alert(title: str, details: dict, severity: str = "warning") -> None:
    """Notify the on-call channel. Never raises: alerting must not break serving."""
    payload = {"title": title, "severity": severity, "details": details, "ts": time.time()}
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if not url:
        log.error("ALERT %s", json.dumps(payload))
        return
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=5)
    except OSError as exc:
        log.error("alert delivery failed (%s): %s", exc, json.dumps(payload))


def record_model_failure(provider: str, error: Exception, threshold: int) -> None:
    """Count a failed model call and page when failures pass the threshold."""
    incr("model_failure_count")
    incr(f"model_failure_count_{provider}")
    if counters["model_failure_count"] % threshold == 0:
        send_alert("model failures above threshold",
                   {"provider": provider, "error": type(error).__name__,
                    "model_failure_count": counters["model_failure_count"]}, "critical")


def population_stability_index(reference: np.ndarray, current: np.ndarray, bins: int = 10) -> float:
    """PSI between the training prediction distribution and the live one."""
    edges = np.quantile(reference, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    ref = np.histogram(reference, edges)[0] / len(reference) + 1e-6
    cur = np.histogram(current, edges)[0] / max(len(current), 1) + 1e-6
    return float(np.sum((cur - ref) * np.log(cur / ref)))


def check_drift(reference: np.ndarray, current: np.ndarray, psi_threshold: float) -> float:
    psi = population_stability_index(reference, current)
    if psi > psi_threshold:
        send_alert("prediction drift detected", {"psi": psi, "threshold": psi_threshold})
    return psi


def check_resources(max_p95_latency_s: float, max_requests_per_hour: int) -> None:
    """Latency and volume (the cost driver of the backup provider) against thresholds."""
    with _lock:
        lat = list(latencies)
        requests = counters["requests_total"]
    if lat and float(np.percentile(lat, 95)) > max_p95_latency_s:
        send_alert("p95 latency above threshold", {"p95_s": float(np.percentile(lat, 95))})
    if requests > max_requests_per_hour:
        send_alert("request volume above budget", {"requests": requests}, "critical")


def prometheus_text() -> str:
    with _lock:
        lines = [f"chemprop_lite_{k} {v}" for k, v in sorted(counters.items())]
        if latencies:
            lines.append(f"chemprop_lite_latency_p95_seconds {np.percentile(list(latencies), 95):.4f}")
    return "\n".join(lines) + "\n"
