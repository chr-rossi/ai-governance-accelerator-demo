# Model card: chemprop-lite solubility ensemble

## Model details
- **Architecture:** a bagged ensemble of 5 ridge regressors (`alpha = 1.0`) on 512 hashed character 1- to 3-gram features of the SMILES string. The uncertainty is the standard deviation of the members' predictions.
- **Version:** 0.3.0. Every saved model carries its version, seed, dataset checksum and metrics in `models/model.json`.
- **Owner:** ML Platform Lead (see docs/governance/RACI.md).

## Intended use
Ranking candidate molecules by estimated solubility during early **exploration** in the medicinal chemistry lab. Lead selection and toxicity screening are allowed only through the human review path (docs/governance/HUMAN_OVERSIGHT.md).

**Out of scope:** regulatory submissions, safety decisions without experimental confirmation, inorganic compounds, salts and polymers.

## Performance metrics and release thresholds

| metric | minimum to release | 0.3.0 on synthetic test split (9 molecules, seed 0) |
|---|---|---|
| R² | 0.30 | 0.98 |
| RMSE (log mol/L) | at most 1.5 | 0.29 |

The synthetic target is an almost linear function of fragment counts, which is why it is so easy to fit. Expect much lower scores on measured data.

`train.py` refuses to save a model that misses these thresholds (`training.min_r2`, `training.max_rmse`).

## Known limitations
- The features ignore stereochemistry and 3-D structure.
- The uncertainty is the spread of the ensemble, not a calibrated interval. It tends to underestimate the error far from the training domain.
- Trained on synthetic data: the absolute values are not chemically meaningful.

## Explainability
The ridge members are linear: the contribution of each hashed fragment to a prediction is weight × count, and it can be listed for a single prediction.

## Retraining, versioning and rollback
- The model is retrained when the dataset version changes, when drift is detected (PSI > 0.2), or every 6 months.
- Every model is versioned (DVC output with md5, `model_version`, dataset checksum). The previous version stays deployed as the backup endpoint.
- **Rollback criteria:** the health check is degraded for more than 15 minutes, the live R² falls below 0.30 on the weekly control set, or the human rejection rate rises above 30%. The rollback steps are in docs/runbooks/MODEL_FAILURE.md.
- A new model version goes to production only after the Model Owner approves it. The model is never updated automatically from user interactions.

## Environmental impact
Training takes under a second on a CPU, and inference is a matrix product. A smaller model was the first design choice (docs/adr/0001-ensemble-instead-of-mpnn.md).
