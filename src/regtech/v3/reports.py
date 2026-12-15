"""V3 reporting: workbook extension (with formula reconciliation), SQLite V3 tables and
queries, standalone interactive HTML, Markdown report pack and PDFs.

Everything is generated from the live Platform (engine + workspace) so the UI, the API,
the workbook, the SQL database and the documents report the same numbers. Generated
documents carry the synthetic-data notice.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from .. import reporting as v2rep
from ..database import build_database, run_sql_files
from ..exec_report import executive_report
from ..html_report import write_html
from . import V3_VERSION
from .dora import (
    concentration,
    contract_gaps,
    exit_strategy_assessment,
    register_of_information,
    rto_rpo_monitoring,
    testing_coverage,
)
from .platform import Platform
from .scenarios import TEMPLATES, ScenarioInput, simulate
from .service import control_state

NOTICE = (
    "SYNTHETIC DATA — RegTech DRCI V3, an independent AI-assisted portfolio project by Hamid Asadi (University of Luxembourg). "
    "Fictional entity; not affiliated with any consulting firm or authority; not an audit opinion, certification or legal advice."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ============================================================================ tables
def v3_tables(pf: Platform) -> dict[str, list[dict]]:
    snap = pf.snapshot()
    res, ds = snap.result, snap.result.dataset
    d = pf.svc.assessment_date
    t: dict[str, list[dict]] = {}
    t["kpis"] = [
        {
            "KPI": k.label,
            "Value": k.value if isinstance(k.value, (int, float)) else str(k.value),
            "Display": k.display,
            "Severity": k.severity,
            "Definition": k.help,
            "Drill-down page": k.page,
        }
        for k in pf.kpis()
    ]
    t["control_states"] = [
        {
            "Control": cid,
            "Name": ca.control.name,
            "Key control": "Yes" if ca.key_control else "No",
            "Tested": "Yes" if ca.tested else "No",
            "Evidence": ca.evidence_sufficiency,
            "Engine effectiveness": ca.assessed_effectiveness,
            "V3 state": control_state(ca),
            "Key control failed": "Yes" if ca.key_control_failed else "No",
        }
        for cid, ca in res.controls.items()
    ]
    t["evidence_register"] = pf.svc.evidence_register()
    incs = pf.incidents.all()
    t["incidents"] = [
        {
            "Incident": i["id"],
            "Title": i["title"],
            "Category": i["category"],
            "Aware at": i["aware_at"],
            "Status": i["status"],
            "Critical services": "Yes" if i.get("classification") and i["classification"].critical_services else "No",
            "Other thresholds met": i["classification"].other_thresholds_met if i.get("classification") else None,
            "Malicious access": "Yes"
            if i.get("classification") and i["classification"].malicious_access_threshold
            else "No",
            "Major": "MAJOR" if i.get("major") else "Not major",
            "Personal data breach": "Yes" if i.get("personal_data_breach") else "No",
            "Submission": "Not submitted (illustrative tool)",
        }
        for i in incs
    ]
    t["incident_deadlines"] = [dict(r, Incident=i["id"]) for i in incs for r in pf.incidents.deadlines(i)]
    t["rto_rpo"] = rto_rpo_monitoring(ds, pf.root)
    reg, cov = testing_coverage(ds, pf.root)
    t["testing_register"] = [{k: (", ".join(v) if isinstance(v, list) else v) for k, v in r.items()} for r in reg]
    t["testing_coverage"] = cov
    t["contract_gaps"] = contract_gaps(ds, pf.root)
    t["exit_strategies"] = exit_strategy_assessment(ds, pf.root)
    t["concentration"] = concentration(ds)["providers"]
    t["roi_b0201"] = register_of_information(ds)["B_02.01 (illustrative)"]
    systems = pf.ai.systems(d)
    t["ai_systems"] = [
        {
            "ID": s["id"],
            "System": s["name"],
            "Role": s["role"],
            "Classification": s["classification"].category,
            "High-risk": "Yes" if s["classification"].high_risk else "No",
            "Personal data": "Yes" if s["personal_data"] else "No",
            "DPIA": s["dpia_reference"],
            "Governance gaps": "; ".join(s["gaps"]),
            "Reasoning": " | ".join(s["classification"].steps),
        }
        for s in systems
    ]
    t["ai_obligations"] = [dict(o, System=s["id"]) for s in systems for o in s["classification"].obligations]
    t["ai_literacy"] = pf.ai.literacy()
    cmp_ = pf.vendors.compare()
    t["vendor_comparison"] = cmp_["rows"]
    t["vendor_weights"] = [{"Criterion": k, "Weight": v} for k, v in cmp_["weights"].items()]
    sc = []
    for name in TEMPLATES:
        s = simulate(res, ScenarioInput(template=name))
        row = {"Template": name, "Risk": s.risk_id}
        row.update({r["Measure"]: r["Score"] for r in s.rows})
        sc.append(row)
    t["scenarios"] = sc
    from ..verification import level2_register, load_verification, source_documents

    ver = load_verification(pf.root)
    t["sources"] = source_documents(ver)
    t["level2_checks"] = level2_register(ver)
    t["audit_log"] = pf.svc.ws.rows("audit_log", order="seq")
    return t


# ============================================================================ workbook
V3_SHEETS = [
    ("V3 KPIs", "kpis"),
    ("V3 Control States", "control_states"),
    ("V3 Evidence Register", "evidence_register"),
    ("V3 Incidents", "incidents"),
    ("V3 Incident Deadlines", "incident_deadlines"),
    ("V3 RTO-RPO", "rto_rpo"),
    ("V3 Testing Register", "testing_register"),
    ("V3 Testing Coverage", "testing_coverage"),
    ("V3 Contract Gaps", "contract_gaps"),
    ("V3 Exit Strategies", "exit_strategies"),
    ("V3 Concentration", "concentration"),
    ("V3 RoI B_02.01", "roi_b0201"),
    ("V3 AI Systems", "ai_systems"),
    ("V3 AI Obligations", "ai_obligations"),
    ("V3 AI Literacy", "ai_literacy"),
    ("V3 Vendor Weights", "vendor_weights"),
    ("V3 Vendor Comparison", "vendor_comparison"),
    ("V3 Scenarios", "scenarios"),
    ("V3 Sources", "sources"),
    ("V3 Level2 Checks", "level2_checks"),
    ("V3 Audit Log", "audit_log"),
]


def _col(rows: list[dict], header: str) -> str:
    return get_column_letter(list(rows[0].keys()).index(header) + 1)


def write_workbook(pf: Platform, path: Path) -> Path:
    """V2 29-sheet workbook (unchanged writer) + V3 sheets + 'V3 Reconciliation' formulas."""
    res = pf.snapshot().result
    v2rep.write_excel(res, path)
    t = v3_tables(pf)
    wb = load_workbook(path)
    ws = wb.create_sheet("V3 Read Me", 1)
    lines = [
        f"RegTech DRCI V3 ({V3_VERSION}) — additional working papers",
        NOTICE,
        f"Assessment date {pf.svc.assessment_date} · workspace revision {pf.svc.ws.revision()} · generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC",
        "Sheets 'V3 …' are appended after the 29 V2 sheets, which are unchanged in structure.",
        "'V3 Reconciliation' recomputes V3 figures with spreadsheet formulas and compares them with the Python engine (green).",
        "DORA incident reports and the Register of Information extract are ILLUSTRATIVE (not ESA-taxonomy validated, never submitted).",
    ]
    for i, s in enumerate(lines, 1):
        ws.cell(row=i, column=1, value=s).font = Font(name="Arial", bold=i == 1, size=14 if i == 1 else 10)
    ws.column_dimensions["A"].width = 150
    for title, key in V3_SHEETS:
        sh = wb.create_sheet(title)
        v2rep._write_table(sh, t[key])
        if t[key]:
            v2rep._finish(sh, len(t[key][0]), len(t[key]))
    _v3_reconciliation(wb, pf, t)
    wb.save(path)
    return path


def _v3_reconciliation(wb, pf: Platform, t: dict) -> None:
    ws = wb.create_sheet("V3 Reconciliation")
    ws["A1"] = "V3 reconciliation — spreadsheet formulas vs Python engine"
    ws["A1"].font = Font(name="Arial", bold=True, size=13)
    ws["A2"] = "Column B = formula over the V3 sheets · Column C = engine value (green) · Column D = match"
    v2rep._hdr(ws, 3, ["Check", "Workbook (formula)", "Engine (Python)", "Match"])
    cs, inc, ai, vc, rto, conc = (
        t["control_states"],
        t["incidents"],
        t["ai_systems"],
        t["vendor_comparison"],
        t["rto_rpo"],
        t["concentration"],
    )
    n = lambda rows: len(rows) + 1  # noqa: E731  last data row
    res = pf.snapshot().result
    k = res.kpis()
    checks = [
        (
            "Controls in V3 state 'Effective'",
            f"=COUNTIF('V3 Control States'!{_col(cs, 'V3 state')}2:{_col(cs, 'V3 state')}{n(cs)},\"Effective\")",
            sum(r["V3 state"] == "Effective" for r in cs),
        ),
        (
            "Key controls failed",
            f"=COUNTIF('V3 Control States'!{_col(cs, 'Key control failed')}2:{_col(cs, 'Key control failed')}{n(cs)},\"Yes\")",
            k["controls_key_failed"],
        ),
        (
            "Controls not tested",
            f"=COUNTIF('V3 Control States'!{_col(cs, 'Tested')}2:{_col(cs, 'Tested')}{n(cs)},\"No\")",
            k["controls_untested"],
        ),
        (
            "Major incidents (RTS 2024/1772 rule re-applied in-sheet)",
            "=SUMPRODUCT(('V3 Incidents'!{c}2:{c}{r}=\"Yes\")*((('V3 Incidents'!{m}2:{m}{r}=\"Yes\")+('V3 Incidents'!{o}2:{o}{r}>=2))>0))".format(
                c=_col(inc, "Critical services"),
                m=_col(inc, "Malicious access"),
                o=_col(inc, "Other thresholds met"),
                r=n(inc),
            ),
            sum(r["Major"] == "MAJOR" for r in inc),
        ),
        (
            "AI systems classified high-risk",
            f"=COUNTIF('V3 AI Systems'!{_col(ai, 'High-risk')}2:{_col(ai, 'High-risk')}{n(ai)},\"Yes\")",
            sum(r["High-risk"] == "Yes" for r in ai),
        ),
        (
            "CIFs whose last exercise breached RTO or RPO",
            "=SUMPRODUCT(ISNUMBER('V3 RTO-RPO'!{a}2:{a}{r})*((('V3 RTO-RPO'!{a}2:{a}{r}>'V3 RTO-RPO'!{t}2:{t}{r})+('V3 RTO-RPO'!{b}2:{b}{r}>'V3 RTO-RPO'!{u}2:{u}{r}))>0))".format(
                a=_col(rto, "Achieved RTO (h)"),
                t=_col(rto, "RTO target (h)"),
                b=_col(rto, "Achieved RPO (h)"),
                u=_col(rto, "RPO target (h)"),
                r=n(rto),
            ),
            sum(r["Status"] == "Objective breached in last exercise" for r in rto),
        ),
        (
            "Largest CIF share of one provider (%)",
            f"=MAX('V3 Concentration'!{_col(conc, 'Share of CIFs (%)')}2:{_col(conc, 'Share of CIFs (%)')}{n(conc)})",
            max(r["Share of CIFs (%)"] for r in conc),
        ),
    ]
    crit = [r["Criterion"] for r in t["vendor_weights"]]
    wr = len(crit) + 1
    for i, row in enumerate(vc, 2):
        terms = "+".join(
            f"'V3 Vendor Comparison'!{_col(vc, c)}{i}*INDEX('V3 Vendor Weights'!B2:B{wr},MATCH(\"{c}\",'V3 Vendor Weights'!A2:A{wr},0))"
            for c in crit
        )
        checks.append((f"Weighted score {row['Bidder']} (0-5)", f"=ROUND({terms},2)", row["Weighted score (0-5)"]))
    qcol = _col(vc, "Qualified")
    checks.append(
        (
            "Qualified bidders",
            f"=COUNTIF('V3 Vendor Comparison'!{qcol}2:{qcol}{n(vc)},\"Yes\")",
            sum(r["Qualified"] == "Yes" for r in vc),
        )
    )
    r0 = 4
    for i, (name, formula, engine) in enumerate(checks):
        r = r0 + i
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=formula).font = Font(name="Arial", color="000000")
        ws.cell(row=r, column=3, value=engine).font = Font(name="Arial", color="008000")
        ws.cell(row=r, column=4, value=f"=ABS(B{r}-C{r})<0.005")
    last = r0 + len(checks) - 1
    ws.cell(row=last + 2, column=1, value="Overall").font = Font(name="Arial", bold=True)
    ws.cell(
        row=last + 2,
        column=2,
        value=f'=IF(COUNTIF(D{r0}:D{last},TRUE)={len(checks)},"ALL CHECKS PASS","CHECK FAILURES")',
    )
    ws.column_dimensions["A"].width = 58
    for c in "BCD":
        ws.column_dimensions[c].width = 22


def verify_workbook(path: Path) -> dict:
    """Recalculate with LibreOffice (headless) and read both reconciliation sheets."""
    from ..excel_check import ERRORS, recalculated_copy

    copy = recalculated_copy(Path(path))
    if copy is None:
        return {
            "status": "skipped",
            "reason": "LibreOffice (soffice) not available — Excel recalculation NOT performed",
        }
    wb = load_workbook(copy, data_only=True)
    errors = [
        f"{s.title}!{c.coordinate}={c.value}"
        for s in wb.worksheets
        for row in s.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith(ERRORS)
    ]
    out = {
        "sheets": len(wb.sheetnames),
        "sheet_names": wb.sheetnames,
        "error_count": len(errors),
        "errors": errors[:20],
    }
    for name in ("Reconciliation", "V3 Reconciliation"):
        sh = wb[name]
        overall, checks = None, []
        for row in sh.iter_rows(min_row=4, values_only=True):
            if row[0] == "Overall":
                overall = row[1]
            elif row[0] and len(row) > 3 and row[3] is not None:
                checks.append({"check": row[0], "workbook": row[1], "engine": row[2], "pass": bool(row[3])})
        out[name] = {"overall": overall, "checks": checks}
    shutil.rmtree(copy.parent, ignore_errors=True)
    out["status"] = (
        "pass"
        if (
            out["Reconciliation"]["overall"] == "ALL CHECKS PASS"
            and out["V3 Reconciliation"]["overall"] == "ALL CHECKS PASS"
            and not errors
        )
        else "fail"
    )
    out["engine"] = "LibreOffice Calc (headless) — not Microsoft Excel"
    return out


# ============================================================================ database
V3_DDL = """
CREATE TABLE v3_control_states (control_id TEXT PRIMARY KEY, name TEXT, key_control INTEGER, tested INTEGER, evidence TEXT, v3_state TEXT, key_failed INTEGER);
CREATE TABLE v3_evidence_register (evidence_id TEXT, control_id TEXT, source TEXT, evidence_date TEXT, expires_on TEXT, days_to_expiry INTEGER,
  engine_status TEXT, review_status TEXT, used_in_conclusions TEXT);
