# Runbook: data anomaly or integrity issue

**Trigger:** the `validate-data` CI job fails, `train.py` reports an anomalous training loss, or the drift alert fires.

1. **Stop the pipeline.** A failed gate already blocks training. For drift in production, keep serving the current model, and do not retrain on the new data.
2. **Contact** the Data Steward (owner of `data/`) and the ML Platform Lead through the #chemprop-lite-oncall channel.
3. **Inspect** `data/audit.jsonl`: find the step where the row counts changed, and compare the dataset checksum with the one in `models/model.json`.
4. **Roll back to a known good dataset:** `git checkout <last-good-tag> -- data/molecules.csv.dvc && dvc checkout`, then re-run `python -m chemprop_lite.data --validate data/molecules.csv`.
5. **Record** the incident and its cause in the CHANGELOG. Add a regression test if the gate should have caught it earlier.
