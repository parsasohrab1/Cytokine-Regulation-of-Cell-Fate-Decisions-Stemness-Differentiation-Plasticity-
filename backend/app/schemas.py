import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class DoseIn(BaseModel):
    symbol: str
    dose_ng_ml: float = Field(ge=0, le=10000)
    start_h: float = Field(default=0, ge=0, le=5000)
    duration_h: float = Field(gt=0, le=5000)

    @field_validator("symbol")
    @classmethod
    def clean_symbol(cls, value: str) -> str:
        return value.strip().upper()


class ArmIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    primary: bool = False
    readout_h: float = Field(gt=0, le=5000)
    cytokines: list[DoseIn] = Field(default_factory=list, max_length=8)


class ProtocolIn(BaseModel):
    title: str = Field(default="", max_length=180)
    cell_type: Literal["ESC", "iPSC", "MSC"]
    species: Literal["human", "mouse"]
    arms: list[ArmIn] = Field(min_length=1, max_length=3)
    modality: Literal["scRNA-seq", "bulk RNA-seq", "flow", "unspecified"] = "unspecified"
    hypothesis: str = Field(default="", max_length=4000)
    primary_endpoint: str = Field(default="", max_length=500)
    analysis_plan: str = Field(default="", max_length=4000)
    control_description: str = Field(default="", max_length=1000)


class AssayCreate(ProtocolIn):
    investigator_alias: str = Field(min_length=3, max_length=80)
    institution: str = Field(default="", max_length=160)
    email: str | None = None
    consent: bool

    @field_validator("consent")
    @classmethod
    def must_consent(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("consent is required before an assay can be stored")
        return value

    @field_validator("investigator_alias")
    @classmethod
    def alias_chars(cls, value: str) -> str:
        cleaned = value.strip()
        if not re.match(r"^[\w .\-\u0600-\u06FF]+$", cleaned):
            raise ValueError("alias contains unsupported characters")
        return cleaned

    @field_validator("email")
    @classmethod
    def email_ok(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value.strip()):
            raise ValueError("invalid email")
        return value.strip()


class AssayUpdate(ProtocolIn):
    pass


class ProvenanceIn(BaseModel):
    version: int = Field(ge=1)
    arm_name: str = Field(min_length=1, max_length=80)
    proportions: dict[str, float]
    dataset_ref: str = Field(min_length=3, max_length=200)
    note: str = Field(default="", max_length=1000)

    @field_validator("proportions")
    @classmethod
    def proportions_ok(cls, value: dict[str, float]) -> dict[str, float]:
        if not value:
            raise ValueError("at least one observed proportion is required")
        if any(item < 0 for item in value.values()):
            raise ValueError("proportions cannot be negative")
        if sum(value.values()) <= 0:
            raise ValueError("proportions must sum to more than zero")
        return value


class EraseIn(BaseModel):
    confirm_alias: str = Field(min_length=3, max_length=80)
