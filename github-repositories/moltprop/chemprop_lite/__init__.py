"""chemprop-lite: molecular property prediction with uncertainty and human review.

A deliberately small re-implementation of the ideas of chemprop: SMILES in, a property
out, with an ensemble whose spread is the uncertainty shown to the user. Predictions
that are uncertain or used for high-impact decisions go to a human reviewer first
(see chemprop_lite.oversight and docs/governance/HUMAN_OVERSIGHT.md).
"""

__version__ = "0.3.0"

AI_DISCLOSURE = (
    "This value was produced by an AI model (chemprop-lite). It is an estimate with an "
    "uncertainty, not a measurement: confirm it experimentally before relying on it."
)
