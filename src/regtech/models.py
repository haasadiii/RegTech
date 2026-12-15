"""Typed domain objects used across the engines."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

# Short impact keys used in data files -> methodology dimension names
IMPACT_KEYS = {
    "fin": "financial",
    "ops": "operational",
    "reg": "regulatory",
    "dp": "data_protection",
    "rep": "reputational",
}


@dataclass(frozen=True)
class Framework:
    key: str
    title: str
    category: str
    url: str
    status_on_verification: str = ""
    scope_note: str = ""
    raw: dict = field(default_factory=dict, compare=False, repr=False)


@dataclass
class Requirement:
    id: str
    framework: str
    ref: str
    title: str
    summary: str
    source_url: str
    applicability_status: str          # Applicable | Conditional | Not applicable
    applicability_condition: str
    applicability_rationale: str
    themes: list[str]
    objective: str
    controls: list[str]
    risks: list[str]
    evidence_required: str
    owner: Optional[str] = None
    frequency: Optional[str] = None
    level2: list[str] = field(default_factory=list)
    source_file: str = ""


@dataclass
class Control:
    id: str
    name: str
    description: str
    domain: str
    type: str
    automation: str
    frequency: str
    owner: str
    implementation_status: str
    design_effectiveness: str
    operating_effectiveness: str
    last_test_date: Optional[date]
    test_procedure: str
    test_result_note: str
    key_control: bool = False


@dataclass
class Evidence:
    id: str
    control_id: str
    title: str
    evidence_type: str
    date: Optional[date]
    location: str


@dataclass
class RiskControlLink:
    control_id: str
    relevance: str  # primary | supporting
    # Optional risk-specific effectiveness (0-1) when the control's general
    # rating does not hold for this scenario (e.g. patching cannot cover an
    # out-of-support OS). Must be justified in context_note.
    score_override: Optional[float] = None
    context_note: str = ""


@dataclass
class Risk:
    id: str
    title: str
    category: str
    cause: str
    event: str
    consequence: str
    assets: list[str]
    third_parties: list[str]
    owner: str
    likelihood: int
    likelihood_rationale: str
    impact: dict[str, int]            # full dimension names -> 1..5
    controls: list[RiskControlLink]


@dataclass
class Dataset:
    """Everything loaded from disk for one assessment run."""

    methodology: dict[str, Any]
    frameworks: dict[str, Framework]
    framework_meta: dict[str, Any]
    requirements: list[Requirement]
    controls: dict[str, Control]
    evidence: list[Evidence]
    risks: list[Risk]
    assets: list[dict]
    third_parties: list[dict]
    company: dict[str, Any]
    input_files: list[str] = field(default_factory=list)

    @property
    def as_of(self) -> date:
        return date.fromisoformat(str(self.methodology["assessment_as_of"]))
