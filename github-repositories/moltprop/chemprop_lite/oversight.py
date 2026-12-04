"""Human oversight of predictions (human-in-the-loop), see docs/governance/HUMAN_OVERSIGHT.md.

Two supervision paths, chosen by risk:
- low risk (use case "exploration", uncertainty under the threshold): released
  automatically and logged (human-on-the-loop);
- high risk (use case "lead_selection" / "toxicity_screening", or uncertainty above
  oversight.uncertainty_threshold): queued as PENDING_REVIEW and NOT released until a
  reviewer approves it. `release()` refuses anything not approved: no code path
  bypasses the gate.

Every human decision is written to an append-only audit log, each line chained to the
previous one by its SHA-256, so a deleted or edited line is detectable (`verify_chain`).
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from . import monitoring
from .schema import PredictionResponse

HIGH_RISK_USE_CASES = {"lead_selection", "toxicity_screening"}


class RiskLevel(str, Enum):
    LOW = "low"         # confident exploration
    MEDIUM = "medium"   # exploration, but the model is uncertain
    HIGH = "high"       # the output drives a lab decision


AUTO_RELEASE, HUMAN_REVIEW = "auto_release", "human_review"
# The supervision path for each risk level (docs/governance/HUMAN_OVERSIGHT.md, matrix).
OVERSIGHT_POLICY = {RiskLevel.LOW: AUTO_RELEASE, RiskLevel.MEDIUM: HUMAN_REVIEW,
                    RiskLevel.HIGH: HUMAN_REVIEW}


class ReviewStatus(str, Enum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    AUTO_RELEASED = "auto_released"


class NotApproved(Exception):
    """Raised when something tries to release a prediction a human has not approved."""


@dataclass
class ReviewItem:
    id: str
    prediction: PredictionResponse
    use_case: str
    status: ReviewStatus
    created_at: float = field(default_factory=time.time)
    decided_at: float | None = None


class ReviewQueue:
    def __init__(self, uncertainty_threshold: float, audit_path: str | Path,
                 queue_alert_size: int, queue_alert_wait_s: float):
        self.uncertainty_threshold = uncertainty_threshold
        self.audit_path = Path(audit_path)
        self.queue_alert_size, self.queue_alert_wait_s = queue_alert_size, queue_alert_wait_s
        self.items: dict[str, ReviewItem] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_config(cls, cfg: dict) -> "ReviewQueue":
        o = cfg["oversight"]
        return cls(o["uncertainty_threshold"], o["audit_log"], o["queue_alert_size"],
                   o["queue_alert_wait_s"])

    def risk_level(self, pred: PredictionResponse, use_case: str) -> RiskLevel:
        """Classify the decision: high-impact use case first, then model confidence."""
        if use_case in HIGH_RISK_USE_CASES:
            return RiskLevel.HIGH
        if pred.uncertainty is None or pred.uncertainty > self.uncertainty_threshold:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW

    def submit(self, pred: PredictionResponse, use_case: str) -> PredictionResponse:
        if pred.status == "fallback":
            return pred
        if OVERSIGHT_POLICY[self.risk_level(pred, use_case)] == AUTO_RELEASE:
            item = self._add(pred, use_case, ReviewStatus.AUTO_RELEASED)
            monitoring.incr("auto_released_total")
            return pred.model_copy(update={"review_id": item.id})
        item = self._add(pred, use_case, ReviewStatus.PENDING_REVIEW)
        monitoring.incr("sent_to_review_total")
        self.check_backlog()
        return pred.model_copy(update={
            "status": "pending_review", "prediction": None, "review_id": item.id,
            "message": "Held for human review before release."})

    def decide(self, item_id: str, operator: str, decision: str, reason: str) -> ReviewItem:
        """Record a reviewer's approve / reject / override decision."""
        if decision not in {"approve", "reject", "override"} or not reason.strip():
            raise ValueError("decision must be approve|reject|override, with a reason")
        with self._lock:
            item = self.items[item_id]
            if item.status is not ReviewStatus.PENDING_REVIEW:
                raise ValueError(f"{item_id} is not pending review")
            item.status = ReviewStatus.REJECTED if decision == "reject" else ReviewStatus.APPROVED
            item.decided_at = time.time()
        self._audit({"review_id": item_id, "operator": operator, "decision": decision,
                     "reason": reason, "use_case": item.use_case,
                     "model_prediction": item.prediction.prediction,
                     "response_time_s": round(item.decided_at - item.created_at, 3)})
        monitoring.incr(f"human_{decision}_total")
        return item

    def release(self, item_id: str) -> PredictionResponse:
        item = self.items[item_id]
        if item.status not in (ReviewStatus.APPROVED, ReviewStatus.AUTO_RELEASED):
            raise NotApproved(f"{item_id} has status {item.status.value}")
        return item.prediction

    def check_backlog(self) -> None:
        """Alert when the review queue is too long or a prediction waits too long."""
        pending = [i for i in self.items.values() if i.status is ReviewStatus.PENDING_REVIEW]
        oldest = max((time.time() - i.created_at for i in pending), default=0.0)
        if len(pending) > self.queue_alert_size or oldest > self.queue_alert_wait_s:
            monitoring.send_alert("review queue backlog",
                                  {"pending": len(pending), "oldest_wait_s": round(oldest)})

    def oversight_metrics(self) -> dict:
        """Effectiveness of oversight: interventions, override/rejection rate, response time."""
        decided = [i for i in self.items.values() if i.decided_at]
        c = monitoring.counters
        n = max(len(decided), 1)
        return {"human_interventions": len(decided),
                "override_rate": c["human_override_total"] / n,
                "rejection_rate": c["human_reject_total"] / n,
                "mean_response_time_s": sum(i.decided_at - i.created_at for i in decided) / n}

    def _add(self, pred, use_case, status) -> ReviewItem:
        item = ReviewItem(uuid.uuid4().hex[:12], pred, use_case, status)
        with self._lock:
            self.items[item.id] = item
        return item

    def _audit(self, entry: dict) -> None:
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            prev = _last_hash(self.audit_path)
            entry = {"timestamp": datetime.now(timezone.utc).isoformat(), **entry, "prev": prev}
            entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
            with self.audit_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, sort_keys=True) + "\n")


def _last_hash(path: Path) -> str:
    if not path.exists() or not path.stat().st_size:
        return "0" * 64
    return json.loads(path.read_text(encoding="utf-8").splitlines()[-1])["hash"]


def verify_chain(path: str | Path) -> bool:
    """True if no audit line was edited, removed or reordered."""
    prev = "0" * 64
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        digest = entry.pop("hash")
        if entry["prev"] != prev or hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest() != digest:
            return False
        prev = digest
    return True
