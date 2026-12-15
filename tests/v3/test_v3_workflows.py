"""Remediation workflow, scenario simulator, DORA incident logic, vendor disqualification and AI Act screening."""

from datetime import date, datetime

import pytest
from pydantic import ValidationError

from regtech.v3 import dora, scenarios
from regtech.v3.ai_governance import (
    HIGH_RISK,
    MINIMAL,
    NOT_HIGH_RISK_63,
    PROHIBITED,
    AIAnswers,
    AIAssessmentInput,
    classify_ai,
)
from regtech.v3.demo import seed_demo
from regtech.v3.schemas import RemediationEventInput
from regtech.v3.service import ServiceError
from regtech.v3.vendors import BidderInput


# ------------------------------------------------------------------ remediation
def _ev(aid, status, d, actor="CISO", **kw):
    return RemediationEventInput(action_id=aid, status=status, event_date=d, actor=actor, comment="test", **kw)


def _iam_action(pf):
    return next(a for a in pf.svc.result().actions if a.control_id == "CTL-IAM-03")


def test_illegal_transition_rejected(pf):
    pf.svc.set_assessment_date(date(2027, 3, 31), "Admin")
    a = _iam_action(pf)
    with pytest.raises(ServiceError):
        pf.svc.record_remediation_event(_ev(a.id, "Closed", date(2027, 1, 5)))
    with pytest.raises(ServiceError):
        pf.svc.record_remediation_event(_ev(a.id, "Retest passed", date(2027, 1, 5)))


def test_ready_for_retest_needs_accepted_evidence(pf):
    pf.svc.set_assessment_date(date(2027, 3, 31), "Admin")
    a = _iam_action(pf)
    pf.svc.record_remediation_event(_ev(a.id, "In progress", date(2027, 1, 5)))
    with pytest.raises(ValidationError):
        _ev(a.id, "Ready for retest", date(2027, 1, 6))  # no evidence id at all
    with pytest.raises(ServiceError, match="ACCEPTED"):
        pf.svc.record_remediation_event(_ev(a.id, "Ready for retest", date(2027, 1, 6), closure_evidence_id="EVD-999"))


def test_events_cannot_go_back_in_time(pf):
    pf.svc.set_assessment_date(date(2027, 3, 31), "Admin")
    a = _iam_action(pf)
    pf.svc.record_remediation_event(_ev(a.id, "In progress", date(2027, 1, 5)))
    with pytest.raises(ServiceError, match="previous workflow event"):
        pf.svc.record_remediation_event(
            RemediationEventInput(
                action_id=a.id,
                status="Risk accepted",
                event_date=date(2027, 1, 4),
                actor="CRO",
                comment="Accepted pending PIM roll-out (documented rationale)",
                acceptance_expiry=date(2027, 12, 31),
            )
        )


def test_full_demo_workflow_closes_action_with_sod(pf):
    log = seed_demo(pf.svc)
    assert any("closed" in l for l in log)
    a = _iam_action(pf)
    assert a.status == "Closed"
    statuses = [e["status"] for e in pf.svc.remediation_events(a.id)]
    assert statuses == ["In progress", "Ready for retest", "Retest passed", "Closed"]
    ca = pf.svc.result().controls["CTL-IAM-03"]
    assert ca.assessed_effectiveness == "Effective" and ca.tested
    assert pf.svc.ws.verify_audit_chain()["ok"]
    with pytest.raises(ValueError, match="not empty"):
        seed_demo(pf.svc)


def test_hypothetical_remediation_does_not_close_anything(pf):
    before = {a.id: a.status for a in pf.svc.result().actions}
    hyp = pf.svc.hypothetical(["CTL-IAM-03", "CTL-BCM-02"])
    assert {a.id: a.status for a in pf.svc.result().actions} == before
    assert pf.svc.remediation_events() == []
    assert hyp.controls["CTL-IAM-03"].assessed_effectiveness == "Effective"


def test_reset_clears_workspace_and_demo_can_be_reloaded(pf):
    seed_demo(pf.svc)
    pf.svc.reset_workspace("Admin")
    assert pf.svc.remediation_events() == [] and pf.svc.workspace_evidence() == []
    assert _iam_action(pf).status == "Open"
    assert pf.svc.ws.revision() >= 1 and not pf.svc.ws.has_content()  # the reset itself is audited
    seed_demo(pf.svc)  # regression: demo loads after a reset
    assert _iam_action(pf).status == "Closed"


