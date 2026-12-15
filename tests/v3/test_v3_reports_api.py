"""Report generation, workbook/SQL reconciliation, HTML/CSV injection safety, dashboard consistency and the REST API."""

import json
import re
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient

from regtech.v3 import api as api_mod
from regtech.v3 import reports


# ------------------------------------------------------------------ dashboard consistency
def test_kpis_are_derived_from_engine_data(pf_ro):
    k = {x.key: x for x in pf_ro.kpis()}
    snap = pf_ro.snapshot()
    res = snap.result
    assert len(k) >= 15 and all(x.page for x in k.values())  # every KPI drills down to a page
    risks_above = sum(1 for r in res.risks if r.appetite_status != "Within appetite")
    assert k["risks_above"].value == risks_above
    from regtech.v3.service import control_state

    eff = sum(control_state(ca) == "Effective" for ca in res.controls.values())
    assert k["ctl_effective"].value == eff
    assert k["overdue"].value == len(pf_ro.overdue())


def test_framework_posture_sums_to_requirements(pf_ro):
    rows = pf_ro.framework_posture()
    assert sum(r["Requirements"] for r in rows) == len(pf_ro.snapshot().result.requirements)
    for r in rows:
        assert (
            r["Met"] + r["Partial"] + r["Not met"] + r["Unable to conclude"] + r["Not applicable"] == r["Requirements"]
        )
    assert {r["Category"] for r in rows} >= {"legal_requirement", "voluntary_framework"}


# ------------------------------------------------------------------ reports
@pytest.fixture(scope="module")
def built(pf_ro, tmp_path_factory):
    out = tmp_path_factory.mktemp("build")
    manifest = reports.generate_all(pf_ro, out, verify_excel=shutil.which("soffice") is not None)
    return out, manifest


def test_manifest_hashes_match_files(built):
    out, m = built
    assert len(m["files"]) > 50 and m["audit_chain"]["ok"] and m["sql_reconciliation_pass"]
    for rel, f in m["files"].items():
        assert reports.sha256_file(out / rel) == f["sha256"]


def test_workbook_preserves_v2_sheets(built, pf_ro):
    from openpyxl import load_workbook

    out, _ = built
    xlsx = next(out.rglob("*.xlsx"))
    names = load_workbook(xlsx, read_only=True).sheetnames
    v2 = ["Read Me", "Reconciliation"]
    assert all(n in names for n in v2) and "V3 Reconciliation" in names and "V3 Read Me" in names
    assert len(names) >= 29 + 21


@pytest.mark.skipif(
    shutil.which("soffice") is None, reason="LibreOffice not installed — workbook recalculation not run"
)
def test_workbook_recalculates_without_errors(built):
    out, m = built
    r = json.loads((out / "excel_verification.json").read_text())
    assert r["status"] == "pass" and r["error_count"] == 0
    assert r["V3 Reconciliation"]["overall"] == "ALL CHECKS PASS"


def test_sql_reconciles_with_python(built, pf_ro):
    out, _ = built
    db = next(out.rglob("*.db"))
    checks = reports.reconcile_sql(pf_ro, db)
    assert checks and all(c["Pass"] for c in checks), [c for c in checks if not c["Pass"]]
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM requirements").fetchone()[0] == 113
    con.close()


def test_html_report_is_self_contained_and_escapes_data(pf):
    from regtech.v3.schemas import EvidenceMetadata
    from datetime import date

    payload = "</script><script>alert('x')</script><!--"
    pf.svc.register_evidence(
        EvidenceMetadata(
            control_id="CTL-IAM-03",
            title=payload,
            evidence_type="Other",
            classification="Internal",
            owner="CISO",
            evidence_date=date(2026, 12, 1),
            synthetic_confirmation=True,
        ),
        "a.txt",
        b"x",
        "U",
    )
    html = reports.interactive_html(pf)
    assert "alert('x')</script>" not in html
    assert "Content-Security-Policy" in html
    assert not re.search(r"<(script|link)[^>]+src=[\"']https?://", html)  # no external assets
    assert "synthetic" in html.lower()


