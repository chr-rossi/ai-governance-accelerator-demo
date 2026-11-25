# ADR 0001: ridge ensemble instead of a message-passing network

- **Status:** accepted (2025-10-20)
- **Deciders:** ML Platform Lead, Lead Medicinal Chemist

## Context
The original chemprop uses a directed message-passing neural network. For an internal exploration tool we need an uncertainty estimate, a model that a reviewer can inspect, and training that runs in CI.

## Decision
We use a bagged ensemble of 5 ridge regressors on hashed SMILES n-grams.
- The **uncertainty** is the spread of the ensemble.
- The **review threshold** is 0.35 log units of spread. Above it, a human reviews the prediction. This is an initial value, set to send a predictable share of predictions to review, and it will be recalibrated once measured data are available.
- **Release thresholds:** R² of at least 0.30 and RMSE of at most 1.5 (see docs/MODEL_CARD.md).

## Consequences
- Lower accuracy than an MPNN on real data, which we accept for the exploration use case.
- Training energy is negligible, and model files are a few kB and can be safely serialised as safetensors.