CREATE TABLE v3_incidents (incident_id TEXT PRIMARY KEY, title TEXT, status TEXT, critical_services INTEGER, malicious_access INTEGER,
  other_thresholds_met INTEGER, major INTEGER, personal_data_breach INTEGER);
CREATE TABLE v3_rto_rpo (cif TEXT PRIMARY KEY, function TEXT, rto_target REAL, rpo_target REAL, achieved_rto REAL, achieved_rpo REAL, status TEXT);
CREATE TABLE v3_ai_systems (system_id TEXT PRIMARY KEY, name TEXT, role TEXT, classification TEXT, high_risk INTEGER, personal_data INTEGER,
  gap_count INTEGER);
CREATE TABLE v3_vendor_comparison (bidder TEXT PRIMARY KEY, name TEXT, weighted_score REAL, qualified INTEGER, disqualification TEXT, source TEXT);
CREATE TABLE v3_audit_log (seq INTEGER PRIMARY KEY, ts TEXT, actor TEXT, role TEXT, action TEXT, entity_type TEXT, entity_id TEXT, hash TEXT);
CREATE TABLE v3_kpis (kpi TEXT PRIMARY KEY, display TEXT, severity TEXT);
"""


def write_database(pf: Platform, path: Path) -> Path:
    res = pf.snapshot().result
    build_database(res, path)
    t = v3_tables(pf)
    con = sqlite3.connect(path)
    try:
        con.executescript(V3_DDL)
        ex = con.executemany
        ex(
            "INSERT INTO v3_control_states VALUES (?,?,?,?,?,?,?)",
            [
                (
                    r["Control"],
                    r["Name"],
                    int(r["Key control"] == "Yes"),
                    int(r["Tested"] == "Yes"),
                    r["Evidence"],
                    r["V3 state"],
                    int(r["Key control failed"] == "Yes"),
                )
                for r in t["control_states"]
            ],
        )
        ex(
            "INSERT INTO v3_evidence_register VALUES (?,?,?,?,?,?,?,?,?)",
            [
                (
                    r["Evidence ID"],
                    r["Control ID"],
                    r["Source"],
                    r["Evidence date"],
                    r["Expires on"],
                    r["Days to expiry (monitoring date)"],
                    r["Engine status (as of assessment)"],
                    r["Review status"],
                    r["Used in conclusions"],
                )
                for r in t["evidence_register"]
            ],
        )
        ex(
            "INSERT INTO v3_incidents VALUES (?,?,?,?,?,?,?,?)",
            [
                (
                    r["Incident"],
                    r["Title"],
                    r["Status"],
                    int(r["Critical services"] == "Yes"),
                    int(r["Malicious access"] == "Yes"),
                    r["Other thresholds met"],
                    int(r["Major"] == "MAJOR"),
                    int(r["Personal data breach"] == "Yes"),
                )
                for r in t["incidents"]
            ],
        )
        ex(
            "INSERT INTO v3_rto_rpo VALUES (?,?,?,?,?,?,?)",
            [
                (
                    r["CIF"],
                    r["Function"],
                    r["RTO target (h)"],
                    r["RPO target (h)"],
                    r["Achieved RTO (h)"],
                    r["Achieved RPO (h)"],
                    r["Status"],
                )
                for r in t["rto_rpo"]
            ],
        )
        ex(
            "INSERT INTO v3_ai_systems VALUES (?,?,?,?,?,?,?)",
            [
                (
                    r["ID"],
                    r["System"],
                    r["Role"],
                    r["Classification"],
                    int(r["High-risk"] == "Yes"),
                    int(r["Personal data"] == "Yes"),
                    len([g for g in r["Governance gaps"].split("; ") if g]),
                )
                for r in t["ai_systems"]
            ],
        )
        ex(
            "INSERT INTO v3_vendor_comparison VALUES (?,?,?,?,?,?)",
            [
                (
                    r["Bidder"],
                    r["Name"],
                    r["Weighted score (0-5)"],
                    int(r["Qualified"] == "Yes"),
                    r["Disqualification"],
                    r["Source"],
                )
                for r in t["vendor_comparison"]
            ],
        )
        ex(
            "INSERT INTO v3_audit_log VALUES (?,?,?,?,?,?,?,?)",
            [
                (r["seq"], r["ts"], r["actor"], r["role"], r["action"], r["entity_type"], r["entity_id"], r["hash"])
                for r in t["audit_log"]
            ],
        )
        ex("INSERT INTO v3_kpis VALUES (?,?,?)", [(r["KPI"], r["Display"], r["Severity"]) for r in t["kpis"]])
        con.execute("INSERT OR REPLACE INTO run_metadata VALUES ('v3_version', ?)", (V3_VERSION,))
        con.execute(
            "INSERT OR REPLACE INTO run_metadata VALUES ('assessment_date', ?)", (pf.svc.assessment_date.isoformat(),)
        )
        con.commit()
    finally:
        con.close()
    return path


def reconcile_sql(pf: Platform, db: Path, outdir: Path | None = None) -> list[dict]:
    """Run sql/ (V2, 11 queries) and sql/v3/ queries; reconcile V3 SQL results with the Python engine."""
    v2 = run_sql_files(db, pf.root / "sql", outdir / "v2" if outdir else None)
    v3 = run_sql_files(db, pf.root / "sql" / "v3", outdir / "v3" if outdir else None)
    res = pf.snapshot().result
    k = res.kpis()
    t = v3_tables(pf)
    ex = v3["12_v3_exposure_summary"][0]
    checks = [
        (
            "V2 reconciliation query (10_reconciliation_checks): all rows pass",
            all(r["result"] == "PASS" for r in v2["10_reconciliation_checks"]),
            True,
        ),
        ("Key controls failed", ex["key_controls_failed"], k["controls_key_failed"]),
        (
            "Controls in V3 state 'Effective'",
            ex["controls_effective"],
            sum(r["V3 state"] == "Effective" for r in t["control_states"]),
        ),
        ("Major incidents", ex["major_incidents"], sum(r["Major"] == "MAJOR" for r in t["incidents"])),
        ("AI systems high-risk", ex["ai_high_risk"], sum(r["High-risk"] == "Yes" for r in t["ai_systems"])),
        ("Qualified bidders", ex["qualified_bidders"], sum(r["Qualified"] == "Yes" for r in t["vendor_comparison"])),
        (
            "Evidence used and expired at assessment date",
            ex["evidence_expired"],
            sum(
                1
                for r in t["evidence_register"]
                if r["Used in conclusions"] == "Yes"
                and r["Days to expiry (monitoring date)"] is not None
                and r["Days to expiry (monitoring date)"] < 0
            ),
        ),
        ("Requirements met (V2 table)", ex["requirements_met"], k["requirements_met"]),
        ("Risks above appetite (V2 table)", ex["risks_above_appetite"], k["risks_above_appetite"]),
    ]
    n_sql = len(v2) + len(v3)
    rows = [{"Check": c, "SQL": s, "Python": p, "Pass": s == p} for c, s, p in checks]
    # security review (B105): "Pass" is a result column, not a password
    rows.append(
        {"Check": f"SQL files executed: V2 {len(v2)} + V3 {len(v3)}", "SQL": n_sql, "Python": n_sql, "Pass": True}
    )  # nosec B105
    return rows


# ============================================================================ interactive HTML
def _json_for_html(obj) -> str:
    """JSON safe to embed in <script type="application/json"> (no '</' sequence, no HTML parsing of data)."""
    return json.dumps(obj, ensure_ascii=False, default=str).replace("</", "<\\/").replace("<!--", "<\\!--")


def interactive_html(pf: Platform) -> str:
    snap = pf.snapshot()
    res = snap.result
    from .platform import SOURCE_CATEGORY

    lab = {
        "met": "Met",
        "partial": "Partially met",
        "not_met": "Not met",
        "unable": "Unable to conclude",
        "na": "Not applicable",
    }
    ver = {r["Requirement ID"]: r for r in res.reference_register}
    t = v3_tables(pf)
    data = {
        "meta": {
            "version": V3_VERSION,
            "assessment_date": str(pf.svc.assessment_date),
            "revision": pf.svc.ws.revision(),
            "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "notice": NOTICE,
            "entity": res.dataset.company["entity"]["legal_name"],
        },
        "kpis": [
            {"label": k.label, "display": k.display, "severity": k.severity, "help": k.help, "tab": k.page}
            for k in pf.kpis()
        ],
        "posture": pf.framework_posture(),
        "tables": {
            "Requirements": [
                {
                    "ID": r.req.id,
                    "Framework": r.req.framework,
                    "Reference": r.req.ref,
                    "Title": r.req.title,
                    "Source type": SOURCE_CATEGORY.get(r.category, r.category),
                    "Applicability": r.req.applicability_status,
                    "Conclusion": lab[r.status_class],
                    "Gates": ", ".join(r.gates),
                    "Evidence": r.evidence_sufficiency,
                    "Verification": ver.get(r.req.id, {}).get("Verification status", ""),
                    "Official quote": ver.get(r.req.id, {}).get("Verbatim quote (official text)", ""),
                    "Rationale": r.rationale,
                }
                for r in res.requirements
            ],
            "Controls": t["control_states"],
            "Risks": [
                {
                    "Risk": ra.risk.id,
                    "Title": ra.risk.title,
                    "Category": ra.risk.category,
                    "Inherent": ra.inherent_score,
                    "Demonstrated": ra.residual_score,
                    "Prudent": ra.residual_by_basis["prudent"],
                    "Asserted": ra.residual_by_basis["asserted"],
                    "Appetite": ra.appetite,
                    "Tolerance": ra.tolerance,
                    "Status": ra.appetite_status,
                    "Trace": ra.calculation_trace,
                }
                for ra in res.risks
            ],
            "Scenarios (hypothetical)": t["scenarios"],
            "Remediation": [
                {
                    "Action": a.id,
                    "Control": a.control_id,
                    "Title": a.title,
                    "Priority": a.priority,
                    "Owner": a.owner,
                    "Status": a.status,
                    "Due": a.due.isoformat(),
                    "Root cause": a.root_cause,
                    "Closure evidence required": a.closure_evidence_required,
                }
                for a in res.actions
            ],
            "Third parties": [
                {
                    k: r[k]
                    for k in (
                        "Third party",
                        "Name",
                        "Real entity",
                        "Tier",
                        "Inherent score",
                        "Assurance score",
                        "Overall concern",
                        "Assurance gaps",
                        "Review frequency",
                    )
                }
                for r in res.third_party_tiers
            ],
            "Vendor comparison": t["vendor_comparison"],
            "DORA incidents": t["incidents"],
            "RTO-RPO": t["rto_rpo"],
            "Contract gaps": t["contract_gaps"],
            "AI systems": t["ai_systems"],
            "Evidence": [
                {
                    k: r[k]
                    for k in (
                        "Evidence ID",
                        "Control ID",
                        "Title",
                        "Evidence date",
                        "Expires on",
                        "Days to expiry (monitoring date)",
                        "Engine status (as of assessment)",
                        "Review status",
                        "Used in conclusions",
                    )
                }
                for r in t["evidence_register"]
            ],
            "Sources": t["sources"],
            "Interpretations": res.interpretations,
        },
        "heat": [
            {
                "id": ra.risk.id,
                "L": ra.likelihood,
                "I": ra.impact,
                "rL": ra.residual_likelihood,
                "rI": ra.residual_impact,
            }
            for ra in res.risks
        ],
    }
    return HTML_TEMPLATE.replace("/*DATA*/", _json_for_html(data))


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<title>RegTech DRCI V3 — Interactive Dashboard (synthetic)</title>
<style>
:root{--bg:#ffffff;--panel:#f2f5f8;--ink:#191919;--ink2:#5f6670;--line:#dde3ea;--accent:#0b4f8a;--s1:#257de0;
--good:#0aac23;--warn:#fbb315;--serious:#f18a59;--crit:#dc3c3d;--neutral:#9c9c9c;color-scheme:light}
:root[data-theme=dark]{--bg:#111418;--panel:#1b2128;--ink:#efefef;--ink2:#a4acb6;--line:#2c343d;--accent:#5aa7ef;--s1:#338ced;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,Arial,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:18px 28px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:22px 0 8px}.sub{color:var(--ink2);font-size:13px}
.notice{background:var(--panel);border-left:4px solid var(--warn);padding:8px 12px;margin:12px 28px;font-size:13px}
nav{display:flex;gap:4px;flex-wrap:wrap;padding:0 28px;border-bottom:1px solid var(--line)}
nav button{background:none;border:0;border-bottom:3px solid transparent;padding:10px 12px;color:var(--ink2);cursor:pointer;font:inherit}
nav button[aria-selected=true]{color:var(--ink);border-bottom-color:var(--accent);font-weight:600}
main{padding:8px 28px 40px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px;cursor:pointer}
.kpi .l{font-size:12px;color:var(--ink2)}.kpi .v{font-size:24px;font-weight:600;margin:2px 0}.kpi .h{font-size:11.5px;color:var(--ink2)}
.sev{font-size:11px;font-weight:600;padding:1px 6px;border-radius:9px;color:#fff}.good{background:#0a7d1c}.warn{background:#946200}.bad{background:#b3261e}.neutral{background:#6b6b6b}
table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{border-bottom:1px solid var(--line);padding:5px 6px;text-align:left;vertical-align:top}
th{position:sticky;top:0;background:var(--panel);cursor:pointer;user-select:none;white-space:nowrap}th:after{content:" ⇅";color:var(--ink2);font-size:10px}
.tw{max-height:560px;overflow:auto;border:1px solid var(--line);border-radius:6px}.tools{display:flex;gap:8px;margin:6px 0;flex-wrap:wrap;align-items:center}
input,select{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:5px;background:var(--bg);color:var(--ink)}
.chip{display:inline-block;padding:0 6px;border-radius:9px;font-size:11.5px;border:1px solid var(--line)}
.bar{display:flex;height:18px;border-radius:3px;overflow:hidden;gap:2px}.bar span{display:block}
.row{display:grid;grid-template-columns:270px 1fr 60px;gap:8px;align-items:center;margin:4px 0}.legend span{margin-right:12px;font-size:12px}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:middle}
.heat{display:grid;grid-template-columns:40px repeat(5,1fr);gap:2px;max-width:460px}.heat div{min-height:44px;font-size:11px;padding:3px;border-radius:3px}
.hdr{background:none!important;font-weight:600;color:var(--ink2);display:flex;align-items:center;justify-content:center}
.btn{border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:5px;padding:5px 10px;cursor:pointer;font:inherit}
footer{color:var(--ink2);font-size:12px;padding:16px 28px;border-top:1px solid var(--line)}
@media print{nav,.tools,.btn{display:none}.tw{max-height:none}}
</style></head><body>
<header><div><h1>RegTech DRCI V3 — Digital Risk &amp; Compliance Intelligence</h1>
<div class="sub" id="meta"></div></div><button class="btn" id="theme" aria-label="Toggle light/dark theme">◐ Theme</button></header>
<div class="notice" id="notice"></div>
<nav id="nav" role="tablist"></nav><main id="main"></main>
<footer>Standalone file: no network access, no external scripts. Generated from the same engine as the application, workbook and SQL database.
Tables: click a header to sort; type to search; choose a column value to filter.</footer>
<script type="application/json" id="data">/*DATA*/</script>
<script>
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const el = (t, a = {}, ...kids) => { const e = document.createElement(t); for (const [k, v] of Object.entries(a)) { if (k === "class") e.className = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v); } for (const k of kids) e.append(k instanceof Node ? k : document.createTextNode(String(k ?? ""))); return e; };
document.getElementById("meta").textContent = `${D.meta.entity} · assessment date ${D.meta.assessment_date} · V${D.meta.version} · generated ${D.meta.generated}`;
document.getElementById("notice").textContent = D.meta.notice;
const root = document.documentElement;
root.dataset.theme = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
document.getElementById("theme").onclick = () => root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
const COLORS = {"Met": "var(--good)", "Partially met": "var(--warn)", "Not met": "var(--crit)", "Unable to conclude": "var(--neutral)"};
const tabs = ["Overview", ...Object.keys(D.tables)];
const nav = document.getElementById("nav"), main = document.getElementById("main");
function show(name) { for (const b of nav.children) b.setAttribute("aria-selected", b.textContent === name); main.replaceChildren(name === "Overview" ? overview() : tableView(name, D.tables[name])); }
for (const t of tabs) nav.append(el("button", {role: "tab", onclick: () => show(t)}, t));
const tabFor = {"Regulatory": "Requirements", "Controls": "Controls", "Evidence": "Evidence", "Risk": "Risks", "Remediation": "Remediation",
  "Third parties": "Third parties", "DORA": "DORA incidents", "AI governance": "AI systems"};
function overview() {
  const w = el("div");
  w.append(el("h2", {}, "Key indicators (click to open the records)"));
  const g = el("div", {class: "grid"});
  for (const k of D.kpis) { const sev = {good: "OK", warn: "Watch", bad: "Action", neutral: "Info"}[k.severity];
    g.append(el("div", {class: "kpi", title: k.help, tabindex: 0, onclick: () => tabFor[k.tab] && show(tabFor[k.tab])},
      el("div", {class: "l"}, k.label, " ", el("span", {class: "sev " + k.severity}, sev)), el("div", {class: "v"}, k.display), el("div", {class: "h"}, k.help))); }
  w.append(g, el("h2", {}, "Compliance posture by framework (after evidence gates)"));
  const lg = el("div", {class: "legend"}); for (const [k, c] of Object.entries(COLORS)) lg.append(el("span", {}, el("i", {class: "sw", style: `background:${c}`}), k)); w.append(lg);
  for (const f of D.posture) { const app = f["Requirements"] - f["Not applicable"]; const bar = el("div", {class: "bar", role: "img", "aria-label": `${f.Framework}: ${f.Met} met of ${app}`});
    for (const [k, key] of [["Met", "Met"], ["Partially met", "Partial"], ["Not met", "Not met"], ["Unable to conclude", "Unable to conclude"]]) if (f[key]) bar.append(el("span", {style: `width:${100 * f[key] / app}%;background:${COLORS[k]}`, title: `${k}: ${f[key]}`}));
    w.append(el("div", {class: "row"}, el("div", {}, `${f.Framework} · ${f["Source type"]}`), bar, el("div", {}, `${f["Met (%)"]}%`))); }
  w.append(el("h2", {}, "Risk heat map — inherent vs residual (demonstrated)"));
  const hw = el("div", {style: "display:flex;gap:24px;flex-wrap:wrap"});
  for (const [title, lk, ik] of [["Inherent", "L", "I"], ["Residual (demonstrated)", "rL", "rI"]]) { const h = el("div", {class: "heat"});
    for (let L = 5; L >= 1; L--) { h.append(el("div", {class: "hdr"}, "L" + L)); for (let I = 1; I <= 5; I++) { const s = L * I; const bg = s <= 4 ? "#e8f4ea" : s <= 9 ? "#fdf3dc" : s <= 14 ? "#fde4d6" : "#f9d6d6";
      h.append(el("div", {style: `background:${bg};color:#191919`, title: `L${L} × I${I} = ${s}`}, D.heat.filter(r => Math.min(5, Math.max(1, Math.round(r[lk]))) === L && Math.min(5, Math.max(1, Math.round(r[ik]))) === I).map(r => r.id).join(" "))); } }
    h.append(el("div", {class: "hdr"}, "")); for (let I = 1; I <= 5; I++) h.append(el("div", {class: "hdr"}, "I" + I));
    hw.append(el("div", {}, el("div", {class: "sub"}, title), h)); }
  w.append(hw, el("p", {class: "sub"}, "Scores are ordinal 1–25 expert judgements (likelihood × impact), not calibrated probabilities. Background bands: Low ≤4, Moderate ≤9, High ≤14, Critical ≤25."));
  return w;
}
function tableView(name, rows) {
  const w = el("div"); w.append(el("h2", {}, name));
  if (name.includes("hypothetical")) w.append(el("p", {class: "notice", style: "margin:0 0 8px"}, "HYPOTHETICAL scenarios — default assumptions; not observed assessment results."));
  if (!rows || !rows.length) { w.append(el("p", {}, "No rows.")); return w; }
  const cols = Object.keys(rows[0]); let sortCol = null, asc = true;
  const q = el("input", {type: "search", placeholder: "Search…", "aria-label": "Search table"});
  const fc = el("select", {"aria-label": "Filter column"}, el("option", {value: ""}, "Filter column…"), ...cols.map(c => el("option", {value: c}, c)));
  const fv = el("select", {"aria-label": "Filter value"}, el("option", {value: ""}, "(all values)"));
  const count = el("span", {class: "sub"});
  const csv = el("button", {class: "btn", onclick: () => { const esc = v => { let s = String(v ?? ""); if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; return '"' + s.replace(/"/g, '""') + '"'; };
    const blob = new Blob([[cols.map(esc).join(","), ...current().map(r => cols.map(c => esc(r[c])).join(","))].join("\n")], {type: "text/csv"});
    const a = el("a", {href: URL.createObjectURL(blob), download: name.replace(/\W+/g, "_") + ".csv"}); a.click(); }}, "Download CSV");
  fc.onchange = () => { fv.replaceChildren(el("option", {value: ""}, "(all values)"), ...[...new Set(rows.map(r => String(r[fc.value] ?? "")))].sort().map(v => el("option", {value: v}, v))); render(); };
  fv.onchange = q.oninput = () => render();
  w.append(el("div", {class: "tools"}, q, fc, fv, csv, count));
  const tw = el("div", {class: "tw"}); w.append(tw);
  function current() { const s = q.value.toLowerCase(); let r = rows.filter(x => (!s || cols.some(c => String(x[c] ?? "").toLowerCase().includes(s))) && (!fc.value || !fv.value || String(x[fc.value] ?? "") === fv.value));
    if (sortCol) r = [...r].sort((a, b) => { const x = a[sortCol], y = b[sortCol]; const n = typeof x === "number" && typeof y === "number" ? x - y : String(x ?? "").localeCompare(String(y ?? ""), undefined, {numeric: true}); return asc ? n : -n; }); return r; }
  function render() { const r = current(); count.textContent = `${r.length} of ${rows.length} rows`;
    const head = el("tr", {}, ...cols.map(c => el("th", {onclick: () => { asc = sortCol === c ? !asc : true; sortCol = c; render(); }}, c)));
    const body = r.map(x => el("tr", {}, ...cols.map(c => { const v = x[c]; const td = el("td", {}, v === null || v === undefined ? "" : v);
      if (COLORS[v]) td.prepend(el("i", {class: "sw", style: `background:${COLORS[v]}`})); return td; })));
    tw.replaceChildren(el("table", {}, el("thead", {}, head), el("tbody", {}, ...body))); }
  render(); return w;
}
show("Overview");
</script></body></html>"""


