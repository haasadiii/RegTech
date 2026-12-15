"""Tests for control effectiveness, evidence freshness and the mapping engine."""

from datetime import timedelta

import pytest

from regtech.controls import AVAILABLE, MISSING, OUTDATED, evidence_status
from regtech.engine import assess_dataset
from regtech.mapping import LEGAL_CATEGORIES, MAPPING_BASIS


def test_control_scores_by_basis(result, base_ds):
    f = base_ds.methodology["control_effectiveness"]
    for ca in result.controls.values():
        c = ca.control
        base = f["implementation_factor"][c.implementation_status] * f["design_factor"][c.design_effectiveness]
        if ca.tested:
            op = f["operating_factor"][c.operating_effectiveness]
            assert ca.scores["demonstrated"] == pytest.approx(base * op)
            assert ca.scores["demonstrated"] == ca.scores["prudent"] == ca.scores["asserted"]
        else:
            assert ca.scores["demonstrated"] == pytest.approx(base * f["untested_credit"]["demonstrated"])
            assert ca.scores["prudent"] == pytest.approx(base * f["untested_credit"]["prudent"])
            assert ca.scores["asserted"] == pytest.approx(base * f["untested_credit"]["asserted"])


def test_planned_control_scores_zero(result):
    assert result.controls["CTL-TPR-05"].scores == {"demonstrated": 0, "prudent": 0, "asserted": 0}
    assert result.controls["CTL-TPR-05"].assessed_effectiveness == "Ineffective"


def test_untested_control_is_not_demonstrated(ds):
    from regtech.controls import assess_control

    c = ds.controls["CTL-IAM-02"]
    c.operating_effectiveness, c.last_test_date = "Not tested", None
    ca = assess_control(c, ds.methodology, [], ds.as_of)
    assert ca.assessed_effectiveness == "Not demonstrated"
    assert (ca.scores["demonstrated"], ca.scores["prudent"], ca.scores["asserted"]) == (0, 0.5, 1.0)


def test_evidence_status_derivation(ds):
    ev = next(e for e in ds.evidence if e.control_id == "CTL-GOV-01")
    ctrl = ds.controls["CTL-GOV-01"]  # Annual -> 13 months validity
    ev.date = ds.as_of - timedelta(days=30)
    assert evidence_status(ev, ctrl, ds.methodology, ds.as_of).status == AVAILABLE
    ev.date = ds.as_of - timedelta(days=500)
    assert evidence_status(ev, ctrl, ds.methodology, ds.as_of).status == OUTDATED
    ev.date = None
    assert evidence_status(ev, ctrl, ds.methodology, ds.as_of).status == MISSING


def test_not_applicable_requirements(result):
    na = {ra.req.id: ra for ra in result.requirements if ra.status_class == "na"}
    assert {"DORA-26", "CSSF-20-750"} <= set(na)
    for ra in na.values():
        assert ra.compliance_score is None and ra.compliance_status == "Not applicable"
        assert ra.req.applicability_rationale


def test_status_labels_follow_source_category(result):
    for ra in result.requirements:
        if ra.status_class == "na":
            continue
        legal = ra.category in LEGAL_CATEGORIES
        allowed = (
            {"Compliant", "Partially compliant", "Non-compliant"}
            if legal
            else {"Aligned", "Partially aligned", "Not aligned"}
        ) | {"Unable to conclude"}
        assert ra.compliance_status in allowed, ra.req.id


def test_gates_explain_every_departure_from_score(result, base_ds):
    t = base_ds.methodology["compliance"]["thresholds"]
    for ra in result.requirements:
        if ra.compliance_score is None:
            continue
        baseline = (
            "met"
            if ra.compliance_score >= t["fully_met"]
            else "partial"
            if ra.compliance_score >= t["partially_met"]
            else "not_met"
        )
        if not ra.gates:
            assert ra.status_class == baseline, ra.req.id
        elif "CRITICAL_CONTROL" in ra.gates:
            assert ra.status_class == "not_met"
        elif "NO_ASSURANCE" in ra.gates:
            assert ra.status_class == "unable"
        else:  # caps only ever lower "met" to "partial"
            assert baseline == "met" and ra.status_class == "partial", ra.req.id


def test_rationale_explains_every_assessed_requirement(result):
    for ra in result.requirements:
        assert ra.rationale, ra.req.id
        if ra.status_class != "na":
            for c in ra.req.controls:
                assert c in ra.rationale, (ra.req.id, c)


def test_control_mappings_are_flagged_illustrative(result):
    rows = [ra.as_row({}) for ra in result.requirements if ra.req.controls]
    assert rows and all(r["Mapping basis"] == MAPPING_BASIS for r in rows)


def test_required_spec_fields_present(result):
    required = [
        "Requirement ID",
        "Framework",
        "Reference",
        "Official source URL",
        "Requirement summary (paraphrased)",
        "Applicability conditions",
        "Associated risks",
        "Control objective",
        "Proposed controls",
        "Required evidence",
        "Control owner",
        "Assessment frequency",
        "Implementation status",
        "Assessment rationale",
        "Obligation nature",
    ]
    for ra in result.requirements:
        row = ra.as_row({r.id: r.title for r in result.dataset.risks})
        for f in required:
            assert f in row, f
        if ra.status_class != "na":
            for f in required:
                assert row[f] not in (None, ""), (ra.req.id, f)


def test_overlaps_cross_frameworks_and_share_controls(result):
    reqs = {r.id: r for r in result.dataset.requirements}
    assert result.overlaps
    for o in result.overlaps:
        a, b = reqs[o["Requirement A"]], reqs[o["Requirement B"]]
        assert a.framework != b.framework
        assert set(a.controls) & set(b.controls)
        assert set(a.themes) & set(b.themes)
        assert 0 < o["Overlap (Jaccard)"] <= 1


def test_dora_and_nist_overlap_on_core_themes(result):
    pairs = {(o["Framework A"], o["Framework B"]) for o in result.overlaps} | {
        (o["Framework B"], o["Framework A"]) for o in result.overlaps
    }
    for other in ("NIST_CSF", "GDPR", "ISO27001", "CSSF"):
        assert ("DORA", other) in pairs


def test_gap_register_ordering_and_ids(result):
    ids = [g["Gap ID"] for g in result.gaps]
    assert len(ids) == len(set(ids))
    sev = [g["Severity"] for g in result.gaps]
    order = {"High": 0, "Medium": 1, "Low": 2}
    assert sev == sorted(sev, key=order.get)


def test_fixing_a_control_improves_linked_requirement(ds):
    before = {ra.req.id: ra.compliance_score for ra in assess_dataset(ds).requirements}
    c = ds.controls["CTL-IAM-03"]
    c.implementation_status, c.design_effectiveness, c.operating_effectiveness = "Implemented", "Effective", "Effective"
    after = {ra.req.id: ra.compliance_score for ra in assess_dataset(ds).requirements}
    assert after["DORA-09-4C"] > before["DORA-09-4C"]
    assert after["ISO-A.8.2"] > before["ISO-A.8.2"]
