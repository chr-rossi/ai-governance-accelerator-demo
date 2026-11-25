"""Schemas for everything that enters training or leaves the API.

Training rows are validated against MoleculeRecord (types, value ranges, nullability);
every provider's raw output goes through `normalize` so the user always receives the
same PredictionResponse whichever model answered.
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import AI_DISCLOSURE, __version__

MAX_SMILES_LEN = 256          # longer inputs are rejected, never truncated
MAX_BATCH = 100
_SMILES_CHARS = re.compile(r"^[A-Za-z0-9@+\-\[\]()=#$%/\\.:*]+$")


def check_smiles(value: str) -> str:
    """Well-formed input: allowed alphabet, balanced brackets and parentheses."""
    if not _SMILES_CHARS.match(value):
        raise ValueError("SMILES contains characters outside the allowed alphabet")
    for open_, close in ("()", "[]"):
        depth = 0
        for ch in value:
            depth += (ch == open_) - (ch == close)
            if depth < 0:
                raise ValueError("unbalanced brackets in SMILES")
        if depth:
            raise ValueError("unbalanced brackets in SMILES")
    return value


class MoleculeRecord(BaseModel):
    """One training row. Nulls are not allowed in any field."""
    model_config = ConfigDict(extra="forbid")

    smiles: str = Field(min_length=1, max_length=MAX_SMILES_LEN)
    target: float = Field(ge=-15.0, le=5.0, allow_inf_nan=False)   # log solubility (log mol/L)
    source: str = Field(min_length=1, max_length=64)

    @field_validator("smiles")
    @classmethod
    def smiles_well_formed(cls, v: str) -> str:
        return check_smiles(v)


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    smiles: list[str] = Field(min_length=1, max_length=MAX_BATCH)
    use_case: Literal["exploration", "lead_selection", "toxicity_screening"] = "exploration"

    @field_validator("smiles")
    @classmethod
    def each_smiles(cls, values: list[str]) -> list[str]:
        for v in values:
            if not 1 <= len(v) <= MAX_SMILES_LEN:
                raise ValueError(f"each SMILES must be 1..{MAX_SMILES_LEN} characters")
            check_smiles(v)
        return values


class PredictionResponse(BaseModel):
    """What every caller receives, whichever provider produced the number."""
    smiles: str
    prediction: float | None
    uncertainty: float | None = Field(default=None, ge=0)
    status: Literal["released", "pending_review", "fallback", "disabled"]
    provider: str
    model_version: str = __version__
    ai_generated: bool = True
    disclosure: str = AI_DISCLOSURE
    review_id: str | None = None
    message: str | None = None


def normalize(raw: dict, provider: str) -> PredictionResponse:
    """Common normalisation of local and remote provider outputs.

    The remote backup answers {"value": .., "std": ..}, the local ensemble
    {"prediction": .., "uncertainty": ..}: both become one validated schema, and an
    output outside the trained range is refused rather than passed on.
    """
    value = raw.get("prediction", raw.get("value"))
    spread = raw.get("uncertainty", raw.get("std"))
    resp = PredictionResponse.model_validate({
        "smiles": raw["smiles"], "prediction": value, "uncertainty": spread,
        "status": "released", "provider": provider,
    })
    if resp.prediction is not None and not -15.0 <= resp.prediction <= 5.0:
        raise ValueError(f"{provider} returned an out-of-range prediction")
    return resp