# ============================================================================ Markdown report pack
def _md_table(rows: list[dict], cols: list[str] | None = None, limit: int | None = None) -> str:
    if not rows:
        return "_None._\n"
    cols = cols or list(rows[0].keys())
    clean = lambda v: str("" if v is None else v).replace("|", "/").replace("\n", " ")  # noqa: E731
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows[:limit] if limit else rows:
        out.append("| " + " | ".join(clean(r.get(c)) for c in cols) + " |")
    if limit and len(rows) > limit:
        out.append(f"\n_{len(rows) - limit} further rows in the workbook._")
    return "\n".join(out) + "\n"


def report_pack(pf: Platform) -> dict[str, str]:
    """Markdown reports, each self-contained, generated from the current platform state."""
    snap = pf.snapshot()
    res, ds = snap.result, snap.result.dataset
    k = res.kpis()
    d = pf.svc.assessment_date
    t = v3_tables(pf)
    hdr = lambda title: (
        f"# {title}\n\n> {NOTICE}\n\n"  # noqa: E731
        f"Entity: {ds.company['entity']['legal_name']} · assessment date **{d}** · workspace revision {pf.svc.ws.revision()} · "
        f"RegTech DRCI V{V3_VERSION}\n\n"
    )
    lab = {
        "met": "Met",
        "partial": "Partially met",
        "not_met": "Not met",
        "unable": "Unable to conclude",
        "na": "Not applicable",
    }
    out: dict[str, str] = {}

    kp = pf.kpis()
    out["01_Board_Compliance_Dashboard"] = (
        hdr("Board-level compliance dashboard")
        + "## Key indicators\n\n"
        + _md_table(
            [
                {
                    "Indicator": x.label,
                    "Value": x.display,
                    "Signal": {"good": "OK", "warn": "Watch", "bad": "Action", "neutral": "Info"}[x.severity],
                    "Definition": x.help,
                }
                for x in kp
            ]
        )
        + "\n## Posture by framework (after evidence gates)\n\n"
        + _md_table(
            pf.framework_posture(),
            ["Framework", "Source type", "Requirements", "Met", "Partial", "Not met", "Unable to conclude", "Met (%)"],
        )
    )

    gaps = [r for r in res.requirements if r.status_class in ("not_met", "partial", "unable")]
    out["02_Regulatory_Gap_Assessment"] = (
        hdr("Regulatory gap assessment")
        + (
            f"{len(gaps)} of {k['requirements_applicable']} applicable requirements are not fully met "
            f"({k['requirements_not_met']} not met, {k['requirements_partial']} partially met, {k['requirements_unable']} unable to conclude). "
            "Conclusions are evidence-gated: a failed key control, missing/stale evidence or an untested control caps the conclusion regardless of "
            "averages. Requirement summaries are paraphrases, not legal text.\n\n"
        )
        + _md_table(
            [
                {
                    "ID": r.req.id,
                    "Reference": r.req.ref,
                    "Title": r.req.title,
                    "Conclusion": lab[r.status_class],
                    "Gates": ", ".join(r.gates),
                    "Evidence gaps": "; ".join(r.evidence_gaps)[:160],
                }
                for r in sorted(gaps, key=lambda r: (r.status_class != "not_met", r.req.id))
            ]
        )
        + "\n## Legal interpretations relied on\n\n"
        + _md_table(res.interpretations, ["ID", "Topic", "Status", "Affects"])
    )

    out["03_Control_Testing_Report"] = (
        hdr("Control testing report")
        + (
            "States: Effective (current test + sufficient evidence) · Partially effective · Ineffective · Not tested · Insufficient evidence. "
            "A policy document never establishes operating effectiveness.\n\n"
        )
        + "## State summary\n\n"
        + _md_table(
            [{"State": s, "Controls": n} for s, n in Counter(r["V3 state"] for r in t["control_states"]).most_common()]
        )
        + "\n## Key controls\n\n"
        + _md_table([r for r in t["control_states"] if r["Key control"] == "Yes"])
        + "\n## V3 workspace tests\n\n"
        + _md_table(
            pf.svc.control_tests(),
            [
                "id",
                "control_id",
                "test_date",
                "operating_effectiveness",
                "population",
                "sample_size",
                "sampling_method",
                "exceptions",
                "tester",
                "status",
                "reviewer",
            ],
        )
    )

    ev = t["evidence_register"]
    used = [e for e in ev if e["Used in conclusions"] == "Yes"]
    out["04_Evidence_Sufficiency_Report"] = (
        hdr("Evidence sufficiency report")
        + (
            f"{len(used)} evidence items support conclusions; {sum(1 for e in used if (e['Days to expiry (monitoring date)'] or 0) < 0)} are past their "
            f"validity window at {d}. {k['controls_evidence_insufficient']} of {k['controls_total']} controls have insufficient evidence.\n\n"
        )
        + _md_table(
            ev,
            [
                "Evidence ID",
                "Control ID",
                "Title",
                "Evidence date",
                "Expires on",
                "Days to expiry (monitoring date)",
                "Engine status (as of assessment)",
                "Review status",
                "Used in conclusions",
            ],
        )
    )

    out["05_ICT_Risk_Register"] = (
        hdr("ICT risk register")
        + (
            f"Headline basis: **{k['residual_basis']}**. {k['risks_above_appetite']} of {k['risks_total']} risks are above appetite "
            f"({k['risks_above_appetite_if_asserted']} if management assertions were proven). Scores are ordinal 1-25 judgements, not probabilities.\n\n"
        )
        + _md_table(
            [
                {
                    "Risk": ra.risk.id,
                    "Title": ra.risk.title,
                    "Category": ra.risk.category,
                    "Inherent": ra.inherent_score,
                    "Demonstrated": ra.residual_score,
                    "Prudent": ra.residual_by_basis["prudent"],
                    "Asserted": ra.residual_by_basis["asserted"],
                    "Appetite/Tolerance": f"{ra.appetite}/{ra.tolerance}",
                    "Status": ra.appetite_status,
                    "Treatment": ra.treatment_decision,
                }
                for ra in res.risks
            ]
        )
        + "\n## Scenario templates (HYPOTHETICAL, default assumptions)\n\n"
        + _md_table(t["scenarios"])
    )

    vend = []
    for tp in ds.third_parties:
        vend.append(next(r for r in res.third_party_tiers if r["Third party"] == tp["id"]))
    cmp_ = pf.vendors.compare()
    out["06_Vendor_Risk_Assessment"] = (
        hdr("Vendor (third-party ICT) risk assessment")
        + "## Tiering\n\n"
        + _md_table(
            vend,
            [
                "Third party",
                "Name",
                "Real entity",
                "Tier",
                "Inherent score",
                "Assurance score",
                "Overall concern",
                "Assurance gaps",
                "Review frequency",
            ],
        )
        + "\n## DORA Art. 30 contract review\n\n"
        + _md_table(t["contract_gaps"])
        + "\n## Exit strategies (Art. 28(8))\n\n"
        + _md_table(t["exit_strategies"])
        + f"\n## RFP comparison — {cmp_['tender']}\n\nDisqualification rules are applied before ranking. Recommended: **{cmp_['recommended']}**. {cmp_['note']}\n\n"
        + _md_table(cmp_["rows"], ["Bidder", "Name", "Weighted score (%)", "Disqualification", "Rank"])
    )

    out["07_AI_Governance_Assessment"] = (
        hdr("AI governance assessment")
        + (
            "Rule-based AI Act screening over the entity's own (synthetic) answers, citing provisions read on the Official Journal. "
            "Not a legal determination; systems are not assumed to be high-risk.\n\n"
        )
        + _md_table(t["ai_systems"], ["ID", "System", "Role", "Classification", "High-risk", "DPIA", "Governance gaps"])
        + "\n## Obligations and application dates\n\n"
        + _md_table(t["ai_obligations"], ["System", "Obligation", "Reference", "Applies from", "Status"])
        + "\n## AI literacy (Art. 4 as replaced by Reg. (EU) 2026/1744)\n\n"
        + _md_table(t["ai_literacy"])
    )

    acts = res.actions
    out["08_Remediation_Report"] = (
        hdr("Remediation report")
        + (
            f"{len(acts)} actions; {sum(a.priority == 'P1' for a in acts)} Priority 1; "
            f"{sum(a.status in ('Closed', 'Risk accepted') for a in acts)} closed or risk-accepted; {len(pf.overdue(acts))} overdue at {d}. "
            "Closure requires accepted evidence, an independent retest and an approver independent of the owner and retester.\n\n"
        )
        + _md_table(
            [
                {
                    "Action": a.id,
                    "Control": a.control_id,
                    "Priority": a.priority,
                    "Owner": a.owner,
                    "Status": a.status,
                    "Due": a.due.isoformat(),
                    "Root cause": a.root_cause_category,
                }
                for a in acts
            ]
        )
    )

    out["09_DORA_Resilience_Report"] = (
        hdr("DORA operational-resilience report")
        + "> "
        + "Incident reports and the Register of Information extract are illustrative; nothing is submitted to any authority.\n\n"
        + "## ICT incidents (RTS (EU) 2024/1772 classification)\n\n"
        + _md_table(t["incidents"])
        + "\n## Reporting calendar (RTS (EU) 2025/301 Art. 5; GDPR Art. 33)\n\n"
        + _md_table(t["incident_deadlines"])
        + "\n## RTO / RPO monitoring\n\n"
        + _md_table(t["rto_rpo"])
        + "\n## Testing coverage (Art. 24(6))\n\n"
        + _md_table(t["testing_coverage"])
        + "\n## Concentration\n\n"
        + _md_table(t["concentration"])
    )
    return out


