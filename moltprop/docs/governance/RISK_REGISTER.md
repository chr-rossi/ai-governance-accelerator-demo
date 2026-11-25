# AI risk register

Last reviewed: 2026-10-15 by the ML Platform Lead and the AI Governance Officer. Reviewed every 6 months and after a significant change.

| id | risk | probability | impact | mitigation | automated test |
|---|---|---|---|---|---|
| R1 | data drift: live molecules differ from the training domain | medium | medium | PSI drift check (threshold 0.2) with alert; retraining trigger | `monitoring.check_drift` |
| R2 | data poisoning or corrupted dataset | low | high | quality gates, anomalous training loss stops the run, dataset checksum | `tests/test_data.py` |
| R3 | adversarial or malformed inputs | medium | low | strict SMILES validation, size limits, rate limiting | `tests/test_oversight_and_api.py` |
| R4 | over-reliance on uncertain predictions (automation bias) | medium | high | human review above the uncertainty threshold | `tests/test_oversight_and_api.py` |
| R5 | model or provider outage | medium | medium | backup endpoint, circuit breaker, explicit fallback | `tests/test_serving_failures.py` |
| R6 | tampered model artefact | low | high | safetensors without pickle, SHA-256 verified on load | `tests/test_model.py` |
| R7 | vulnerable dependency | medium | medium | pip-audit, OSV, Trivy, Dependabot | CI `dependency-scan` |
| R8 | performance regression after retraining | medium | medium | release thresholds in train.py | CI `train` job |
