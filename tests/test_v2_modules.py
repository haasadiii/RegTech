"""Remediation workflow, TPRM / RFP, SQLite + SQL, policies, verification, V1-V2 comparison, Excel."""

import json
import shutil
from pathlib import Path

import pytest

from regtech.comparison import comparison_markdown, requirement_comparison, summary
from regtech.database import build_database, run_sql_files
from regtech.engine import assess_dataset
from regtech.exec_report import executive_report
from regtech.policies import DOCS, render_policies
from regtech.remediation import WorkflowError, apply_updates


# ------------------------------------------------------------------ remediation


def test_every_gap_has_an_action(result):
    rec = result.remediation_reconciliation
    assert rec["uncovered"] == [] and rec["covered"] == rec["gaps"] == len(result.gaps)


def test_no_remediation_progress_is_claimed(result):
    assert all(
        a.status == "Open" and a.retest_result == "Not performed" and a.approved_by is None for a in result.actions
    )


def test_priorities_and_deadlines(result, base_ds):
    due = base_ds.methodology["remediation"]["due_days"]
    by_ctrl = {a.control_id: a for a in result.actions}
    assert by_ctrl["CTL-IAM-03"].priority == "P1"
    for a in result.actions:
        assert (a.due - a.opened).days == due[a.priority]
        assert a.retester != a.owner and a.root_cause and a.action_plan and a.closure_evidence_required


def _action(result):
    return next(a for a in result.actions if a.control_id == "CTL-IAM-03")


def test_workflow_happy_path(ds):
    res = assess_dataset(ds)
    a = _action(res)
    upd = [
        {"action_id": a.id, "status": "In progress", "date": "2027-01-05", "by": a.owner},
        {
            "action_id": a.id,
            "status": "Ready for retest",
            "date": "2027-02-01",
            "by": a.owner,
            "closure_evidence": "PIM export",
        },
        {"action_id": a.id, "status": "Retest passed", "date": "2027-02-20", "by": "Internal Audit"},
        {"action_id": a.id, "status": "Closed", "date": "2027-02-25", "by": "CRO"},
    ]
    res = assess_dataset(ds, remediation_updates=upd)
    a = _action(res)
    assert a.status == "Closed" and a.retest_result == "Passed" and a.approved_by == "CRO" and len(a.history) == 4


@pytest.mark.parametrize(
    "updates,msg",
    [
        ([{"status": "Closed", "date": "2027-01-01", "by": "CRO"}], "not allowed"),
        (
            [
                {"status": "In progress", "date": "2027-01-01", "by": "x"},
                {"status": "Ready for retest", "date": "2027-01-02", "by": "x"},
            ],
            "closure evidence",
        ),
        (
            [
                {"status": "In progress", "date": "2027-01-01", "by": "x"},
                {"status": "Ready for retest", "date": "2027-01-02", "by": "x", "closure_evidence": "e"},
                {"status": "Retest passed", "date": "2027-01-03", "by": "OWNER"},
            ],
            "independent",
        ),
        ([{"status": "Risk accepted", "date": "2027-01-01", "by": "OWNER"}], "approver"),
    ],
)
def test_workflow_rules_enforced(result, updates, msg):
    import copy

    actions = copy.deepcopy(result.actions)
    a = next(x for x in actions if x.control_id == "CTL-IAM-03")
    for u in updates:
        u["action_id"] = a.id
        if u.get("by") == "OWNER":
            u["by"] = a.owner
    with pytest.raises(WorkflowError, match=msg):
        apply_updates(actions, updates)


# ------------------------------------------------------------------ third-party risk


def test_third_party_tiering(result):
    t = {r["Third party"]: r for r in result.third_party_tiers}
    assert t["TP-05"]["Tier"] == "Tier 1" and t["TP-05"]["Overall concern"] == "High"
    assert t["TP-01"]["Tier"] == "Tier 1" and "CTPP" in t["TP-01"]["Notes"]
    assert "INT-06" in t["TP-07"]["Notes"] or "UNRESOLVED" in t["TP-07"]["Notes"]


def test_due_diligence_never_invents_results(result):
    results = {d["Result"] for d in result.due_diligence}
    assert results <= {"Pass", "Fail", "Not evidenced — request via RFI"}
    for d in result.due_diligence:
        if d["Observed (register)"] == "No data in register":
            assert d["Result"].startswith("Not evidenced")