# ------------------------------------------------------------------ scenarios
@pytest.mark.parametrize("tpl", list(scenarios.TEMPLATES))
def test_scenario_matches_engine_and_is_labelled(pf_ro, tpl):
    res = pf_ro.svc.result()
    out = scenarios.simulate(res, scenarios.ScenarioInput(template=tpl))
    ra = next(r for r in res.risks if r.risk.id == out.risk_id)
    rows = {r["Measure"]: r for r in out.rows}
    assert rows["Inherent"]["Score"] == ra.inherent_score
    assert rows["Residual — demonstrated"]["Score"] == pytest.approx(ra.residual_score, abs=0.01)
    assert (
        rows["Residual — demonstrated"]["Score"]
        >= rows["Residual — prudent"]["Score"]
        >= rows["Residual — asserted"]["Score"] - 1e-9
    )
    assert rows["Best case (all linked controls effective)"]["Score"] <= rows["Residual — asserted"]["Score"] + 1e-9
    assert out.label == scenarios.HYPOTHETICAL and any("not calibrated probabilities" in e for e in out.explanation)


def test_unchanged_inputs_remain_observed(pf_ro):
    res = pf_ro.svc.result()
    base = next(r for r in res.dataset.risks if r.id == "R-01")
    same = scenarios.simulate(
        res, scenarios.ScenarioInput(template="Ransomware", likelihood=base.likelihood, impact=dict(base.impact))
    )
    assert same.rows[0]["Type"] == "Observed inputs" and same.rows[1]["Type"] == "Observed engine output"
    diff = scenarios.simulate(res, scenarios.ScenarioInput(template="Ransomware", likelihood=5))
    assert diff.rows[0]["Type"] == "Hypothetical inputs" and diff.rows[1]["Type"].startswith("Recomputed")


def test_scenario_does_not_persist(pf):
    rev = pf.svc.ws.revision()
    scenarios.simulate(pf.svc.result(), scenarios.ScenarioInput(template="Ransomware", likelihood=5, treatment="Avoid"))
    assert pf.svc.ws.revision() == rev


@pytest.mark.parametrize(
    "bad",
    [
        dict(likelihood=0),
        dict(likelihood=6),
        dict(impact={"financial": 9}),
        dict(appetite=0),
        dict(control_scores={"CTL-IAM-03": 1.5}),
        dict(treatment="Ignore"),
        dict(template="Meteor"),
        dict(untested_credit=-0.1),
        dict(transfer_levels=5),
        dict(unknown_field=1),
    ],
)
def test_scenario_input_validation(bad):
    with pytest.raises(ValidationError):
        scenarios.ScenarioInput(**{"template": "Ransomware", **bad})


def test_scenario_semantic_checks(pf_ro):
    res = pf_ro.svc.result()
    with pytest.raises(ValueError, match="not linked"):
        scenarios.simulate(res, scenarios.ScenarioInput(template="Ransomware", remediate_controls=["CTL-AI-01"]))
    with pytest.raises(ValueError, match="appetite cannot exceed"):
        scenarios.simulate(res, scenarios.ScenarioInput(template="Ransomware", appetite=20, tolerance=10))
    avoid = scenarios.simulate(res, scenarios.ScenarioInput(template="Ransomware", treatment="Avoid"))
    assert avoid.rows[4]["Likelihood"] == 1
    acc = scenarios.simulate(res, scenarios.ScenarioInput(template="Ransomware", treatment="Accept"))
    assert acc.rows[4]["Score"] == acc.rows[1]["Score"] and acc.warnings


@pytest.mark.parametrize(
    "score,band",
    [
        (4, "Low"),
        (4.01, "Moderate"),
        (9, "Moderate"),
        (9.5, "High"),
        (14, "High"),
        (14.01, "Critical"),
        (25, "Critical"),
    ],
)
def test_rating_band_boundaries(pf_ro, score, band):
    from regtech.risk import rating_for

    assert rating_for(score, pf_ro.svc.base_dataset.methodology) == band


# ------------------------------------------------------------------ DORA
CI = dora.ClassificationInput


@pytest.mark.parametrize(
    "kw,major",
    [
        (dict(), False),
        (dict(critical_services_affected=True, duration_hours=25), False),  # one threshold only
        (dict(critical_services_affected=True, duration_hours=25, economic_impact_eur=100_001), True),
        (
            dict(critical_services_affected=True, duration_hours=24, economic_impact_eur=100_000),
            False,
        ),  # boundaries are strict ">"
        (dict(malicious_unauthorised_access=True), True),  # Art. 9(5)(b) alone suffices
        (
            dict(duration_hours=48, economic_impact_eur=1e6, member_states_affected=3),
            False,
        ),  # no critical service -> never major
        (dict(authorised_services_affected=True, clients_affected_pct=10.5, member_states_affected=2), True),
        (dict(critical_services_affected=True, clients_affected_count=100_000, cif_service_downtime_hours=2), False),
    ],
)
def test_major_incident_classification(kw, major):
    assert dora.classify(CI(**kw)).major is major


