"""V2 conclusion gates: missing/outdated evidence, critical controls, untested controls, conditional applicability."""

from datetime import timedelta

import pytest

from regtech.engine import assess_dataset
from regtech.validation import validate


def _ra(res, rid):
    return next(r for r in res.requirements if r.req.id == rid)


# ------------------------------------------------------------------ reviewer findings (regression)

@pytest.mark.parametrize("rid", ["DORA-09-4D", "GDPR-32", "ISO-A.8.24"])
def test_reviewer_cases_no_longer_compliant(result, rid):
    ra = _ra(result, rid)
    assert ra.status_class != "met", (rid, ra.compliance_status)
    assert {"EVIDENCE_CAP", "NO_ASSURANCE"} & set(ra.gates)
    assert any(g.startswith("EVD-019") for g in ra.evidence_gaps)


def test_refreshing_evd019_is_the_only_thing_blocking_dora_09_4d(ds):
    next(e for e in ds.evidence if e.id == "EVD-019").date = ds.as_of - timedelta(days=10)
    ra = _ra(assess_dataset(ds), "DORA-09-4D")
    assert ra.compliance_status == "Compliant" and not ra.gates


# ------------------------------------------------------------------ invariants

def test_no_met_conclusion_masks_a_weakness(result):
    for ra in result.requirements:
        if ra.status_class != "met":
            continue
        for cid in ra.req.controls:
            ca = result.controls[cid]
            assert ca.evidence_sufficient, (ra.req.id, cid, "evidence")
            assert ca.tested, (ra.req.id, cid, "untested")
            assert not ca.key_control_failed, (ra.req.id, cid, "key control")
            assert not ca.deficient, (ra.req.id, cid, "deficient")


# ------------------------------------------------------------------ missing / outdated evidence

def test_missing_evidence_only_control_gives_unable_to_conclude(ds):
    # GV.OC-03 maps only to CTL-GOV-05, which has a single evidence item
    next(e for e in ds.evidence if e.id == "EVD-008").date = None
    ra = _ra(assess_dataset(ds), "GV.OC-03")
    assert ra.status_class == "unable" and ra.gates == ["NO_ASSURANCE"]
    assert ra.evidence_sufficiency == "Insufficient"


def test_missing_evidence_on_one_of_two_controls_caps_at_partial(ds):
    # DORA-06-1 maps to CTL-GOV-01 and CTL-SEC-01 (both tested Effective, evidence current)
    assert _ra(assess_dataset(ds), "DORA-06-1").compliance_status == "Compliant"
    next(e for e in ds.evidence if e.id == "EVD-018").date = None
    ra = _ra(assess_dataset(ds), "DORA-06-1")
    assert ra.compliance_status == "Partially compliant" and "EVIDENCE_CAP" in ra.gates


def test_outdated_evidence_caps_at_partial(ds):
    for eid in ("EVD-001", "EVD-002"):
        next(e for e in ds.evidence if e.id == eid).date = ds.as_of - timedelta(days=500)
    ra = _ra(assess_dataset(ds), "DORA-06-1")
    assert ra.compliance_status == "Partially compliant" and ra.gates == ["EVIDENCE_CAP"]
    assert any("outdated" in g for g in ra.evidence_gaps)


# ------------------------------------------------------------------ critical (key) control failures

def test_failed_key_control_forces_non_compliant(ds):
    c = ds.controls["CTL-IAM-02"]          # key control; DORA-09-4D also maps CTL-SEC-02 (score 1.0)
    c.operating_effectiveness = "Ineffective"
    ra = _ra(assess_dataset(ds), "DORA-09-4D")
    assert ra.compliance_status == "Non-compliant" and ra.gates == ["CRITICAL_CONTROL"]
    assert ra.compliance_score == pytest.approx(0.5)  # the average alone would have said "Partially compliant"


def test_failed_non_key_control_does_not_trigger_critical_gate(ds):
    ds.controls["CTL-SEC-01"].operating_effectiveness = "Ineffective"   # non-key
    ra = _ra(assess_dataset(ds), "GDPR-24")
    assert "CRITICAL_CONTROL" not in ra.gates
    assert ra.status_class in ("partial", "not_met")