def test_rfp_scoring(result):
    rfp = result.rfp
    assert rfp["weights_total"] == 1
    r = {x["Bidder"]: x for x in rfp["results"]}
    assert r["B2"]["Qualified"] == "No" and r["B2"]["Rank"] == "Disqualified"
    assert rfp["recommended"] == "B1"
    crit = {c["id"]: c["weight"] for c in rfp["criteria"]}
    assert r["B1"]["Weighted score (0-5)"] == pytest.approx(sum(crit[c] * r["B1"][c] for c in crit))


def test_rfi_bank(result):
    ids = [q["ID"] for q in result.rfi]
    assert len(ids) == len(set(ids)) >= 25
    assert any(q["Knock-out"] == "Yes" for q in result.rfi)


# ------------------------------------------------------------------ SQLite + SQL


def test_sql_layer(result, root, tmp_path):
    db = build_database(result, tmp_path / "t.db")
    out = run_sql_files(db, root / "sql", tmp_path / "res")
    assert len(out) == len(list((root / "sql").glob("*.sql"))) >= 10
    assert all(r["result"] == "PASS" for r in out["10_reconciliation_checks"])
    by_fw = {r["framework"]: r for r in out["01_compliance_by_framework"]}
    for fs in result.framework_summary:
        row = by_fw[fs["Framework"]]
        assert (row["met"], row["partial"], row["not_met"], row["unable_to_conclude"]) == (
            fs["Met"],
            fs["Partial"],
            fs["Not met"],
            fs["Unable to conclude"],
        )
    assert {r["control_id"] for r in out["03_key_control_failures"]} == {"CTL-IAM-03", "CTL-TPR-03", "CTL-TPR-05"}
    assert len(out["06_risks_above_appetite"]) == result.kpis()["risks_above_appetite"]


# ------------------------------------------------------------------ documents


def test_policies_render(result, root, tmp_path):
    paths = render_policies(result.dataset, result.controls, root, tmp_path)
    assert len(paths) == len(DOCS) == 5
    for p in paths:
        text = p.read_text()
        assert "SYNTHETIC DOCUMENT" in text and "not approved" in text.lower()
        assert "$" not in text
        assert "CTL-" in text


def test_reports_carry_disclaimers(result):
    for text in (executive_report(result), comparison_markdown(result)):
        assert "synthetic" in text.lower()
        assert "compliance" in text.lower()


# ------------------------------------------------------------------ verification


def test_reference_verification_register(result):
    reg = {r["Requirement ID"]: r for r in result.reference_register}
    assert len(reg) == len(result.requirements)
    assert all(r["Verification status"] == "licensed_text" for r in reg.values() if r["Framework"] == "ISO27001")
    assert all(r["Verification status"] == "verified_official" for r in reg.values() if r["Framework"] == "NIST_CSF")
    assert reg["DORA-08-7"]["Verification status"] == "verified_official"
    assert "INT-01" in reg["AIA-26"]["Interpretations relied on"]
    assert result.kpis()["interpretations_unresolved"] >= 5


# ------------------------------------------------------------------ V1 vs V2


def test_v1_reimplementation_matches_published_v1(result):
    v1 = json.loads((Path(__file__).parent / "fixtures" / "v1_reference.json").read_text())["requirements"]
    for row in requirement_comparison(result):
        ref = v1[row["Requirement ID"]]
        assert row["V1 status"] == ref["status"], row["Requirement ID"]
        assert row["V1 score"] == ref["score"], row["Requirement ID"]


def test_comparison_summary(result):
    s = summary(result)
    assert s["v1_met"] == 47 and s["v2_met"] < s["v1_met"]
    assert s["upgraded"] == 0
    assert all(c["V2 conclusion"] not in ("Compliant", "Aligned") for c in s["reviewer_cases"].values())


# ------------------------------------------------------------------ Excel working papers


@pytest.mark.skipif(
    shutil.which("soffice") is None and shutil.which("libreoffice") is None, reason="LibreOffice not installed"
)
def test_excel_formulas_reconcile_with_engine(result, tmp_path):
    from regtech.excel_check import verify_workbook
    from regtech.reporting import write_excel

    check = verify_workbook(write_excel(result, tmp_path / "wp.xlsx"))
    assert check["status"] == "pass", check
    assert check["overall"] == "ALL CHECKS PASS" and check["error_count"] == 0
