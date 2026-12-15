"""Orchestrates one end-to-end assessment run."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .controls import ControlAssessment, assess_controls
from .loaders import load_dataset
from .mapping import (
    RequirementAssessment,
    assess_requirements,
    control_coverage,
    framework_summary,
    gap_register,
    requirement_overlaps,
    theme_matrix,
)
from .models import Dataset
from .risk import OUTSIDE, WITHIN, RiskAssessment, assess_risks, credit_sweep, heat_map, testing_priorities
from .remediation import Action, apply_updates, build_actions, load_plans, load_updates, reconcile
from .tprm import due_diligence, rfi_bank, rfp_evaluation, tier_third_parties
from .validation import Issue, has_errors, validate
from .verification import interpretation_register, load_verification, reference_register, validate_verification


class ValidationFailed(RuntimeError):
    def __init__(self, issues: list[Issue]):
        self.issues = issues
        errors = [i for i in issues if i.level == "ERROR"]
        super().__init__(f"{len(errors)} data validation error(s): " + "; ".join(i.message for i in errors[:5]))


@dataclass
class AssessmentResult:
    dataset: Dataset
    issues: list[Issue]
    controls: dict[str, ControlAssessment]
    requirements: list[RequirementAssessment]
    risks: list[RiskAssessment]
    theme_matrix: list[dict]
    overlaps: list[dict]
    coverage: list[dict]
    gaps: list[dict]
    framework_summary: list[dict]
    sensitivity: list[dict]
    testing_priorities: list[dict]
    actions: list[Action]
    remediation_reconciliation: dict
    third_party_tiers: list[dict]
    due_diligence: list[dict]
    rfi: list[dict]
    rfp: dict
    reference_register: list[dict]
    interpretations: list[dict]
    root: Path

    # ------------------------------------------------------------ KPIs
    def kpis(self) -> dict:
        applicable = [r for r in self.requirements if r.status_class != "na"]
        legal = [
            r for r in applicable if r.category in ("legal_requirement", "level2_binding", "supervisory_requirement")
        ]
        dora = [r for r in applicable if r.req.framework == "DORA"]
        risks = self.risks
        cs = self.controls.values()
        pct = lambda part, whole: round(100 * part / whole, 1) if whole else None  # noqa: E731
        return {
            "requirements_total": len(self.requirements),
            "requirements_applicable": len(applicable),
            "requirements_met": sum(1 for r in applicable if r.status_class == "met"),
            "requirements_partial": sum(1 for r in applicable if r.status_class == "partial"),
            "requirements_not_met": sum(1 for r in applicable if r.status_class == "not_met"),
            "requirements_unable": sum(1 for r in applicable if r.status_class == "unable"),
            "requirements_gate_limited": sum(1 for r in applicable if r.gates),
            "legal_met_pct": pct(sum(1 for r in legal if r.status_class == "met"), len(legal)),
            "dora_met_pct": pct(sum(1 for r in dora if r.status_class == "met"), len(dora)),
            "controls_total": len(self.controls),
            "controls_key": sum(1 for c in cs if c.key_control),
            "controls_key_failed": sum(1 for c in cs if c.key_control_failed),
            "controls_effective": sum(1 for c in cs if c.assessed_effectiveness == "Effective"),
            "controls_not_demonstrated": sum(1 for c in cs if not c.tested),
            "controls_untested": sum(1 for c in cs if not c.tested),
            "controls_evidence_insufficient": sum(1 for c in cs if not c.evidence_sufficient),
            "controls_mean_maturity": round(sum(c.maturity_level for c in cs) / len(self.controls), 2),
            "risks_total": len(risks),
            "residual_basis": self.dataset.methodology["residual_basis"],
            "risks_inherent_by_rating": dict(Counter(r.inherent_rating for r in risks)),
            "risks_residual_by_rating": dict(Counter(r.residual_rating for r in risks)),
            "risks_within_appetite": sum(1 for r in risks if r.appetite_status == WITHIN),
            "risks_outside_tolerance": sum(1 for r in risks if r.appetite_status == OUTSIDE),
            "risks_above_appetite": sum(1 for r in risks if r.appetite_status != WITHIN),
            "risks_above_appetite_if_asserted": sum(1 for r in risks if r.status_by_basis["asserted"] != WITHIN),
            "risks_breach_due_to_untested": sum(1 for r in risks if r.breach_due_to_untested),
            "avg_inherent": round(sum(r.inherent_score for r in risks) / len(risks), 2),
            "avg_residual": round(sum(r.residual_score for r in risks) / len(risks), 2),
            "avg_residual_asserted": round(sum(r.residual_by_basis["asserted"] for r in risks) / len(risks), 2),
            "remediation_actions": len(self.actions),
            "remediation_p1": sum(1 for a in self.actions if a.priority == "P1"),
            "remediation_open": sum(1 for a in self.actions if a.status not in ("Closed", "Risk accepted")),
            "gaps_without_action": len(self.remediation_reconciliation["uncovered"]),
            "third_parties_tier1": sum(1 for t in self.third_party_tiers if t["Tier"] == "Tier 1"),
            "third_parties_high_concern": sum(1 for t in self.third_party_tiers if t["Overall concern"] == "High"),
            "references_verified_official": sum(
                1 for r in self.reference_register if r["Verification status"] == "verified_official"
            ),
            "references_pending": sum(
                1 for r in self.reference_register if r["Verification status"] == "pending_paragraph"
            ),
            "interpretations_unresolved": sum(
                1 for i in self.interpretations if i["Status"].startswith(("Unresolved", "Assumption"))
            ),
            "gaps_total": len(self.gaps),
            "gaps_high": sum(1 for g in self.gaps if g["Severity"] == "High"),
            "overlap_pairs": len(self.overlaps),
            "validation_errors": sum(1 for i in self.issues if i.level == "ERROR"),
            "validation_warnings": sum(1 for i in self.issues if i.level == "WARNING"),
        }

    def heat_maps(self) -> dict:
        return {"inherent": heat_map(self.risks, residual=False), "residual": heat_map(self.risks, residual=True)}


def run_assessment(root: Path, config_path: Optional[Path] = None, strict: bool = True) -> AssessmentResult:
    return assess_dataset(load_dataset(Path(root), config_path), strict=strict, root=Path(root))


def assess_dataset(
    ds: Dataset, strict: bool = True, root: Optional[Path] = None, remediation_updates: Optional[list] = None
) -> AssessmentResult:
    """Run every engine on an already-loaded dataset (used by tests and what-if analysis)."""
    root = Path(root) if root else Path(__file__).resolve().parents[2]
    issues = validate(ds)
    ver = load_verification(root)
    issues += [Issue("ERROR", "VERIFICATION_REF", p) for p in validate_verification(ds, ver)]
    if strict and has_errors(issues):
        raise ValidationFailed(issues)
    cas = assess_controls(ds)
    ras = assess_requirements(ds, cas)
    risks = assess_risks(ds, cas)
    gaps = gap_register(ds, ras, cas)
    actions = build_actions(ds, cas, ras, risks, gaps, load_plans(root))
    apply_updates(actions, load_updates(root) if remediation_updates is None else remediation_updates)
    return AssessmentResult(
        dataset=ds,
        issues=issues,
        controls=cas,
        requirements=ras,
        risks=risks,
        theme_matrix=theme_matrix(ds),
        overlaps=requirement_overlaps(ds),
        coverage=control_coverage(ds, cas),
        gaps=gaps,
        framework_summary=framework_summary(ds, ras),
        sensitivity=credit_sweep(ds, cas),
        testing_priorities=testing_priorities(ds, cas),
        actions=actions,
        remediation_reconciliation=reconcile(gaps, actions),
        third_party_tiers=tier_third_parties(ds),
        due_diligence=due_diligence(ds, root),
        rfi=rfi_bank(root),
        rfp=rfp_evaluation(root),
        reference_register=reference_register(ds, ver),
        interpretations=interpretation_register(ver),
        root=root,
    )
