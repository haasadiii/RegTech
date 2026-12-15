"""Baseline reproduction, dynamic recalculation, conclusion gates and assessment-date rules."""

from datetime import date

import pytest

from regtech.engine import run_assessment
from regtech.v3.schemas import ControlTestInput, ReviewDecision, RiskReassessment, AppetiteOverride
from regtech.v3.service import ServiceError, control_state

KEYS = [
    "requirements_total",
    "requirements_met",
    "requirements_partial",
    "requirements_not_met",
    "requirements_unable",
    "requirements_gate_limited",
    "controls_key_failed",
    "controls_untested",
    "controls_evidence_insufficient",
    "risks_above_appetite",
    "risks_above_appetite_if_asserted",
    "remediation_actions",
    "remediation_p1",
    "avg_residual",
]


def test_empty_workspace_reproduces_v2_baseline(pf, root):
    v2 = run_assessment(root).kpis()
    v3 = pf.snapshot().result.kpis()
    assert {k: v3[k] for k in KEYS} == {k: v2[k] for k in KEYS}
    assert (v2["requirements_total"], v2["requirements_met"], v2["requirements_unable"], v2["controls_key_failed"]) == (
        113,
        44,
        8,
        3,
    )
    assert v2["risks_above_appetite"] == 10 and v2["remediation_actions"] == 34 and v2["remediation_p1"] == 13


def _test(**kw):
    base = dict(
        control_id="CTL-IAM-03",
        test_date=date(2026, 12, 10),
        implementation_status="Implemented",
        design_effectiveness="Effective",
        operating_effectiveness="Effective",
        procedure="Re-performed privileged access extraction",
        population=40,
        sample_size=40,
        sampling_method="Full population",
        exceptions=0,
        tester="Tester A",
    )
    base.update(kw)
    return ControlTestInput(**base)


def test_draft_test_never_changes_official_result_until_independently_approved(pf):
    before = pf.snapshot().result.kpis()["controls_key_failed"]
    tid = pf.svc.submit_control_test(_test())
    assert pf.snapshot().result.kpis()["controls_key_failed"] == before  # draft: official unchanged
    assert pf.snapshot(include_drafts=True).result.kpis()["controls_key_failed"] == before - 1  # preview only
    with pytest.raises(ServiceError, match="independent"):
        pf.svc.review_control_test(tid, ReviewDecision(decision="Approve", reviewer="Tester A"))
    pf.svc.review_control_test(tid, ReviewDecision(decision="Approve", reviewer="Reviewer B"))
    res = pf.snapshot().result
    assert res.kpis()["controls_key_failed"] == before - 1
    assert control_state(res.controls["CTL-IAM-03"]) in ("Effective", "Insufficient evidence")
    with pytest.raises(ServiceError, match="already"):
        pf.svc.review_control_test(tid, ReviewDecision(decision="Approve", reviewer="Reviewer C"))


def test_failed_key_control_forces_not_met_regardless_of_average(pf):
    tid = pf.svc.submit_control_test(
        _test(
            control_id="CTL-GOV-01",
            operating_effectiveness="Ineffective",
            exceptions=5,
            exception_detail="Board review not evidenced in 5 of 40 samples",
        )
    )
    pf.svc.review_control_test(tid, ReviewDecision(decision="Approve", reviewer="Reviewer B"))
    res = pf.snapshot().result
    assert res.controls["CTL-GOV-01"].key_control_failed
    served = [r for r in res.requirements if "CTL-GOV-01" in r.req.controls and r.status_class != "na"]
    assert served and all(r.status_class == "not_met" for r in served)
    assert all("CRITICAL_CONTROL" in r.gates for r in served)


def test_rejected_review_requires_comment_and_has_no_effect(pf):
    tid = pf.svc.submit_control_test(_test())
    with pytest.raises(ValueError):
        ReviewDecision(decision="Reject", reviewer="Reviewer B", comment="")
    pf.svc.review_control_test(
        tid, ReviewDecision(decision="Reject", reviewer="Reviewer B", comment="Sample not reperformed")
    )
    assert pf.snapshot().result.kpis()["controls_key_failed"] == 3


@pytest.mark.parametrize(
    "kw,msg",
    [
        (dict(sample_size=50), "exceed the population"),
        (dict(exceptions=2, exception_detail="x"), "not allowed when exceptions"),
        (dict(operating_effectiveness="Effective with exceptions"), "at least one exception"),
        (dict(sampling_method="Inquiry and inspection only", sample_size=0), "inquiry"),
        (dict(operating_effectiveness="Not tested"), "cannot carry a sample"),
        (dict(exceptions=1, operating_effectiveness="Ineffective"), "describe the exceptions"),
        (dict(test_date=date(2031, 1, 1)), "2030"),
        (dict(control_id="CTL-IAM-03'; DROP TABLE x;--"), "invalid control id"),
    ],
)
def test_control_test_input_validation(kw, msg):
    with pytest.raises(ValueError, match=msg):
        _test(**kw)


def test_policy_existence_never_implies_operating_effectiveness(pf):
    """Controls with no current test are never 'Effective', whatever their design or documentation."""
    res = pf.snapshot().result
    for ca in res.controls.values():
        if not ca.tested:
            assert control_state(ca) != "Effective"


def test_rolling_assessment_date_ages_evidence_and_is_bounded(pf):
    met0 = pf.snapshot().result.kpis()["requirements_met"]
    with pytest.raises(ServiceError):
        pf.svc.set_assessment_date(date(2026, 1, 1), "Admin")  # before the assessment of record
    with pytest.raises(ServiceError):
        pf.svc.set_assessment_date(date(2030, 1, 1), "Admin")  # beyond the +730-day bound
    pf.svc.set_assessment_date(date(2027, 3, 31), "Admin")
    k = pf.snapshot().result.kpis()
    assert k["requirements_met"] < met0  # stale evidence and tests caught by the gates
    assert k["controls_evidence_insufficient"] > 14


def test_input_dated_after_assessment_date_rejected(pf):
    with pytest.raises(ServiceError, match="after the current assessment date"):
        pf.svc.submit_control_test(_test(test_date=date(2027, 2, 1)))


def test_risk_reassessment_and_appetite(pf):
    rid = pf.svc.submit_risk_reassessment(
        RiskReassessment(
            risk_id="R-10",
            likelihood=2,
            impact={"financial": 2, "operational": 1, "regulatory": 3, "data_protection": 3, "reputational": 3},
            rationale="DLP rolled out firm-wide",
            assessor="Analyst A",
        )
    )
    assert next(r for r in pf.snapshot().result.risks if r.risk.id == "R-10").likelihood == 4  # draft: no effect
    pf.svc.review_risk_reassessment(rid, ReviewDecision(decision="Approve", reviewer="CRO"))
    assert next(r for r in pf.snapshot().result.risks if r.risk.id == "R-10").likelihood == 2
    with pytest.raises(ValueError):
        AppetiteOverride(
            category="Cybersecurity", appetite=10, tolerance=8, rationale="Risk Committee minute 12", set_by="RC"
        )
    pf.svc.set_appetite(
        AppetiteOverride(
            category="AI governance",
            appetite=10,
            tolerance=12,
            rationale="Risk Committee minute 2027-01",
            set_by="RC Chair",
        )
    )
    ra = next(r for r in pf.snapshot().result.risks if r.risk.id == "R-10")
    assert (ra.appetite, ra.tolerance) == (10, 12)


def test_snapshot_is_cached_per_revision(pf):
    a = pf.snapshot()
    assert pf.snapshot() is a
    pf.svc.submit_control_test(_test())
    assert pf.snapshot() is not a