def test_csv_cells_neutralise_formulas():
    assert reports._csv_cell("=1+1").startswith("'")
    assert reports._csv_cell("-2") == "-2" or reports._csv_cell("-2").startswith("'")
    assert reports._csv_cell(5) == 5 or reports._csv_cell(5) == "5"


def test_report_pack_states_limitations(pf_ro):
    pack = reports.report_pack(pf_ro)
    assert len(pack) >= 9
    joined = "\n".join(pack.values()).lower()
    assert "synthetic" in joined and "legal advice" in joined and "not an audit opinion" in joined


# ------------------------------------------------------------------ API
@pytest.fixture(scope="module")
def client(pf_ro):
    orig = api_mod.platform
    api_mod.platform = lambda: pf_ro
    with TestClient(api_mod.app) as c:
        yield c
    api_mod.platform = orig


def test_health_and_openapi(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    spec = client.get("/openapi.json").json()
    assert "/api/v1/scenarios/simulate" in spec["paths"]
    assert r.headers["x-content-type-options"] == "nosniff"


def test_kpi_endpoint_matches_platform(client, pf_ro):
    api = {k["key"]: k["value"] for k in client.get("/api/v1/kpis").json()}
    assert api == {k.key: k.value for k in pf_ro.kpis()}


def test_requirements_pagination_and_filters(client):
    r = client.get("/api/v1/requirements", params={"limit": 10, "offset": 0}).json()
    assert r["total"] == 113 and len(r["items"]) == 10
    assert client.get("/api/v1/requirements", params={"limit": 1000}).status_code == 422
    d = client.get("/api/v1/requirements", params={"framework": "DORA"}).json()
    assert d["total"] > 0 and all(i["framework"] == "DORA" for i in d["items"])


@pytest.mark.parametrize("q", ["' OR 1=1 --", '"; DROP TABLE requirements; --', "<script>alert(1)</script>", "%", "_"])
def test_search_is_injection_safe(client, q):
    r = client.get("/api/v1/requirements", params={"q": q})
    assert r.status_code == 200 and r.json()["total"] < 113


def test_consistent_error_envelope(client):
    for r in (
        client.get("/api/v1/requirements/NOPE-1"),
        client.get("/api/v1/controls/CTL-XXX-99"),
        client.post("/api/v1/scenarios/simulate", json={"template": "Ransomware", "likelihood": 9}),
        client.post("/api/v1/scenarios/simulate", content=b"{bad json", headers={"content-type": "application/json"}),
        client.delete("/api/v1/kpis"),
    ):
        body = r.json()
        assert (
            r.status_code in (400, 404, 405, 422)
            and set(body) == {"error"}
            and {"code", "message"} <= set(body["error"])
        )


def test_simulate_and_classify_endpoints(client):
    r = client.post("/api/v1/scenarios/simulate", json={"template": "Ransomware", "remediate_controls": []})
    assert r.status_code == 200 and r.json()["label"].startswith("HYPOTHETICAL")
    r = client.post(
        "/api/v1/dora/incidents/classify",
        json={
            "inputs": {"malicious_unauthorised_access": True},
            "aware_at": "2026-11-10T09:00",
            "classified_at": "2026-11-10T10:00",
        },
    )
    assert r.status_code == 200 and r.json()["major"] is True
    assert r.json()["notice"].startswith("Illustrative") and len(r.json()["deadlines"]) == 3
    r = client.post("/api/v1/ai/classify", json={"role": "deployer", "answers": {"annex_iii_area": "4(a)"}})
    assert r.status_code == 200 and r.json()["high_risk"] is True
    assert client.post("/api/v1/ai/classify", json={"role": "regulator", "answers": {}}).status_code == 422


def test_api_is_read_only(client, pf_ro):
    rev = pf_ro.svc.ws.revision()
    client.post("/api/v1/scenarios/simulate", json={"template": "Cloud service outage"})
    client.get("/api/v1/audit/verify")
    assert pf_ro.svc.ws.revision() == rev
    assert all(m in ("get", "post") for p in client.get("/openapi.json").json()["paths"].values() for m in p)