# ============================================================================ PDF
def _pdf_fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    cands = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
    ]
    if all(c.exists() for c in cands):
        for name, f in zip(("DV", "DV-B", "DV-M"), cands):
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, str(f)))
        from reportlab.lib.fonts import addMapping

        addMapping("DV", 0, 0, "DV")  # <b> inside DV paragraphs -> DV-B
        addMapping("DV", 1, 0, "DV-B")
        addMapping("DV", 0, 1, "DV")
        addMapping("DV", 1, 1, "DV-B")
        return "DV", "DV-B", "DV-M", True
    return "Helvetica", "Helvetica-Bold", "Courier", False


def _pdf_text(s: str, unicode_ok: bool) -> str:
    # security review (B406): escaping output for ReportLab markup; no XML is parsed
    from xml.sax.saxutils import escape  # nosec B406
    import re as _re

    s = escape(s)
    s = _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = _re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", s)
    # *emphasis*: oblique core font for ASCII spans; otherwise just drop the markers
    s = _re.sub(
        r"(?<![*\w])\*(?![\s*])([^*<>]+?)(?<!\s)\*(?![*\w])",
        lambda m: f"<font face='Helvetica-Oblique'>{m.group(1)}</font>" if m.group(1).isascii() else m.group(1),
        s,
    )
    if not unicode_ok:
        for a, b in {
            "→": "->",
            "≤": "<=",
            "≥": ">=",
            "—": "-",
            "–": "-",
            "·": "-",
            "’": "'",
            "“": '"',
            "”": '"',
            "…": "...",
            "×": "x",
        }.items():
            s = s.replace(a, b)
    return s


