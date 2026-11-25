import json

import pytest

from chemprop_lite import config
from chemprop_lite.api import MAX_BODY_BYTES, State, handle, purge_prediction_log
from chemprop_lite.oversight import NotApproved, ReviewQueue, verify_chain
from chemprop_lite.schema import PredictionResponse
from chemprop_lite.serving import Predictor
from tests.test_serving_failures import Healthy

USER = {"Authorization": "Bearer test-user-key"}
REVIEWER = {"Authorization": "Bearer test-reviewer-key"}
ADMIN = {"Authorization": "Bearer test-admin-token"}


def _pred(u):
    return PredictionResponse(smiles="CCO", prediction=1.0, uncertainty=u, status="released", provider="t")


@pytest.fixture
def queue(tmp_path):
    return ReviewQueue(0.35, tmp_path / "audit.jsonl", queue_alert_size=2, queue_alert_wait_s=60)


def test_confident_exploration_is_auto_released(queue):
    r = queue.submit(_pred(0.1), "exploration")
    assert r.status == "released" and queue.release(r.review_id).prediction == 1.0


def test_uncertain_or_high_risk_waits_for_a_human(queue):
    for r in (queue.submit(_pred(0.9), "exploration"), queue.submit(_pred(0.1), "toxicity_screening")):
        assert r.status == "pending_review" and r.prediction is None
        with pytest.raises(NotApproved):
            queue.release(r.review_id)


def test_human_decisions_are_audited_and_tamper_evident(queue, tmp_path):
    r = queue.submit(_pred(0.9), "lead_selection")
    queue.decide(r.review_id, "op-1", "approve", "consistent with assay data")
    assert queue.release(r.review_id).prediction == 1.0
    line = json.loads((tmp_path / "audit.jsonl").read_text())
    assert {"timestamp", "operator", "decision", "reason"} <= set(line)
    assert verify_chain(tmp_path / "audit.jsonl")
    (tmp_path / "audit.jsonl").write_text(json.dumps({**line, "decision": "reject"}) + "\n")
    assert not verify_chain(tmp_path / "audit.jsonl")


def _state(tmp_path):
    cfg = config.load()
    cfg["logging"]["prediction_log"] = str(tmp_path / "pred.jsonl")
    cfg["oversight"]["audit_log"] = str(tmp_path / "audit.jsonl")
    return State(cfg, predictor=Predictor([Healthy("local")]))


def test_predict_requires_an_api_key(tmp_path):
    body = json.dumps({"smiles": ["CCO"]}).encode()
    assert handle(_state(tmp_path), "POST", "/predict", {}, body)[0] == 401
    status, payload = handle(_state(tmp_path), "POST", "/predict", USER, body)
    assert status == 200 and payload["results"][0]["ai_generated"] is True


def test_malformed_and_oversized_inputs_are_rejected(tmp_path):
    s = _state(tmp_path)
    assert handle(s, "POST", "/predict", USER, b'{"smiles": ["C((C"]}')[0] == 422
    assert handle(s, "POST", "/predict", USER, b"x" * (MAX_BODY_BYTES + 1))[0] == 413


def test_kill_switch_needs_admin_and_stops_predictions(tmp_path):
    s = _state(tmp_path)
    off = b'{"enabled": false}'
    assert handle(s, "POST", "/admin/kill-switch", USER, off)[0] == 401
    assert handle(s, "POST", "/admin/kill-switch", ADMIN, off)[0] == 200
    assert handle(s, "POST", "/predict", USER, b'{"smiles": ["CCO"]}')[0] == 503


def test_rate_limit(tmp_path):
    s = _state(tmp_path)
    s.rate.per_minute = 2
    codes = [handle(s, "POST", "/predict", USER, b'{"smiles": ["CCO"]}')[0] for _ in range(3)]
    assert codes == [200, 200, 429]


def test_prediction_log_retention(tmp_path):
    log = tmp_path / "p.jsonl"
    log.write_text(json.dumps({"ts": 0}) + "\n" + json.dumps({"ts": 9e12}) + "\n")
    assert purge_prediction_log(log, retention_days=90) == 1
