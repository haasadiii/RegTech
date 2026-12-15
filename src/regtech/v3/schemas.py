"""Typed, validated input models (pydantic v2).

Every write path (Streamlit form, API request, seed script) goes through one of
these models, so validation rules live in one place. Free text is normalised:
control characters are stripped and lengths are capped. Rendering layers still
escape output (defence in depth against XSS / formula injection).
"""

from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

IMPLEMENTATION = Literal["Implemented", "Partially implemented", "Planned", "Not implemented"]
DESIGN = Literal["Effective", "Partially effective", "Ineffective"]
OPERATING = Literal["Effective", "Effective with exceptions", "Ineffective", "Not tested"]
SAMPLING = Literal[
    "Not applicable (no sample)",
    "Random",
    "Haphazard",
    "Judgemental / risk-based",
    "Full population",
    "Inquiry and inspection only",
]
EVIDENCE_TYPES = Literal[
    "Policy",
    "Standard",
    "Procedure",
    "Board minutes",
    "Report",
    "System report",
    "System export",
    "Configuration export",
    "Test workpaper",
    "Review records",
    "Risk assessment",
    "Contract",
    "Attendance record",
    "Audit report",
    "Register extract",
    "Other",
]
CLASSIFICATION = Literal["Public", "Internal", "Confidential (synthetic)", "Restricted (synthetic)"]
REMEDIATION_STATUS = Literal[
    "In progress", "Ready for retest", "Retest passed", "Retest failed", "Closed", "Risk accepted"
]

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
ID_PATTERNS = {
    "control": re.compile(r"^CTL-[A-Z]{2,4}-\d{2}$"),
    "risk": re.compile(r"^R-\d{2}$"),
    "evidence": re.compile(r"^EVD-\d{3}$"),
    "requirement": re.compile(r"^[A-Z0-9_]+(-[A-Z0-9.]+)+$"),
}
MIN_DATE = date(2020, 1, 1)
MAX_DATE = date(2030, 12, 31)


def clean_text(value: Optional[str], max_len: int = 2000) -> str:
    if value is None:
        return ""
    value = _CTRL.sub("", str(value)).strip()
    return value[:max_len]


def clean_name(value: str) -> str:
    value = clean_text(value, 120)
    if not value:
        raise ValueError("a name is required")
    if not re.fullmatch(r"[\w .,'()&/\-—]+", value):
        raise ValueError("name contains unsupported characters")
    return value


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _check_date(d: date) -> date:
    if not (MIN_DATE <= d <= MAX_DATE):
        raise ValueError(f"date must be between {MIN_DATE} and {MAX_DATE}")
    return d


class ControlTestInput(_Model):
    """A synthetic control test result entered by an assessor (status Draft until reviewed)."""

    control_id: str
    test_date: date
    implementation_status: IMPLEMENTATION
    design_effectiveness: DESIGN
    operating_effectiveness: OPERATING
    procedure: str = Field(min_length=5, max_length=2000)
    population: int = Field(ge=0, le=10_000_000)
    sample_size: int = Field(ge=0, le=100_000)
    sampling_method: SAMPLING
    exceptions: int = Field(ge=0, le=100_000)
    exception_detail: str = ""
    conclusion_note: str = ""
    tester: str
    key_control: Optional[bool] = None

    _v_date = field_validator("test_date")(lambda cls, v: _check_date(v))

    @field_validator("control_id")
    @classmethod
    def _cid(cls, v: str) -> str:
        if not ID_PATTERNS["control"].match(v):
            raise ValueError("invalid control id")
        return v

    @field_validator("tester")
    @classmethod
    def _tester(cls, v: str) -> str:
        return clean_name(v)

    @field_validator("procedure", "exception_detail", "conclusion_note")
    @classmethod
    def _text(cls, v: str) -> str:
        return clean_text(v)

    @model_validator(mode="after")
    def _consistency(self):
        if self.sample_size > self.population and self.sampling_method != "Inquiry and inspection only":
            raise ValueError("sample size cannot exceed the population")
        if self.exceptions > self.sample_size:
            raise ValueError("exceptions cannot exceed the sample size")
        op = self.operating_effectiveness
        if op == "Not tested" and (self.sample_size or self.exceptions):
            raise ValueError("'Not tested' cannot carry a sample or exceptions")
        if (
            op in ("Effective", "Effective with exceptions", "Ineffective")
            and self.sample_size == 0
            and self.sampling_method != "Inquiry and inspection only"
        ):
            raise ValueError("an operating-effectiveness conclusion needs a sample (or 'Inquiry and inspection only')")
        if op == "Effective" and self.exceptions:
            raise ValueError("'Effective' is not allowed when exceptions were found")
        if op == "Effective with exceptions" and not self.exceptions:
            raise ValueError("'Effective with exceptions' requires at least one exception")
        if self.exceptions and not self.exception_detail:
            raise ValueError("describe the exceptions found")
        if self.sampling_method == "Inquiry and inspection only" and op in ("Effective", "Effective with exceptions"):
            # Inquiry alone never evidences operation (ISA 500-style principle applied to this methodology).
            raise ValueError("inquiry and inspection alone cannot conclude that operation is effective")
        return self


