"""Control assessment engine (V2).

V2 keeps four dimensions of a control apart, because conflating them was the
root cause of the V1 finding (an outdated evidence item did not stop a
"Compliant" conclusion):

1. **Maturity** (0-5): how established the control is (derived rubric).
2. **Assessed effectiveness**: what testing has *demonstrated*; untested
   controls are "Not demonstrated" unless a design/implementation deficiency
   is already evident.
3. **Evidence sufficiency**: whether every required evidence item is current.
4. Three **effectiveness scores**: demonstrated, prudent (V1 behaviour) and
   asserted (management assertion), used for residual-risk sensitivity.

Requirement-level conclusions are formed in :mod:`regtech.mapping`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from .models import Control, Dataset, Evidence

AVAILABLE, OUTDATED, MISSING = "Available", "Outdated", "Missing"
SUFFICIENT = "Sufficient"
INSUFF_OUTDATED = "Insufficient — outdated"
INSUFF_MISSING = "Insufficient — missing"
NO_EVIDENCE = "No evidence registered"

DEMONSTRATED, STALE, NOT_TESTED = "Demonstrated", "Stale test", "Not tested"
NOT_DEMONSTRATED = "Not demonstrated"
BASES = ("demonstrated", "prudent", "asserted")
DEFICIENT_RATINGS = {"Partially effective", "Weak", "Ineffective"}
FAILED_RATINGS = {"Weak", "Ineffective"}


@dataclass
class EvidenceStatus:
    evidence: Evidence
    status: str
    age_months: Optional[float]
    validity_months: int


@dataclass
class ControlAssessment:
    control: Control
    implementation_factor: float
    design_factor: float
    operating_factor: Optional[float]      # None when not tested
    operating_basis: str                    # Demonstrated | Stale test | Not tested
    scores: dict                            # basis -> 0..1
    assessed_effectiveness: str
    maturity_level: int
    maturity_label: str
    evidence_sufficiency: str
    evidence: list[EvidenceStatus] = field(default_factory=list)

    # ---- convenience views -------------------------------------------------
    @property
    def key_control(self) -> bool:
        return self.control.key_control

    @property
    def score(self) -> float:
        """Demonstrated score (V2 default basis)."""
        return self.scores["demonstrated"]

    @property
    def rating(self) -> str:
        return self.assessed_effectiveness

    @property
    def tested(self) -> bool:
        return self.operating_basis == DEMONSTRATED

    @property
    def deficient(self) -> bool:
        return self.assessed_effectiveness in DEFICIENT_RATINGS

    @property
    def key_control_failed(self) -> bool:
        return self.key_control and self.assessed_effectiveness in FAILED_RATINGS

    @property
    def evidence_sufficient(self) -> bool:
        return self.evidence_sufficiency == SUFFICIENT

    @property
    def evidence_summary(self) -> str:  # V1-compatible label
        statuses = {e.status for e in self.evidence}
        if not statuses:
            return "none"
        if statuses == {AVAILABLE}:
            return "all_available"
        if statuses == {MISSING}:
            return "all_missing"
        return "some_outdated_or_missing"


def months_between(earlier: date, later: date) -> float:
    return round((later - earlier).days / 30.4375, 1)


def evidence_status(ev: Evidence, control: Optional[Control], methodology: dict, as_of: date) -> EvidenceStatus:
    comp = methodology["compliance"]
    validity = comp["frequency_validity_months"].get(
        control.frequency if control else "", comp["default_evidence_validity_months"]
    )
    if ev.date is None:
        return EvidenceStatus(ev, MISSING, None, validity)
    age = months_between(ev.date, as_of)
    return EvidenceStatus(ev, OUTDATED if age > validity else AVAILABLE, age, validity)


def evidence_sufficiency(items: list[EvidenceStatus]) -> str:
    """All registered evidence items are required for the control's assertion."""
    if not items:
        return NO_EVIDENCE
    statuses = {e.status for e in items}
    if MISSING in statuses:
        return INSUFF_MISSING
    if OUTDATED in statuses:
        return INSUFF_OUTDATED
    return SUFFICIENT


def rate_score(score: float, methodology: dict) -> str:
    for t in methodology["control_effectiveness"]["rating_thresholds"]:
        if score >= t["min_score"]:
            return t["rating"]
    return methodology["control_effectiveness"]["rating_thresholds"][-1]["rating"]


def operating_basis(control: Control, methodology: dict, as_of: date) -> str:
    if control.operating_effectiveness == "Not tested" or control.last_test_date is None:
        return NOT_TESTED
    validity = methodology["control_effectiveness"]["test_validity_months"]
    return STALE if months_between(control.last_test_date, as_of) > validity else DEMONSTRATED


def maturity_level(control: Control, basis: str, ev_sufficiency: str) -> int:
    """Derived maturity rubric (documented in docs/methodology.md 2.3)."""
    impl, design, op = control.implementation_status, control.design_effectiveness, control.operating_effectiveness
    if impl == "Not implemented" or (impl == "Planned" and design == "Ineffective"):
        return 0
    if impl == "Planned":
        return 1
    level = 3 if (impl == "Implemented" and design == "Effective") else 2
    if design == "Ineffective":
        level = 1
    if (
        level == 3
        and basis == DEMONSTRATED
        and op in ("Effective", "Effective with exceptions")
        and ev_sufficiency == SUFFICIENT
    ):
        level = 4
        if control.automation == "Automated" and op == "Effective":
            level = 5
    return level


def assess_control(control: Control, methodology: dict, evidence: list[EvidenceStatus], as_of: date) -> ControlAssessment:
    ce = methodology["control_effectiveness"]
    impl = ce["implementation_factor"][control.implementation_status]
    des = ce["design_factor"][control.design_effectiveness]
    basis = operating_basis(control, methodology, as_of)
    tested_factor = None if basis == NOT_TESTED else ce["operating_factor"][control.operating_effectiveness]
    credit = ce["untested_credit"]

    scores = {}
    for b in BASES:
        if basis == DEMONSTRATED:
            op = tested_factor
        elif basis == STALE and b == "asserted":
            op = tested_factor               # the last (stale) result is the assertion
        else:
            op = credit[b]
        scores[b] = round(impl * des * op, 4)

    if basis == DEMONSTRATED:
        assessed = rate_score(scores["demonstrated"], methodology)
    else:
        # Without a current test, effectiveness is not demonstrated - unless a
        # design or implementation deficiency is already evident.
        assessed = rate_score(scores["asserted"], methodology)
        if assessed == "Effective":
            assessed = NOT_DEMONSTRATED

    suff = evidence_sufficiency(evidence)
    level = maturity_level(control, basis, suff)
    return ControlAssessment(
        control=control,
        implementation_factor=impl,
        design_factor=des,
        operating_factor=tested_factor,
        operating_basis=basis,
        scores=scores,
        assessed_effectiveness=assessed,
        maturity_level=level,
        maturity_label=methodology["maturity_levels"][level],
        evidence_sufficiency=suff,
        evidence=evidence,
    )


def assess_controls(ds: Dataset) -> dict[str, ControlAssessment]:
    by_control: dict[str, list[EvidenceStatus]] = {}
    for ev in ds.evidence:
        ctrl = ds.controls.get(ev.control_id)
        by_control.setdefault(ev.control_id, []).append(evidence_status(ev, ctrl, ds.methodology, ds.as_of))
    return {
        cid: assess_control(c, ds.methodology, by_control.get(cid, []), ds.as_of)
        for cid, c in ds.controls.items()
        if "#dup" not in cid
    }