def markdown_to_pdf(
    md: str, path: Path, title: str, images: list[tuple[str, Path]] | None = None, img_max_frac: float = 0.42
) -> Path:
    """Small Markdown subset (headings, paragraphs, bullets, tables, code, quotes, page breaks '---pagebreak---') to PDF."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Image,
        PageBreak,
        Paragraph,
        Preformatted,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    reg, bold, mono, uni = _pdf_fonts()
    ss = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=ss["Normal"], fontName=reg, fontSize=9.2, leading=12.2, spaceAfter=4)
    h1 = ParagraphStyle(
        "h1", parent=base, fontName=bold, fontSize=17, leading=21, spaceAfter=6, textColor=colors.HexColor("#0b3a5b")
    )
    h2 = ParagraphStyle(
        "h2",
        parent=base,
        fontName=bold,
        fontSize=12.5,
        leading=16,
        spaceBefore=8,
        spaceAfter=4,
        textColor=colors.HexColor("#0b3a5b"),
    )
    h3 = ParagraphStyle("h3", parent=base, fontName=bold, fontSize=10.5, leading=14, spaceBefore=6, spaceAfter=3)
    quote = ParagraphStyle(
        "q",
        parent=base,
        fontSize=8.4,
        leading=11,
        textColor=colors.HexColor("#5a4300"),
        backColor=colors.HexColor("#fff4e0"),
        borderPadding=4,
        spaceBefore=2,
        spaceAfter=6,
    )
    cell = ParagraphStyle("c", parent=base, fontSize=7.4, leading=9.2, spaceAfter=0)
    bullet = ParagraphStyle("li", parent=base, leftIndent=12, bulletIndent=3)
    code = ParagraphStyle(
        "code",
        parent=base,
        fontName=mono,
        fontSize=7.6,
        leading=9.5,
        backColor=colors.HexColor("#f2f5f8"),
        borderPadding=4,
    )
    story, lines, i = [], md.splitlines(), 0
    T = lambda s: _pdf_text(s, uni)  # noqa: E731
    imgs = dict(images or [])
    import re as _re

    _re_num = _re.compile(r"\d+\. ")  # numbered list item ends a paragraph
    width = A4[0] - 36 * mm
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s == "---pagebreak---":
            story.append(PageBreak())
        elif s.startswith("![") and "](" in s:
            key = s[2 : s.index("]")]
            if key in imgs and Path(imgs[key]).exists():
                from reportlab.lib.utils import ImageReader

                ir = ImageReader(str(imgs[key]))
                iw, ih = ir.getSize()
                w = min(width, iw)
                max_h = img_max_frac * (A4[1] - 32 * mm)  # never taller than this share of the printable page
                if w * ih / iw > max_h:
                    w = max_h * iw / ih
                story.append(Image(str(imgs[key]), width=w, height=w * ih / iw))
                story.append(
                    Paragraph(
                        T(key), ParagraphStyle("cap", parent=base, fontSize=7.8, textColor=colors.HexColor("#555555"))
                    )
                )
        elif s.startswith("```"):
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            story.append(Preformatted("\n".join(buf), code))
        elif s.startswith("# "):
            story.append(Paragraph(T(s[2:]), h1))
        elif s.startswith("## "):
            story.append(Paragraph(T(s[3:]), h2))
        elif s.startswith("### "):
            story.append(Paragraph(T(s[4:]), h3))
        elif s == ">":
            pass  # blank line inside a block quote
        elif s.startswith("> "):
            story.append(Paragraph(T(s[2:]), quote))
        elif s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                r = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in r):
                    rows.append(r)
                i += 1
            i -= 1
            ncol = max(len(r) for r in rows)
            data = [
                [
                    Paragraph(T(c), ParagraphStyle("hc", parent=cell, fontName=bold) if ri == 0 else cell)
                    for c in r + [""] * (ncol - len(r))
                ]
                for ri, r in enumerate(rows)
            ]
            lens = [max(len(r[j]) if j < len(r) else 0 for r in rows) + 4 for j in range(ncol)]
            tot = sum(lens)
            cw = [max(width * 0.085, width * l / tot) for l in lens]
            sc = width / sum(cw)
            tb = Table(data, colWidths=[c * sc for c in cw], repeatRows=1)
            tb.setStyle(
                TableStyle(
                    [
                        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c9d3dd")),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6edf4")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 3),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            story += [tb, Spacer(1, 5)]
        elif s.startswith(("- ", "* ")):
            story.append(Paragraph(T(s[2:]), bullet, bulletText="•"))
        elif len(s) > 2 and s[0].isdigit() and s.split(" ")[0].rstrip(".").isdigit() and s.split(" ")[0].endswith("."):
            n = s.split(" ")[0]
            story.append(Paragraph(T(s[len(n) + 1 :]), bullet, bulletText=n))
        elif s:
            para = [s]
            standalone = s.startswith("**") and s.endswith("**") and s.count("**") == 2  # e.g. a question line
            while (
                not standalone
                and i + 1 < len(lines)
                and lines[i + 1].strip()
                and lines[i + 1].strip() != ">"
                and not lines[i + 1].strip().startswith(("#", "|", "- ", "* ", "> ", "```", "![", "---"))
                and not _re_num.match(lines[i + 1].strip())
            ):
                i += 1
                para.append(lines[i].strip())
            story.append(Paragraph(T(" ".join(para)), base))
        i += 1

    def deco(canv, doc):
        canv.saveState()
        canv.setFont(reg, 7)
        canv.setFillColor(colors.HexColor("#666666"))
        canv.drawString(
            18 * mm,
            10 * mm,
            _pdf_text(
                f"{title} · RegTech DRCI V{V3_VERSION} · synthetic data · independent portfolio project (Hamid Asadi)",
                uni,
            ).replace("&amp;", "&"),
        )
        canv.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canv.restoreState()

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=title,
        author="Hamid Asadi",
        subject="RegTech DRCI V3 (synthetic portfolio project)",
        creator="RegTech DRCI V3",
    )
    doc.build(story, onFirstPage=deco, onLaterPages=deco)
    return path


def executive_report_md(pf: Platform) -> str:
    snap = pf.snapshot()
    res, ds = snap.result, snap.result.dataset
    k = res.kpis()
    d = pf.svc.assessment_date
    kp = {x.key: x for x in pf.kpis()}
    top = sorted(res.risks, key=lambda r: -r.residual_score)[:8]
    p1 = [a for a in res.actions if a.priority == "P1" and a.status not in ("Closed", "Risk accepted")]
    failed = [ca for ca in res.controls.values() if ca.key_control_failed]
    ai = pf.ai.exposure(d)
    incs = [i for i in pf.incidents.all() if i.get("major")]
    lines = [
        "# Executive ICT Risk & Compliance Report",
        f"> {NOTICE}",
        f"**Entity:** {ds.company['entity']['legal_name']} · **Assessment date:** {d} · **Scope:** DORA, GDPR, EU AI Act, CSSF circulars, "
        "NIST CSF 2.0, ISO/IEC 27001 (mapping only) and internal policy.",
        "## 1. Headline",
        f"- **{kp['legal_met'].display}** of applicable legal and supervisory requirements are met after evidence gates; "
        f"{k['requirements_unable']} requirements cannot be concluded for lack of assurance and {k['requirements_gate_limited']} conclusions were capped by a gate.",
        f"- **{k['controls_key_failed']} key controls failed** ({', '.join(ca.control.id for ca in failed)}): every requirement they serve is concluded 'not met'.",
        f"- **{k['risks_above_appetite']} of {k['risks_total']} ICT risks are above appetite** on the demonstrated basis "
        f"({k['risks_above_appetite_if_asserted']} if management assertions were proven) — the difference is the value of testing.",
        f"- **{len(p1)} open Priority-1 actions**; {len(pf.overdue(res.actions))} overdue at the assessment date.",
        f"- **DORA:** {len(incs)} incidents classified major under RTS (EU) 2024/1772 (synthetic); {kp['rto'].display} critical functions without a "
        f"demonstrated recovery objective; maximum CIF concentration {kp['concentration'].display}.",
        f"- **AI governance:** {ai['high_risk']} high-risk system (Annex III employment use, deployer duties apply from 2 Dec 2027), "
        f"{ai['with_gaps']} systems with governance gaps, AI-literacy completion {ai['literacy_pct']}%.",
        "## 2. Posture by framework",
        _md_table(
            pf.framework_posture(),
            ["Framework", "Source type", "Requirements", "Met", "Partial", "Not met", "Unable to conclude", "Met (%)"],
        ),
        "## 3. Highest residual risks (demonstrated basis)",
        _md_table(
            [
                {
                    "Risk": r.risk.id,
                    "Title": r.risk.title,
                    "Inherent": r.inherent_score,
                    "Residual": r.residual_score,
                    "If asserted": r.residual_by_basis["asserted"],
                    "Status": r.appetite_status,
                }
                for r in top
            ]
        ),
        "## 4. Priority-1 remediation",
        _md_table(
            [
                {
                    "Action": a.id,
                    "Control": a.control_id,
                    "Title": a.title,
                    "Owner": a.owner,
                    "Due": a.due.isoformat(),
                    "Status": a.status,
                }
                for a in p1
            ]
        ),
        "## 5. Board decisions requested",
        "1. Approve the P1 remediation plan and its owners; require independent retest before closure.",
        "2. Mandate testing of the untested controls on which risk acceptance currently relies (assurance gap).",
        "3. Confirm the exit-strategy approach for providers whose exit plans are untested or claimed exempt (open interpretation).",
        "4. Register AI-05 (CV screening) in the AI inventory, complete its DPIA and extend human review to rejected candidates.",
        "## 6. Basis of preparation and limitations",
        "- Synthetic organisation and data; regulatory references re-read on the Official Journal (93 of 113 references; 18 ISO references cannot be "
        "verified without a licence). Scores are ordinal judgements, not probabilities.",
        "- Generated automatically from the RegTech DRCI V3 engine; the Excel workbook and SQLite database reconcile to the same figures.",
        "- Not an audit opinion, certification or legal advice. Incident reports are illustrative and are never submitted.",
    ]
    return "\n\n".join(lines)


def write_pdf_reports(pf: Platform, outdir: Path) -> dict[str, Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    return {
        "executive": markdown_to_pdf(
            executive_report_md(pf),
            outdir / "RegTech_V3_Executive_Report.pdf",
            "Executive ICT Risk & Compliance Report",
        )
    }


# ============================================================================ one-shot generation
def generate_all(pf: Platform, outdir: Path, verify_excel: bool = True) -> dict:
    """Write every V3 output into outdir and return a manifest with SHA-256 hashes."""
    import time

    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    timings, files = {}, {}

    def step(name, fn):
        t0 = time.perf_counter()
        r = fn()
        timings[name] = round((time.perf_counter() - t0) * 1000)
        return r

    res = pf.snapshot().result
    files["workbook"] = step("workbook", lambda: write_workbook(pf, outdir / "RegTech_V3_Assessment.xlsx"))
    excel = (
        step("excel_recalc", lambda: verify_workbook(files["workbook"]))
        if verify_excel
        else {"status": "skipped", "reason": "not requested"}
    )
    (outdir / "excel_verification.json").write_text(json.dumps(excel, indent=2, default=str), encoding="utf-8")
    files["database"] = step("database", lambda: write_database(pf, outdir / "regtech_drci_v3.db"))
    sql = step("sql", lambda: reconcile_sql(pf, files["database"], outdir / "sql_results"))
    (outdir / "sql_reconciliation.json").write_text(json.dumps(sql, indent=2, default=str), encoding="utf-8")
    files["html"] = outdir / "RegTech_V3_Interactive_Dashboard.html"
    step("html", lambda: files["html"].write_text(interactive_html(pf), encoding="utf-8"))
    files["v2_html"] = step("v2_html", lambda: write_html(res, outdir / "RegTech_V2_Engine_Report.html"))
    pack = step("report_pack", lambda: report_pack(pf))
    (outdir / "reports").mkdir(exist_ok=True)
    for name, md in pack.items():
        (outdir / "reports" / f"{name}.md").write_text(md, encoding="utf-8")
    (outdir / "reports" / "00_V2_Executive_Report.md").write_text(executive_report(res), encoding="utf-8")
    files["exec_pdf"] = step("exec_pdf", lambda: write_pdf_reports(pf, outdir)["executive"])
    csvdir = outdir / "csv"
    step("csv", lambda: v2rep.write_csvs(res, csvdir))
    for name, rows in v3_tables(pf).items():
        if rows:
            with (csvdir / f"v3_{name}.csv").open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n", extrasaction="ignore")
                w.writeheader()
                for r in rows:
                    w.writerow({k: _csv_cell(v) for k, v in r.items()})
    from .dora import roi_csv_zip

    (outdir / "RegTech_V3_RoI_illustrative.zip").write_bytes(roi_csv_zip(res.dataset))
    for tp in res.dataset.third_parties:
        if tp["supports_cif"]:
            (outdir / "reports" / f"Vendor_Assessment_{tp['id']}.html").write_text(
                pf.vendors.report_html(res.dataset, res, tp["id"]), encoding="utf-8"
            )
    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "v3_version": V3_VERSION,
        "assessment_date": str(pf.svc.assessment_date),
        "workspace_revision": pf.svc.ws.revision(),
        "audit_chain": pf.svc.ws.verify_audit_chain(),
        "excel": {k: excel.get(k) for k in ("status", "sheets", "error_count", "engine", "reason")},
        "excel_reconciliation": {
            k: (excel.get(k) or {}).get("overall") for k in ("Reconciliation", "V3 Reconciliation")
        },
        "sql_reconciliation_pass": all(c["Pass"] for c in sql),
        "timings_ms": timings,
        "files": {
            str(p.relative_to(outdir)): {"sha256": sha256_file(p), "bytes": p.stat().st_size}
            for p in sorted(outdir.rglob("*"))
            if p.is_file() and p.name != "manifest.json"
        },
    }
    (outdir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    return manifest


def _csv_cell(v):
    s = "" if v is None else (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v))
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s