class ReviewDecision(_Model):
    decision: Literal["Approve", "Reject"]
    reviewer: str
    comment: str = ""

    @field_validator("reviewer")
    @classmethod
    def _rev(cls, v: str) -> str:
        return clean_name(v)

    @field_validator("comment")
    @classmethod
    def _c(cls, v: str) -> str:
        return clean_text(v, 1000)

    @model_validator(mode="after")
    def _reason(self):
        if self.decision == "Reject" and len(self.comment) < 5:
            raise ValueError("a rejection needs a reviewer comment")
        return self


class EvidenceMetadata(_Model):
    control_id: str
    title: str = Field(min_length=3, max_length=200)
    evidence_type: EVIDENCE_TYPES
    classification: CLASSIFICATION
    owner: str
    evidence_date: date
    requirement_ids: list[str] = Field(default_factory=list, max_length=30)
    supersedes: Optional[str] = None
    description: str = ""
    synthetic_confirmation: Literal[True]

    _v_date = field_validator("evidence_date")(lambda cls, v: _check_date(v))

    @field_validator("control_id")
    @classmethod
    def _cid(cls, v: str) -> str:
        if not ID_PATTERNS["control"].match(v):
            raise ValueError("invalid control id")
        return v

    @field_validator("supersedes")
    @classmethod
    def _sup(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        if not ID_PATTERNS["evidence"].match(v):
            raise ValueError("invalid evidence id")
        return v

    @field_validator("requirement_ids")
    @classmethod
    def _reqs(cls, v: list[str]) -> list[str]:
        for r in v:
            if not ID_PATTERNS["requirement"].match(r):
                raise ValueError(f"invalid requirement id {r!r}")
        return sorted(set(v))

    @field_validator("owner")
    @classmethod
    def _owner(cls, v: str) -> str:
        return clean_name(v)

    @field_validator("title", "description")
    @classmethod
    def _t(cls, v: str) -> str:
        return clean_text(v, 500)


class RiskReassessment(_Model):
    risk_id: str
    likelihood: int = Field(ge=1, le=5)
    impact: dict[Literal["financial", "operational", "regulatory", "data_protection", "reputational"], int]
    rationale: str = Field(min_length=10, max_length=1500)
    assessor: str

    @field_validator("risk_id")
    @classmethod
    def _rid(cls, v: str) -> str:
        if not ID_PATTERNS["risk"].match(v):
            raise ValueError("invalid risk id")
        return v

    @field_validator("impact")
    @classmethod
    def _imp(cls, v: dict) -> dict:
        if len(v) != 5 or any(not (1 <= int(x) <= 5) for x in v.values()):
            raise ValueError("all five impact dimensions must be scored 1-5")
        return {k: int(x) for k, x in v.items()}

    @field_validator("assessor")
    @classmethod
    def _a(cls, v: str) -> str:
        return clean_name(v)

    @field_validator("rationale")
    @classmethod
    def _r(cls, v: str) -> str:
        return clean_text(v, 1500)


class AppetiteOverride(_Model):
    category: str
    appetite: float = Field(ge=1, le=25)
    tolerance: float = Field(ge=1, le=25)
    rationale: str = Field(min_length=10, max_length=1000)
    set_by: str

    @model_validator(mode="after")
    def _order(self):
        if self.appetite > self.tolerance:
            raise ValueError("appetite cannot exceed tolerance")
        self.set_by = clean_name(self.set_by)
        self.rationale = clean_text(self.rationale, 1000)
        return self


class RemediationEventInput(_Model):
    action_id: str = Field(pattern=r"^RA-\d{3}$")
    status: REMEDIATION_STATUS
    event_date: date
    actor: str
    comment: str = ""
    closure_evidence_id: Optional[str] = None
    acceptance_expiry: Optional[date] = None

    _v_date = field_validator("event_date")(lambda cls, v: _check_date(v))

    @field_validator("actor")
    @classmethod
    def _actor(cls, v: str) -> str:
        return clean_name(v)

    @field_validator("comment")
    @classmethod
    def _c(cls, v: str) -> str:
        return clean_text(v, 1500)

    @model_validator(mode="after")
    def _rules(self):
        if self.status == "Ready for retest" and not self.closure_evidence_id:
            raise ValueError("'Ready for retest' requires a closure evidence id from the evidence register")
        if self.status == "Risk accepted":
            if not self.acceptance_expiry:
                raise ValueError("risk acceptance requires an expiry (review) date")
            if self.acceptance_expiry <= self.event_date:
                raise ValueError("acceptance expiry must be after the acceptance date")
            if len(self.comment) < 20:
                raise ValueError("risk acceptance requires a documented rationale (20+ characters)")
        if self.status == "Retest failed" and len(self.comment) < 5:
            raise ValueError("describe why the retest failed")
        return self