def test_shipped_key_control_failures(result):
    failed = {cid for cid, ca in result.controls.items() if ca.key_control_failed}
    assert failed == {"CTL-IAM-03", "CTL-TPR-03", "CTL-TPR-05"}
    for rid in ("DORA-09-4C", "DORA-29", "DORA-30", "ISO-A.8.2"):
        assert "CRITICAL_CONTROL" in _ra(result, rid).gates


# ------------------------------------------------------------------ untested operating effectiveness

def test_untested_only_control_gives_unable_to_conclude(result):
    ra = _ra(result, "DORA-19")
    assert ra.compliance_status == "Unable to conclude" and ra.testing_gap


def test_testing_and_evidencing_inc02_allows_a_conclusion(ds):
    c = ds.controls["CTL-INC-02"]
    c.operating_effectiveness, c.last_test_date = "Effective", ds.as_of - timedelta(days=5)
    for e in ds.evidence:
        if e.control_id == "CTL-INC-02":
            e.date = ds.as_of - timedelta(days=5)
    assert _ra(assess_dataset(ds), "DORA-19").compliance_status == "Compliant"


def test_untested_control_caps_otherwise_met_requirement(ds):
    # Give DORA-06-1's CTL-SEC-01 no test: other control fully effective -> capped
    c = ds.controls["CTL-SEC-01"]
    c.operating_effectiveness, c.last_test_date = "Not tested", None
    ra = _ra(assess_dataset(ds), "DORA-06-1")
    assert ra.status_class in ("partial", "not_met")
    assert ra.status_class != "met"


def test_stale_test_is_not_demonstrated(ds):
    ds.controls["CTL-GOV-05"].last_test_date = ds.as_of - timedelta(days=800)
    res = assess_dataset(ds)
    ca = res.controls["CTL-GOV-05"]
    assert ca.operating_basis == "Stale test" and ca.assessed_effectiveness == "Not demonstrated"
    assert ca.scores["demonstrated"] == 0 and ca.scores["asserted"] == 1.0


# ------------------------------------------------------------------ gate configuration

def test_disabling_evidence_cap_restores_score_only_result(ds):
    ds.methodology["compliance"]["gates"]["evidence_cap"] = False
    assert _ra(assess_dataset(ds), "DORA-09-4D").compliance_status == "Compliant"


# ------------------------------------------------------------------ conditional applicability

@pytest.mark.parametrize("rid", ["AIA-26", "AIA-50", "GDPR-22"])
def test_conditional_requirements_are_assessed_with_rationale(result, rid):
    ra = _ra(result, rid)
    assert ra.req.applicability_status == "Conditional"
    assert ra.status_class != "na" and ra.compliance_score is not None
    assert "Conditional applicability:" in ra.rationale


def test_conditional_to_not_applicable_switch(ds):
    r = next(r for r in ds.requirements if r.id == "AIA-26")
    r.applicability_status = "Not applicable"
    ra = _ra(assess_dataset(ds), "AIA-26")
    assert ra.status_class == "na" and ra.compliance_score is None and not ra.gates


def test_conditional_requires_rationale(ds):
    next(r for r in ds.requirements if r.id == "GDPR-22").applicability_rationale = ""
    assert any(i.code == "MISSING_RATIONALE" for i in validate(ds))


# ------------------------------------------------------------------ separated dimensions

def test_dimensions_are_independent(result):
    iam03, sec02, inc02 = (result.controls[c] for c in ("CTL-IAM-03", "CTL-SEC-02", "CTL-INC-02"))
    assert iam03.evidence_sufficiency == "Sufficient" and iam03.assessed_effectiveness == "Ineffective"
    assert sec02.assessed_effectiveness == "Effective" and sec02.evidence_sufficiency != "Sufficient"
    assert inc02.maturity_level == 3 and inc02.assessed_effectiveness == "Not demonstrated"


def test_maturity_rubric(result):
    assert result.controls["CTL-TPR-05"].maturity_level == 1          # planned
    assert result.controls["CTL-IAM-02"].maturity_level == 5          # automated, demonstrated, evidenced
    assert result.controls["CTL-GOV-01"].maturity_level == 4          # manual, demonstrated, evidenced
    assert result.controls["CTL-SEC-02"].maturity_level == 3          # evidence not current -> not "managed"