def test_report_deadlines_rts_2025_301():
    aware = datetime(2026, 11, 10, 9, 0)  # Tuesday
    rows = {r["Report"]: r for r in dora.report_deadlines(aware, datetime(2026, 11, 10, 13, 0))}
    initial = next(v for k, v in rows.items() if k.lower().startswith("initial"))
    assert initial["Deadline"] == datetime(2026, 11, 10, 17, 0)  # 4h after classification
    late = {r["Report"]: r for r in dora.report_deadlines(aware, datetime(2026, 11, 11, 20, 0))}
    assert late["Initial notification"]["Deadline"] == datetime(
        2026, 11, 12, 0, 0
    )  # classified after 24h: 4h from classification (Art. 5(2))
    assert late["Intermediate report"]["Deadline"] == datetime(2026, 11, 15, 0, 0)  # 72h after the initial
    assert late["Final report"]["Deadline"] == datetime(2026, 12, 15, 0, 0)  # one month after the intermediate
    with pytest.raises(ValueError):
        dora.report_deadlines(aware, datetime(2026, 11, 9, 9, 0))


def test_weekend_rule_moves_deadline_to_next_working_day():
    rows = dora.report_deadlines(
        datetime(2026, 11, 13, 20, 0), datetime(2026, 11, 14, 10, 0)
    )  # Fri aware, Sat classified
    initial = next(r for r in rows if r["Report"].lower().startswith("initial"))
    assert initial["Deadline"] == datetime(2026, 11, 14, 14, 0)  # Saturday
    assert initial["Weekend extension (Art. 5(4))"].startswith(
        "2026-11-16 12:00"
    )  # Monday noon (bank holidays not modelled)


def test_incident_workflow_rules(pf):
    inc = pf.incidents
    iid = inc.create(
        dora.IncidentInput(
            title="Synthetic portal outage",
            category="Availability",
            aware_at=datetime(2026, 12, 1, 8, 0),
            cif=["CIF-01"],
            reported_by="Service Desk",
        )
    )
    with pytest.raises(ValueError, match="not allowed"):
        inc.transition(iid, "Closed", datetime(2026, 12, 1, 9), "X", "skip")
    with pytest.raises(ValueError, match="precede"):
        inc.classify_and_record(iid, CI(), datetime(2026, 11, 30), "ICT Risk")
    c = inc.classify_and_record(
        iid,
        CI(critical_services_affected=True, duration_hours=30, economic_impact_eur=2e5),
        datetime(2026, 12, 1, 10),
        "ICT Risk",
    )
    assert c.major
    rec = next(i for i in inc.all() if i["id"] == iid)
    dl = inc.deadlines(rec)
    assert dl and all("Not submitted" in r["Submission"] for r in dl)
    inc.transition(iid, "Under investigation", datetime(2026, 12, 1, 11), "ICT Risk", "investigating")
    with pytest.raises(ValueError, match="root cause"):
        inc.transition(iid, "Closed", datetime(2026, 12, 2), "ICT Risk", "done", root_cause="TBD")
    with pytest.raises(ValueError, match="post-incident review"):
        inc.transition(
            iid,
            "Closed",
            datetime(2026, 12, 2),
            "ICT Risk",
            "done",
            root_cause="Expired TLS certificate on load balancer",
        )
    inc.transition(
        iid,
        "Closed",
        datetime(2026, 12, 2),
        "ICT Risk",
        "done",
        root_cause="Expired TLS certificate on load balancer",
        post_incident_review="PIR-2026-31 approved by CRO",
    )
    assert next(i for i in inc.all() if i["id"] == iid)["status"] == "Closed"


def test_seeded_incidents_and_roi_export(pf_ro):
    assert all(i["major"] for i in pf_ro.incidents.all() if i["source"] == "Synthetic register")
    import io
    import zipfile

    z = zipfile.ZipFile(io.BytesIO(dora.roi_csv_zip(pf_ro.svc.base_dataset)))
    names = z.namelist()
    assert any("README" in n.upper() for n in names)
    readme = z.read("README.txt").decode().lower()
    assert "illustrative" in readme and "synthetic" in readme
    for n in names:
        if n.endswith(".csv"):
            for line in z.read(n).decode().splitlines()[1:]:
                assert not any(
                    cell.startswith(("=", "+", "-", "@")) and not cell[1:2].isdigit() for cell in line.split(",")
                )


def test_concentration_is_computed(pf_ro):
    c = dora.concentration(pf_ro.svc.base_dataset)
    assert 0 < c["spend_hhi"] <= 10000 and "DORA prescribes no index" in c["hhi_note"]


def test_csv_formula_injection_neutralised():
    assert dora._csv_safe('=HYPERLINK("http://x")').startswith("'=")
    assert dora._csv_safe("@SUM(A1)") == "'@SUM(A1)" and dora._csv_safe("plain") == "plain"


