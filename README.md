# chemprop-lite

chemprop-lite estimates the **aqueous solubility** of a molecule from its SMILES string. Every estimate comes with an **uncertainty**. It is a small re-implementation of the ideas of [chemprop](https://github.com/chemprop/chemprop): a bagged ensemble of ridge regressors on hashed SMILES features replaces the message-passing network, so the whole system can be read in an afternoon.

> **You are using an AI system.** Every value returned by chemprop-lite is a model estimate, marked `ai_generated: true` and carrying the disclosure text of `chemprop_lite.AI_DISCLOSURE`. It is not a measurement. Confirm any value experimentally before you use it for a decision.

## How it works, in plain words

1. You send one or more molecules, written as SMILES.
2. Five slightly different models each make a guess. The answer is their average, and how much they disagree is the uncertainty.
3. If the models disagree too much, or if the answer will be used for an important decision (choosing a lead compound, toxicity screening), a chemist reviews it before it is released.
4. If the model is down, the service says so plainly. It never makes up a number.

## Quick start

```
uv sync --group dev
python scripts/make_demo_data.py                     # synthetic demo dataset
python -m chemprop_lite.data --validate data/molecules.csv
python -m chemprop_lite.train --data data/molecules.csv --out models/model.safetensors --seed 0
CHEMPROP_LITE_API_KEYS=... python -m chemprop_lite.api   # serve on 127.0.0.1:8080
python -m pytest -q
```

Request: `POST /predict` with `{"smiles": ["CCO"], "use_case": "exploration"}` and header `Authorization: Bearer <key>`.

## Architecture

| module | role |
|---|---|
| `chemprop_lite/schema.py` | input/output schemas (pydantic), SMILES well-formedness, response normalisation |
| `chemprop_lite/data.py` | loading, quality gates (nulls, duplicates, schema, minimum rows), audit trail, leakage-free split |
| `chemprop_lite/model.py` | featurisation, ridge ensemble, safetensors serialisation (no pickle) with checksum |
| `chemprop_lite/train.py` | training CLI, release thresholds, model metadata with the dataset hash |
| `chemprop_lite/serving.py` | primary and backup providers, circuit breaker, fallback, health check |
| `chemprop_lite/oversight.py` | human review queue, risk-based paths, tamper-evident audit log |
| `chemprop_lite/monitoring.py` | failure counters, drift (PSI), latency and volume thresholds, alerts |
| `chemprop_lite/api.py` | HTTP API: authentication, rate limiting, input limits, kill switch |

Design decisions are recorded in [docs/adr](docs/adr). The model card is [docs/MODEL_CARD.md](docs/MODEL_CARD.md), the data card is [docs/DATA_CARD.md](docs/DATA_CARD.md), and the governance documents are in [docs/governance](docs/governance).

## Limitations and conditions of use

- Trained on a **synthetic** demonstration set: the numbers are meaningful only as a demo of the pipeline, not of chemistry.
- Valid for small organic molecules within the training domain (SMILES up to 256 characters). Inputs outside the alphabet or with unbalanced brackets are rejected.
- It must not be used as the only basis for safety or toxicity decisions. Those use cases always go to human review.

## Security

See [SECURITY.md](SECURITY.md) for how to report a vulnerability and for the dependency management policy.
