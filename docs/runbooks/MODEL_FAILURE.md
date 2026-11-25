# Runbook: model failure

## Degraded mode, as the user sees it
When the primary model fails, requests are routed to the backup endpoint (the previous release). The user sees the same response, with `provider: remote-backup`. When both models are down, the API answers with `status: "fallback"`, no prediction, and a message pointing to the reference solubility table. The review queue, the audit log and the metrics stay available, and new predictions are disabled.

## Recovery targets
- **RTO** (maximum unavailability of predictions): 4 hours.
- **RPO:** 0 for the review audit log, which is append-only and backed up hourly. The models can be rebuilt from DVC.

## Response steps
1. The alert "model failures above threshold" pages the on-call ML engineer, and the System Owner is notified.
2. Check `GET /health` and `/metrics` (`model_failure_count_*`).
3. **Decision to fail over:** the circuit breaker does it automatically after 3 consecutive failures. If the backup is also unhealthy, the on-call engineer decides whether to leave the fallback mode on or to switch predictions off with the kill switch.
4. Fix or roll back the primary model, as described in the restore section below.

## Restoring the service
1. Roll back to the previous model version: `dvc checkout models/model.safetensors.dvc@<previous-tag>`. The previous version is also the one deployed as the backup.
2. Redeploy the image. The checksum is verified when the model loads.
3. Switch back from the backup to the primary: the circuit breaker closes automatically once health checks pass.
4. **The service is restored when** `/health` reports `healthy` for 15 consecutive minutes and the failure counter stops growing.

## Failure mode analysis

| failure | probability | impact | mitigation |
|---|---|---|---|
| request timeout of the backup endpoint | medium | low | 5 s client timeout, circuit breaker |
| model file corrupted or tampered with | low | high | SHA-256 check, refuse to load |
| out-of-memory with very large batches | low | medium | batch limit of 100 and request body limit of 32 kB |
| catastrophic drift | low | high | PSI alert, rollback criteria in the model card |
| dependency failure (numpy ABI) | low | high | exact pins, image scanned and tested in CI |