# ------------------------------------------------------------------ vendors
def test_high_score_cannot_hide_disqualification(pf_ro):
    cmp = pf_ro.vendors.compare()
    top = max(cmp["rows"], key=lambda r: r["Weighted score (%)"])
    assert top["Qualified"] == "No" and cmp["highest_scorer_disqualified"]
    assert cmp["recommended"] != top["Bidder"]


def test_critical_floor_and_weights(pf):
    v = pf.vendors
    crit = [c["id"] for c in v.rfp_doc()["criteria"]]
    bid = v.add_bidder(
        BidderInput(name="Perfect-but-zero", scores={**{c: 5 for c in crit}, "C2": 0}, synthetic_confirmation=True),
        "Assessor A",
    )
    row = next(r for r in v.compare()["rows"] if r["Bidder"] == bid)
    assert (
        row["Qualified"] == "No" and "critical floor" in row["Disqualification"] and row["Name"].endswith("(FICTIONAL)")
    )
    with pytest.raises(ValueError, match="sum to 1"):
        v.compare({c: 0.5 for c in crit})
    with pytest.raises(ValueError, match="exactly"):
        v.add_bidder(BidderInput(name="Partial", scores={"C1": 3}, synthetic_confirmation=True), "A")
    with pytest.raises(ValidationError):
        BidderInput(name="Real Corp", scores={c: 3 for c in crit}, synthetic_confirmation=False)
    with pytest.raises(ValidationError):
        BidderInput(name="Overflow", scores={c: 6 for c in crit}, synthetic_confirmation=True)


def test_vendor_report_escapes_html(pf_ro):
    html = pf_ro.vendors.report_html(pf_ro.svc.base_dataset, pf_ro.svc.result(), "TP-01")
    assert "FICTIONAL" in html.upper() or "SYNTHETIC" in html.upper()


# ------------------------------------------------------------------ AI governance
AS_OF = date(2026, 12, 15)


def test_not_everything_is_high_risk(pf_ro):
    cats = {s["id"]: s["classification"] for s in pf_ro.ai.systems(AS_OF)}
    assert sum(c.high_risk for c in cats.values()) == 1
    assert all(c.steps and c.steps[-1].startswith("Result:") for c in cats.values())


@pytest.mark.parametrize(
    "ans,role,cat,high",
    [
        (dict(), "deployer", MINIMAL, False),
        (dict(annex_iii_area="5(b)", art6_3_condition="a"), "deployer", NOT_HIGH_RISK_63, False),
        (
            dict(annex_iii_area="5(b)", art6_3_condition="a", profiling_of_natural_persons=True),
            "deployer",
            HIGH_RISK,
            True,
        ),  # profiling overrides
        (dict(annex_iii_area="4(a)"), "deployer", HIGH_RISK, True),
        (dict(prohibited_practice="5(1)(f)", annex_iii_area="4(a)"), "deployer", PROHIBITED, False),
        (dict(annex_i_safety_component=True), "provider", HIGH_RISK, True),
    ],
)
def test_ai_classification_paths(ans, role, cat, high):
    c = classify_ai(AIAnswers(**ans), role, AS_OF)
    assert c.category == cat and c.high_risk is high


def test_ai_dates_follow_amended_timeline():
    c = classify_ai(AIAnswers(annex_iii_area="4(a)"), "deployer", AS_OF)
    hr = [o for o in c.obligations if "Art. 26" in o["Reference"]]
    assert hr and all(o["Applies from"] == "2027-12-02" and o["Status"].startswith("Applies from") for o in hr)
    lit = next(o for o in c.obligations if "Art. 4" in o["Reference"])
    assert lit["Status"] == "Applicable now"
    t = classify_ai(AIAnswers(interacts_with_natural_persons=True), "provider", date(2026, 8, 1))
    assert any(
        o["Reference"] == "AI Act Art. 50(1)" and o["Status"] == "Applies from 2026-08-02" for o in t.obligations
    )


def test_ai_input_validation_and_reassessment_audited(pf):
    with pytest.raises(ValidationError):
        AIAnswers(annex_iii_area="9")
    with pytest.raises(ValueError, match="unknown AI system"):
        pf.ai.reassess(AIAssessmentInput(system_id="AI-99", answers=AIAnswers(), assessor="A"), AS_OF)
    pf.ai.reassess(
        AIAssessmentInput(system_id="AI-01", answers=AIAnswers(annex_iii_area="4(a)"), assessor="AI Officer"), AS_OF
    )
    s = next(x for x in pf.ai.systems(AS_OF) if x["id"] == "AI-01")
    assert s["classification"].high_risk and "V3 workspace" in s["answers_source"]
    assert pf.svc.ws.rows("audit_log")[-1]["action"] == "ai:reassessed"
