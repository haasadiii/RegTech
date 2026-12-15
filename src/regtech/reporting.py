"""Output writers (V2): CSV, JSON, formula-driven Excel working papers, manifest."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.properties import CalcProperties

from . import PROJECT_NAME, __author__, __version__
from .engine import AssessmentResult
from .mapping import THEME_LABELS

GOOD, WARNING, SERIOUS, CRITICAL, NEUTRAL = "0AAC23", "FBB315", "F18A59", "DC3C3D", "C2C2C2"
RATING_FILL = {"Low": GOOD, "Moderate": WARNING, "High": SERIOUS, "Critical": CRITICAL}
STATUS_FILL = {
    "Compliant": GOOD,
    "Aligned": GOOD,
    "Partially compliant": WARNING,
    "Partially aligned": WARNING,
    "Non-compliant": CRITICAL,
    "Not aligned": CRITICAL,
    "Unable to conclude": SERIOUS,
    "Not applicable": NEUTRAL,
    "Effective": GOOD,
    "Partially effective": WARNING,
    "Weak": SERIOUS,
    "Ineffective": CRITICAL,
    "Not demonstrated": NEUTRAL,
    "Within appetite": GOOD,
    "Above appetite (within tolerance)": WARNING,
    "Outside tolerance": CRITICAL,
    "Available": GOOD,
    "Outdated": WARNING,
    "Missing": CRITICAL,
    "Sufficient": GOOD,
    "Insufficient — outdated": WARNING,
    "Insufficient — missing": CRITICAL,
    "High": CRITICAL,
    "Medium": WARNING,
    "Low": GOOD,
    "P1": CRITICAL,
    "P2": WARNING,
    "P3": GOOD,
    "Pass": GOOD,
    "Fail": CRITICAL,
    "verified_official": GOOD,
    "verified_secondary": WARNING,
    "pending_paragraph": SERIOUS,
    "licensed_text": NEUTRAL,
}
FONT = "Arial"
BLUE = Font(name=FONT, color="0000FF")  # inputs / hardcoded data
BLACK = Font(name=FONT, color="000000")  # formulas
GREEN = Font(name=FONT, color="008000")  # engine values used for reconciliation
HEADER_FILL = PatternFill("solid", fgColor="1F2A44")
HEADER_FONT = Font(name=FONT, bold=True, color="FFFFFF")
THIN = Side(style="thin", color="D9D9D9")
WRAP_COLS = {
    "Requirement summary (paraphrased)",
    "Assessment rationale",
    "Description",
    "Calculation trace",
    "Proposed controls",
    "Associated risks",
    "Test result",
    "Scope note",
    "Status at verification",
    "Applicability rationale",
    "Applicability conditions",
    "Control objective",
    "Required evidence",
    "Likelihood rationale",
    "Cause",
    "Event",
    "Consequence",
    "message",
    "Evidence gaps",
    "Test procedure",
    "Action plan",
    "Root cause (preliminary hypothesis)",
    "Question",
    "Position taken",
    "Resolution path",
    "Why",
    "Due-diligence check",
    "Notes",
    "Note",
    "Priority reason",
}


# =============================================================================
# Tabular views (single source for CSV, Excel and JSON)
# =============================================================================


def tables(res: AssessmentResult) -> dict[str, list[dict]]:
    from .comparison import requirement_comparison, risk_comparison

    ds = res.dataset
    risk_titles = {r.id: r.title for r in ds.risks}
    reqs_by_ctrl: dict[str, list[str]] = {}
    for r in ds.requirements:
        for c in r.controls:
            reqs_by_ctrl.setdefault(c, []).append(r.id)

    controls, evidence = [], []
    for cid, ca in res.controls.items():
        c = ca.control
        controls.append(
            {
                "Control ID": cid,
                "Control": c.name,
                "Description": c.description,
                "Domain": c.domain,
                "Type": c.type,
                "Automation": c.automation,
                "Frequency": c.frequency,
                "Owner": c.owner,
                "Key control": "Yes" if c.key_control else "No",
                "Implementation status": c.implementation_status,
                "Design effectiveness": c.design_effectiveness,
                "Operating effectiveness (last test)": c.operating_effectiveness,
                "Last test date": c.last_test_date.isoformat() if c.last_test_date else "",
                "Operating basis": ca.operating_basis,
                "Maturity level (0-5)": ca.maturity_level,
                "Maturity": ca.maturity_label,
                "Assessed effectiveness": ca.assessed_effectiveness,
                "Evidence sufficiency": ca.evidence_sufficiency,
                "Score — demonstrated": ca.scores["demonstrated"],
                "Score — prudent": ca.scores["prudent"],
                "Score — asserted": ca.scores["asserted"],
                "Key control failed": "Yes" if ca.key_control_failed else "No",
                "Test procedure": c.test_procedure,
                "Test result": c.test_result_note,
                "Requirements served": "; ".join(reqs_by_ctrl.get(cid, [])),
                "Synthetic": "Yes",
            }
        )
        for es in ca.evidence:
            evidence.append(
                {
                    "Evidence ID": es.evidence.id,
                    "Control ID": cid,
                    "Title": es.evidence.title,
                    "Type": es.evidence.evidence_type,
                    "Date": es.evidence.date.isoformat() if es.evidence.date else "",
                    "Age (months)": es.age_months if es.age_months is not None else "",
                    "Validity (months)": es.validity_months,
                    "Status": es.status,
                    "Location": es.evidence.location,
                    "Synthetic": "Yes",
                }
            )
    evidence.sort(key=lambda e: e["Evidence ID"])

    sources = []
    for key, fw in ds.frameworks.items():
        sources.append(
            {
                "Framework": key,
                "Title": fw.title,
                "Category": fw.category,
                "Category meaning": ds.framework_meta["source_categories"][fw.category],
                "Official URL": fw.url,
                "Status at verification": fw.status_on_verification,
                "Scope note": fw.scope_note,
                "Verified on": ds.framework_meta["verified_on"],
            }
        )
        for l2 in fw.raw.get("level2", []):
            sources.append(
                {
                    "Framework": key,
                    "Title": f"{l2['ref']} — {l2['topic']}",
                    "Category": "level2_binding",
                    "Category meaning": ds.framework_meta["source_categories"]["level2_binding"],
                    "Official URL": l2["url"],
                    "Status at verification": "In force",
                    "Scope note": "",
                    "Verified on": ds.framework_meta["verified_on"],
                }
            )
        for circ in fw.raw.get("circulars", []):
            sources.append(
                {
                    "Framework": key,
                    "Title": f"Circular {circ['id']} — {circ['topic']}",
                    "Category": "supervisory_requirement",
                    "Category meaning": ds.framework_meta["source_categories"]["supervisory_requirement"],
                    "Official URL": circ["url"],
                    "Status at verification": "See framework status",
                    "Scope note": "",
                    "Verified on": ds.framework_meta["verified_on"],
                }
            )

    return {
        "requirements": [ra.as_row(risk_titles) for ra in res.requirements],
        "framework_summary": res.framework_summary,
        "theme_crosswalk": res.theme_matrix,
        "requirement_overlaps": res.overlaps,
        "control_coverage": res.coverage,
        "controls": controls,
        "evidence": evidence,
        "risk_register": [ra.as_row() for ra in res.risks],
        "risk_sensitivity": res.sensitivity,
        "testing_priorities": res.testing_priorities,
        "gap_register": res.gaps,
        "remediation_tracker": [a.as_row(ds.as_of) for a in res.actions],
        "third_party_tiering": res.third_party_tiers,
        "technology_due_diligence": res.due_diligence,
        "rfi_question_bank": res.rfi,
        "rfp_evaluation": res.rfp["results"],
        "reference_verification": res.reference_register,
        "legal_interpretations": res.interpretations,
        "v1_v2_requirements": requirement_comparison(res),
        "v1_v2_risks": risk_comparison(res),
        "sources": sources,
        "validation": [i.as_dict() for i in res.issues]
        or [{"level": "INFO", "code": "OK", "message": "No data validation issues."}],
    }


# =============================================================================
# CSV / JSON
# =============================================================================


def write_csvs(res: AssessmentResult, outdir: Path) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, rows in tables(res).items():
        p = outdir / f"{name}.csv"
        with p.open("w", newline="", encoding="utf-8") as fh:
            if rows:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
        paths.append(p)
    return paths


def write_json(res: AssessmentResult, path: Path) -> Path:
    from .comparison import summary

    ds = res.dataset
    payload = {
        "project": PROJECT_NAME,
        "version": __version__,
        "author": __author__,
        "synthetic_data_notice": "All organisational data and findings are synthetic and relate to a FICTIONAL entity. "
        "No legal compliance, audit assurance or real-world control testing is claimed.",
        "entity": ds.company["entity"]["legal_name"],
        "assessment_as_of": ds.as_of.isoformat(),
        "methodology_version": ds.methodology["methodology_version"],
        "kpis": res.kpis(),
        "heat_maps": res.heat_maps(),
        "v1_v2_summary": summary(res),
        "rfp": {k: v for k, v in res.rfp.items() if k != "results"},
        **tables(res),
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return path


# =============================================================================
# Excel helpers
# =============================================================================


def _hdr(ws, row: int, headers: list[str]) -> None:
    for j, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=j, value=h)
        c.fill, c.font = HEADER_FILL, HEADER_FONT
        c.alignment = Alignment(wrap_text=True, vertical="center")


def _widths(ws, widths: dict[str, float]) -> None:
    for col, w in widths.items():
        ws.column_dimensions[col].width = w


def _write_table(
    ws, rows: list[dict], start_row: int = 1, status_cols: tuple[str, ...] = (), set_widths: bool = True
) -> int:
    if not rows:
        ws.cell(row=start_row, column=1, value="(no rows)").font = BLACK
        return start_row + 1
    headers = list(rows[0].keys())
    _hdr(ws, start_row, headers)
    for i, row in enumerate(rows, start_row + 1):
        for j, h in enumerate(headers, 1):
            v = row[h]
            if isinstance(v, (list, dict)):
                v = json.dumps(v, ensure_ascii=False)
            c = ws.cell(row=i, column=j, value=v)
            c.font = BLUE
            c.border = Border(bottom=THIN)
            c.alignment = Alignment(wrap_text=h in WRAP_COLS, vertical="top")
            if (h in status_cols or h in ("Inherent rating", "Residual rating")) and isinstance(v, str):
                fill = STATUS_FILL.get(v) or RATING_FILL.get(v)
                if fill:
                    c.fill = PatternFill("solid", fgColor=fill)
    if set_widths:
        for j, h in enumerate(headers, 1):
            sample = [len(str(r[h])) for r in rows[:200]] + [len(h)]
            ws.column_dimensions[get_column_letter(j)].width = min(
                60 if h in WRAP_COLS else 40, max(10, int(max(sample) * 1.05) + 2)
            )
    return start_row + len(rows) + 1


def _finish(ws, ncols: int, nrows: int) -> None:
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}{nrows + 1}"


RATING_F = 'IF({x}>=Parameters!$B$36,"Effective",IF({x}>=Parameters!$B$37,"Partially effective",IF({x}>=Parameters!$B$38,"Weak","Ineffective")))'


# =============================================================================
# Formula-driven working papers
# =============================================================================


def _parameters_sheet(wb, res) -> None:
    m = res.dataset.methodology
    ce = m["control_effectiveness"]
    ws = wb.create_sheet("Parameters")
    put = lambda r, c, v, f=BLUE: setattr(ws.cell(row=r, column=c, value=v), "font", f)  # noqa: E731
    put(
        1,
        1,
        "Methodology parameters — inputs (blue). Source: config/methodology.yaml v" + m["methodology_version"],
        Font(name=FONT, bold=True),
    )
    put(2, 1, "Assessment as of", BLACK)
    ws["B2"] = res.dataset.as_of
    ws["B2"].number_format = "yyyy-mm-dd"
    ws["B2"].font = BLUE
    rows = {4: "Implementation status", 10: "Design effectiveness", 15: "Operating result (tested)"}
    for r, t in rows.items():
        put(r, 1, t, Font(name=FONT, bold=True))
    for i, (k, v) in enumerate(ce["implementation_factor"].items()):
        put(5 + i, 1, k), put(5 + i, 2, v)
    for i, (k, v) in enumerate(ce["design_factor"].items()):
        put(11 + i, 1, k), put(11 + i, 2, v)
    for i, k in enumerate(["Effective", "Effective with exceptions", "Ineffective"]):
        put(16 + i, 1, k), put(16 + i, 2, ce["operating_factor"][k])
    put(21, 1, "Credit for untested controls", Font(name=FONT, bold=True))
    for i, b in enumerate(["demonstrated", "prudent", "asserted"]):
        put(22 + i, 1, b), put(22 + i, 2, ce["untested_credit"][b])
    put(26, 1, "Max reduction"), put(26, 2, ce["max_reduction"])
    put(27, 1, "Supporting-only factor"), put(27, 2, ce["supporting_only_factor"])
    put(28, 1, "Test validity (months)"), put(28, 2, ce["test_validity_months"])
    put(29, 1, "Relevance weight — primary"), put(29, 2, ce["relevance_weight"]["primary"])
    put(30, 1, "Relevance weight — supporting"), put(30, 2, ce["relevance_weight"]["supporting"])
    put(32, 1, "Compliance threshold — fully met"), put(32, 2, m["compliance"]["thresholds"]["fully_met"])
    put(33, 1, "Compliance threshold — partially met"), put(33, 2, m["compliance"]["thresholds"]["partially_met"])
    put(35, 1, "Control rating thresholds (min score)", Font(name=FONT, bold=True))
    for i, t in enumerate(m["control_effectiveness"]["rating_thresholds"][:3]):
        put(36 + i, 1, t["rating"]), put(36 + i, 2, t["min_score"])
    put(40, 1, "Risk rating bands (max score)", Font(name=FONT, bold=True))
    for i, b in enumerate(m["rating_bands"][:3]):
        put(41 + i, 1, b["rating"]), put(41 + i, 2, b["max_score"])
    put(45, 1, "Evidence validity by frequency (months)", Font(name=FONT, bold=True))
    for i, (k, v) in enumerate(m["compliance"]["frequency_validity_months"].items()):
        put(46 + i, 1, k), put(46 + i, 2, v)
    put(55, 1, "Risk appetite by category", Font(name=FONT, bold=True))
    put(55, 2, "Appetite", Font(name=FONT, bold=True)), put(55, 3, "Tolerance", Font(name=FONT, bold=True))
    for i, (cat, a) in enumerate(m["risk_appetite"]["categories"].items()):
        put(56 + i, 1, cat), put(56 + i, 2, a["appetite"]), put(56 + i, 3, a["tolerance"])
    _widths(ws, {"A": 42, "B": 14, "C": 12})


def _controls_wp(wb, res) -> int:
    ws = wb.create_sheet("Controls WP")
    headers = [
        "Control ID",
        "Control",
        "Key",
        "Type",
        "Frequency",
        "Implementation",
        "Design",
        "Operating (last test)",
        "Last test date",
        "Test age (months)",
        "Operating basis",
        "Impl. factor",
        "Design factor",
        "Op. factor (tested)",
        "Score — demonstrated",
        "Score — asserted",
        "Score — prudent",
        "Assessed effectiveness",
        "Evidence items",
        "Evidence not current",
        "Evidence sufficiency",
        "Key control failed",
        "Engine: demonstrated",
        "Engine: assessed",
        "Engine: evidence",
        "Check",
    ]
    _hdr(ws, 1, headers)
    for i, (cid, ca) in enumerate(res.controls.items(), 2):
        c = ca.control
        vals = [
            cid,
            c.name,
            "Yes" if c.key_control else "No",
            c.type,
            c.frequency,
            c.implementation_status,
            c.design_effectiveness,
            c.operating_effectiveness,
            c.last_test_date,
        ]
        for j, v in enumerate(vals, 1):
            cell = ws.cell(row=i, column=j, value=v)
            cell.font = BLUE
        ws.cell(row=i, column=9).number_format = "yyyy-mm-dd"
        f = {
            "J": f'=IF(I{i}="","",ROUND((Parameters!$B$2-I{i})/30.4375,1))',
            "K": f'=IF(OR(H{i}="Not tested",I{i}=""),"Not tested",IF(J{i}>Parameters!$B$28,"Stale test","Demonstrated"))',
            "L": f"=INDEX(Parameters!$B$5:$B$8,MATCH(F{i},Parameters!$A$5:$A$8,0))",
            "M": f"=INDEX(Parameters!$B$11:$B$13,MATCH(G{i},Parameters!$A$11:$A$13,0))",
            "N": f'=IF(K{i}="Not tested","",INDEX(Parameters!$B$16:$B$18,MATCH(H{i},Parameters!$A$16:$A$18,0)))',
            "O": f'=ROUND(L{i}*M{i}*IF(K{i}="Demonstrated",N{i},Parameters!$B$22),4)',
            "P": f'=ROUND(L{i}*M{i}*IF(K{i}="Not tested",Parameters!$B$24,N{i}),4)',
            "Q": f'=ROUND(L{i}*M{i}*IF(K{i}="Demonstrated",N{i},Parameters!$B$23),4)',
            "R": f'=IF(K{i}="Demonstrated",{RATING_F.format(x=f"O{i}")},IF({RATING_F.format(x=f"P{i}")}="Effective","Not demonstrated",{RATING_F.format(x=f"P{i}")}))',
            "S": f"=COUNTIF('Evidence WP'!$B:$B,A{i})",
            "T": f"=COUNTIFS('Evidence WP'!$B:$B,A{i},'Evidence WP'!$H:$H,\"<>Available\")",
            "U": f'=IF(S{i}=0,"No evidence registered",IF(COUNTIFS(\'Evidence WP\'!$B:$B,A{i},\'Evidence WP\'!$H:$H,"Missing")>0,"Insufficient — missing",IF(T{i}>0,"Insufficient — outdated","Sufficient")))',
            "V": f'=IF(AND(C{i}="Yes",OR(R{i}="Weak",R{i}="Ineffective")),1,0)',
        }
        for col, formula in f.items():
            ws[f"{col}{i}"] = formula
            ws[f"{col}{i}"].font = BLACK
        for col, v in (
            ("W", ca.scores["demonstrated"]),
            ("X", ca.assessed_effectiveness),
            ("Y", ca.evidence_sufficiency),
        ):
            ws[f"{col}{i}"] = v
            ws[f"{col}{i}"].font = GREEN
        ws[f"Z{i}"] = f"=AND(ABS(O{i}-W{i})<0.0001,R{i}=X{i},U{i}=Y{i})"
        ws[f"Z{i}"].font = BLACK
    ws["A1"].comment = Comment(
        "Blue = input data (synthetic); black = formula; green = Python engine value used only for the reconciliation check in column Z.",
        "RegTech DRCI",
    )
    _widths(ws, {"A": 12, "B": 44, "F": 20, "G": 18, "H": 22, "I": 12, "K": 14, "R": 20, "U": 22, "X": 20, "Y": 22})
    n = len(res.controls)
    _finish(ws, len(headers), n)
    return n


def _evidence_wp(wb, res) -> int:
    ws = wb.create_sheet("Evidence WP")
    headers = [
        "Evidence ID",
        "Control ID",
        "Title",
        "Date",
        "Control frequency",
        "Validity (months)",
        "Age (months)",
        "Status",
        "Engine: status",
        "Check",
    ]
    _hdr(ws, 1, headers)
    rows = sorted([(e, cid) for cid, ca in res.controls.items() for e in ca.evidence], key=lambda x: x[0].evidence.id)
    for i, (es, cid) in enumerate(rows, 2):
        for j, v in enumerate([es.evidence.id, cid, es.evidence.title, es.evidence.date], 1):
            ws.cell(row=i, column=j, value=v).font = BLUE
        ws.cell(row=i, column=4).number_format = "yyyy-mm-dd"
        ws[f"E{i}"] = f"=INDEX('Controls WP'!$E:$E,MATCH(B{i},'Controls WP'!$A:$A,0))"
        ws[f"F{i}"] = f"=INDEX(Parameters!$B$46:$B$52,MATCH(E{i},Parameters!$A$46:$A$52,0))"
        ws[f"G{i}"] = f'=IF(D{i}="","",ROUND((Parameters!$B$2-D{i})/30.4375,1))'
        ws[f"H{i}"] = f'=IF(D{i}="","Missing",IF(G{i}>F{i},"Outdated","Available"))'
        ws[f"I{i}"] = es.status
        ws[f"J{i}"] = f"=H{i}=I{i}"
        for col in "EFGHJ":
            ws[f"{col}{i}"].font = BLACK
        ws[f"I{i}"].font = GREEN
    _widths(ws, {"A": 11, "B": 12, "C": 52, "D": 12, "E": 16, "H": 11})
    _finish(ws, len(headers), len(rows))
    return len(rows)


def _requirements_wp(wb, res) -> int:
    from .mapping import LEGAL_CATEGORIES

    # link table
    wl = wb.create_sheet("Req-Control Links")
    _hdr(
        wl,
        1,
        [
            "Requirement ID",
            "Control ID",
            "Demonstrated score",
            "Tested (1/0)",
            "Deficient (1/0)",
            "Key control failed (1/0)",
            "Evidence insufficient (1/0)",
            "Has current evidence (1/0)",
        ],
    )
    r = 2
    for req in res.dataset.requirements:
        for cid in req.controls:
            wl[f"A{r}"], wl[f"B{r}"] = req.id, cid
            wl[f"A{r}"].font = wl[f"B{r}"].font = BLUE
            idx = f"MATCH(B{r},'Controls WP'!$A:$A,0)"
            wl[f"C{r}"] = f"=INDEX('Controls WP'!$O:$O,{idx})"
            wl[f"D{r}"] = f"=IF(INDEX('Controls WP'!$K:$K,{idx})=\"Demonstrated\",1,0)"
            wl[f"E{r}"] = (
                f"=IF(OR(INDEX('Controls WP'!$R:$R,{idx})=\"Partially effective\",INDEX('Controls WP'!$R:$R,{idx})=\"Weak\",INDEX('Controls WP'!$R:$R,{idx})=\"Ineffective\"),1,0)"
            )
            wl[f"F{r}"] = f"=INDEX('Controls WP'!$V:$V,{idx})"
            wl[f"G{r}"] = f"=IF(INDEX('Controls WP'!$U:$U,{idx})=\"Sufficient\",0,1)"
            wl[f"H{r}"] = f"=IF(COUNTIFS('Evidence WP'!$B:$B,B{r},'Evidence WP'!$H:$H,\"Available\")>0,1,0)"
            for col in "CDEFGH":
                wl[f"{col}{r}"].font = BLACK
            r += 1
    _widths(wl, {"A": 16, "B": 13})
    _finish(wl, 8, r - 2)

    ws = wb.create_sheet("Requirements WP")
    headers = [
        "Requirement ID",
        "Framework",
        "Source type",
        "Applicability",
        "Mapped controls",
        "Mean demonstrated score",
        "Key failures",
        "Untested",
        "Deficient",
        "Evidence-insufficient controls",
        "Controls with current evidence",
        "Tested controls",
        "Score-only class",
        "Conclusion class",
        "Conclusion",
        "Engine: conclusion",
        "Check",
    ]
    _hdr(ws, 1, headers)
    fm, pm = "Parameters!$B$32", "Parameters!$B$33"
    for i, ra in enumerate(res.requirements, 2):
        legal = ra.category in LEGAL_CATEGORIES
        for j, v in enumerate(
            [ra.req.id, ra.req.framework, "legal" if legal else "voluntary", ra.req.applicability_status], 1
        ):
            ws.cell(row=i, column=j, value=v).font = BLUE
        L = "'Req-Control Links'"
        f = {
            "E": f"=COUNTIF({L}!$A:$A,A{i})",
            "F": f"=IF(E{i}=0,0,ROUND(AVERAGEIF({L}!$A:$A,A{i},{L}!$C:$C),3))",
            "G": f"=SUMIF({L}!$A:$A,A{i},{L}!$F:$F)",
            "H": f"=E{i}-SUMIF({L}!$A:$A,A{i},{L}!$D:$D)",
            "I": f"=SUMIF({L}!$A:$A,A{i},{L}!$E:$E)",
            "J": f"=SUMIF({L}!$A:$A,A{i},{L}!$G:$G)",
            "K": f"=SUMIF({L}!$A:$A,A{i},{L}!$H:$H)",
            "L": f"=SUMIF({L}!$A:$A,A{i},{L}!$D:$D)",
            "M": f'=IF(F{i}>={fm},"met",IF(F{i}>={pm},"partial","not_met"))',
            "N": f'=IF(D{i}="Not applicable","na",IF(E{i}=0,"not_met",IF(G{i}>0,"not_met",IF(AND(I{i}=0,OR(L{i}=0,K{i}=0)),"unable",IF(AND(M{i}="met",OR(J{i}>0,H{i}>0,I{i}>0)),"partial",M{i})))))',
            "O": f'=IF(N{i}="na","Not applicable",IF(N{i}="unable","Unable to conclude",IF(C{i}="legal",IF(N{i}="met","Compliant",IF(N{i}="partial","Partially compliant","Non-compliant")),IF(N{i}="met","Aligned",IF(N{i}="partial","Partially aligned","Not aligned")))))',
        }
        for col, formula in f.items():
            ws[f"{col}{i}"] = formula
            ws[f"{col}{i}"].font = BLACK
        ws[f"P{i}"] = ra.compliance_status
        ws[f"P{i}"].font = GREEN
        ws[f"Q{i}"] = f"=O{i}=P{i}"
        ws[f"Q{i}"].font = BLACK
    _widths(ws, {"A": 16, "B": 10, "D": 14, "M": 14, "N": 14, "O": 20, "P": 20})
    _finish(ws, len(headers), len(res.requirements))
    return len(res.requirements)


def _risk_wp(wb, res) -> int:
    ds = res.dataset
    wl = wb.create_sheet("Risk-Control Links")
    _hdr(
        wl,
        1,
        [
            "Risk ID",
            "Control ID",
            "Relevance",
            "Weight",
            "Component",
            "Risk-specific override",
            "Score used (demonstrated)",
            "Weighted score",
            "Primary (1/0)",
        ],
    )
    r = 2
    for rk in ds.risks:
        for l in rk.controls:
            wl[f"A{r}"], wl[f"B{r}"], wl[f"C{r}"] = rk.id, l.control_id, l.relevance
            for col in "ABC":
                wl[f"{col}{r}"].font = BLUE
            idx = f"MATCH(B{r},'Controls WP'!$A:$A,0)"
            wl[f"D{r}"] = f'=IF(C{r}="primary",Parameters!$B$29,Parameters!$B$30)'
            wl[f"E{r}"] = (
                f'=IF(OR(INDEX(\'Controls WP\'!$D:$D,{idx})="preventive",INDEX(\'Controls WP\'!$D:$D,{idx})="directive"),"likelihood","impact")'
            )
            if l.score_override is not None:
                wl[f"F{r}"] = l.score_override
                wl[f"F{r}"].font = BLUE
                wl[f"F{r}"].comment = Comment(l.context_note, "RegTech DRCI")
            wl[f"G{r}"] = f"=IF(F{r}<>\"\",F{r},INDEX('Controls WP'!$O:$O,{idx}))"
            wl[f"H{r}"] = f"=D{r}*G{r}"
            wl[f"I{r}"] = f'=IF(C{r}="primary",1,0)'
            for col in "DEGHI":
                wl[f"{col}{r}"].font = BLACK
            r += 1
    _widths(wl, {"A": 9, "B": 13, "E": 12})
    _finish(wl, 9, r - 2)

    ws = wb.create_sheet("Risk WP")
    headers = [
        "Risk ID",
        "Category",
        "Likelihood",
        "Impact fin",
        "Impact ops",
        "Impact reg",
        "Impact dp",
        "Impact rep",
        "Impact (max)",
        "Inherent",
        "Inherent rating",
        "Σw likelihood",
        "Σws likelihood",
        "Primary (lik)",
        "CE likelihood",
        "Σw impact",
        "Σws impact",
        "Primary (imp)",
        "CE impact",
        "Residual L",
        "Residual I",
        "Residual (demonstrated)",
        "Residual rating",
        "Appetite",
        "Tolerance",
        "Appetite status",
        "Engine: residual",
        "Engine: status",
        "Check",
    ]
    _hdr(ws, 1, headers)
    L = "'Risk-Control Links'"
    rating = lambda x: (
        f'IF({x}<=Parameters!$B$41,"Low",IF({x}<=Parameters!$B$42,"Moderate",IF({x}<=Parameters!$B$43,"High","Critical")))'
    )  # noqa: E731
    for i, ra in enumerate(sorted(res.risks, key=lambda a: a.risk.id), 2):
        rk = ra.risk
        vals = [
            rk.id,
            rk.category,
            rk.likelihood,
            rk.impact["financial"],
            rk.impact["operational"],
            rk.impact["regulatory"],
            rk.impact["data_protection"],
            rk.impact["reputational"],
        ]
        for j, v in enumerate(vals, 1):
            ws.cell(row=i, column=j, value=v).font = BLUE
        f = {
            "I": f"=MAX(D{i}:H{i})",
            "J": f"=C{i}*I{i}",
            "K": "=" + rating(f"J{i}"),
            "L": f'=SUMIFS({L}!$D:$D,{L}!$A:$A,A{i},{L}!$E:$E,"likelihood")',
            "M": f'=SUMIFS({L}!$H:$H,{L}!$A:$A,A{i},{L}!$E:$E,"likelihood")',
            "N": f'=SUMIFS({L}!$I:$I,{L}!$A:$A,A{i},{L}!$E:$E,"likelihood")',
            "O": f"=IF(L{i}=0,0,ROUND(M{i}/L{i}*IF(N{i}=0,Parameters!$B$27,1),4))",
            "P": f'=SUMIFS({L}!$D:$D,{L}!$A:$A,A{i},{L}!$E:$E,"impact")',
            "Q": f'=SUMIFS({L}!$H:$H,{L}!$A:$A,A{i},{L}!$E:$E,"impact")',
            "R": f'=SUMIFS({L}!$I:$I,{L}!$A:$A,A{i},{L}!$E:$E,"impact")',
            "S": f"=IF(P{i}=0,0,ROUND(Q{i}/P{i}*IF(R{i}=0,Parameters!$B$27,1),4))",
            "T": f"=ROUND(1+(C{i}-1)*(1-O{i}*Parameters!$B$26),2)",
            "U": f"=ROUND(1+(I{i}-1)*(1-S{i}*Parameters!$B$26),2)",
            "V": f"=ROUND(T{i}*U{i},1)",
            "W": "=" + rating(f"V{i}"),
            "X": f"=INDEX(Parameters!$B$56:$B$64,MATCH(B{i},Parameters!$A$56:$A$64,0))",
            "Y": f"=INDEX(Parameters!$C$56:$C$64,MATCH(B{i},Parameters!$A$56:$A$64,0))",
            "Z": f'=IF(V{i}<=X{i},"Within appetite",IF(V{i}<=Y{i},"Above appetite (within tolerance)","Outside tolerance"))',
        }
        for col, formula in f.items():
            ws[f"{col}{i}"] = formula
            ws[f"{col}{i}"].font = BLACK
        ws[f"AA{i}"], ws[f"AB{i}"] = ra.residual_score, ra.appetite_status
        ws[f"AA{i}"].font = ws[f"AB{i}"].font = GREEN
        ws[f"AC{i}"] = f"=AND(ABS(V{i}-AA{i})<0.051,Z{i}=AB{i})"
        ws[f"AC{i}"].font = BLACK
    _widths(ws, {"A": 8, "B": 20, "K": 12, "W": 12, "Z": 30, "AB": 30})
    _finish(ws, len(headers), len(res.risks))
    return len(res.risks)


def _rfp_wp(wb, res) -> None:
    rfp = res.rfp
    ws = wb.create_sheet("RFP Evaluation")
    ws["A1"] = f"{rfp['tender']} — SYNTHETIC bidders and scores. Scale: {rfp['scale']}. Tie-break: {rfp['tie_break']}."
    ws["A1"].font = Font(name=FONT, bold=True)
    bidders = rfp["results"]
    _hdr(ws, 3, ["Criterion", "Name", "Weight"] + [b["Bidder"] for b in bidders])
    n = len(rfp["criteria"])
    for i, c in enumerate(rfp["criteria"], 4):
        ws[f"A{i}"], ws[f"B{i}"], ws[f"C{i}"] = c["id"], c["name"], c["weight"]
        for j, b in enumerate(bidders):
            ws.cell(row=i, column=4 + j, value=b[c["id"]])
        for col in range(1, 4 + len(bidders)):
            ws.cell(row=i, column=col).font = BLUE
    last = 3 + n
    ws[f"B{last + 1}"], ws[f"C{last + 1}"] = "Weights total", f"=SUM(C4:C{last})"
    labels = [
        "Weighted score (0-5)",
        "Weighted score (%)",
        "Knock-out failures",
        "Qualified",
        "Rank",
        "Engine: %",
        "Check",
    ]
    for k, lab in enumerate(labels):
        ws.cell(row=last + 2 + k, column=2, value=lab).font = Font(name=FONT, bold=True)
    for j, b in enumerate(bidders):
        col = get_column_letter(4 + j)
        r0 = last + 2
        ws[f"{col}{r0}"] = f"=SUMPRODUCT($C$4:$C${last},{col}4:{col}{last})"
        ws[f"{col}{r0 + 1}"] = f"=ROUND(100*{col}{r0}/5,1)"
        ws[f"{col}{r0 + 2}"] = b["Knock-out failures"]
        ws[f"{col}{r0 + 2}"].font = BLUE
        ws[f"{col}{r0 + 3}"] = f'=IF({col}{r0 + 2}="","Yes","No")'
        rng_q = f"$D${r0 + 3}:${get_column_letter(3 + len(bidders))}${r0 + 3}"
        rng_s = f"$D${r0 + 1}:${get_column_letter(3 + len(bidders))}${r0 + 1}"
        ws[f"{col}{r0 + 4}"] = (
            f'=IF({col}{r0 + 3}="No","Disqualified",COUNTIFS({rng_q},"Yes",{rng_s},">"&{col}{r0 + 1})+1)'
        )
        ws[f"{col}{r0 + 5}"] = b["Weighted score (%)"]
        ws[f"{col}{r0 + 5}"].font = GREEN
        ws[f"{col}{r0 + 6}"] = f"=ABS({col}{r0 + 1}-{col}{r0 + 5})<0.05"
    _widths(ws, {"A": 10, "B": 44, "C": 9})


def _reconciliation(wb, res, n_ctrl, n_ev, n_req, n_risk) -> None:
    k = res.kpis()
    ws = wb.create_sheet("Reconciliation", 1)
    ws["A1"] = "Reconciliation: formula results vs Python engine (green = engine value)"
    ws["A1"].font = Font(name=FONT, bold=True, size=12)
    _hdr(ws, 3, ["Check", "Workbook (formula)", "Engine", "Pass"])
    rq = "'Requirements WP'"
    rows = [
        ("Requirements in working paper", f"=COUNTA({rq}!A2:A{n_req + 1})", k["requirements_total"]),
        ("Met (Compliant/Aligned)", f'=COUNTIF({rq}!N2:N{n_req + 1},"met")', k["requirements_met"]),
        ("Partially met", f'=COUNTIF({rq}!N2:N{n_req + 1},"partial")', k["requirements_partial"]),
        ("Not met", f'=COUNTIF({rq}!N2:N{n_req + 1},"not_met")', k["requirements_not_met"]),
        ("Unable to conclude", f'=COUNTIF({rq}!N2:N{n_req + 1},"unable")', k["requirements_unable"]),
        ("Requirement rows matching engine", f"=COUNTIF({rq}!Q2:Q{n_req + 1},TRUE)", n_req),
        ("Control rows matching engine", f"=COUNTIF('Controls WP'!Z2:Z{n_ctrl + 1},TRUE)", n_ctrl),
        ("Evidence rows matching engine", f"=COUNTIF('Evidence WP'!J2:J{n_ev + 1},TRUE)", n_ev),
        ("Risk rows matching engine", f"=COUNTIF('Risk WP'!AC2:AC{n_risk + 1},TRUE)", n_risk),
        ("Key controls failed", f"=SUM('Controls WP'!V2:V{n_ctrl + 1})", k["controls_key_failed"]),
        (
            "Risks above appetite",
            f"=COUNTIF('Risk WP'!Z2:Z{n_risk + 1},\"<>Within appetite\")",
            k["risks_above_appetite"],
        ),
        (
            "Met conclusions with insufficient evidence (must be 0)",
            f'=COUNTIFS({rq}!N2:N{n_req + 1},"met",{rq}!J2:J{n_req + 1},">0")',
            0,
        ),
        (
            "Met conclusions with a failed key control (must be 0)",
            f'=COUNTIFS({rq}!N2:N{n_req + 1},"met",{rq}!G2:G{n_req + 1},">0")',
            0,
        ),
        ("Gaps not covered by a remediation action (must be 0)", len(res.remediation_reconciliation["uncovered"]), 0),
        ("RFP weights total", "=ROUND(SUM('RFP Evaluation'!C4:C10),6)", 1),
    ]
    for i, (name, formula, engine) in enumerate(rows, 4):
        ws[f"A{i}"] = name
        ws[f"B{i}"] = formula
        ws[f"C{i}"] = engine
        ws[f"D{i}"] = f"=B{i}=C{i}"
        ws[f"A{i}"].font = BLACK
        ws[f"B{i}"].font = BLACK
        ws[f"C{i}"].font = GREEN
        ws[f"D{i}"].font = BLACK
    end = 3 + len(rows)
    ws[f"A{end + 2}"] = "Overall"
    ws[f"A{end + 2}"].font = Font(name=FONT, bold=True)
    ws[f"B{end + 2}"] = (
        f'=IF(COUNTIF(D4:D{end},TRUE)={len(rows)},"ALL CHECKS PASS","CHECK FAILURES: "&({len(rows)}-COUNTIF(D4:D{end},TRUE)))'
    )
    ws[f"B{end + 2}"].font = Font(name=FONT, bold=True)
    ws[f"A{end + 4}"] = (
        "The workbook recomputes control scores, evidence status, requirement conclusions (with gates), "
        "residual risk and RFP scores from the blue inputs and the Parameters sheet. Change an input to see the effect."
    )
    _widths(ws, {"A": 58, "B": 22, "C": 12, "D": 8})


def write_excel(res: AssessmentResult, path: Path) -> Path:
    ds = res.dataset
    t = tables(res)
    k = res.kpis()
    wb = Workbook()
    ws = wb.active
    ws.title = "Read Me"
    lines = [
        (PROJECT_NAME + " — V2 working papers", Font(name=FONT, bold=True, size=16)),
        (
            f"Author: {__author__}  |  Version {__version__}  |  Methodology {ds.methodology['methodology_version']}",
            None,
        ),
        (f"Entity: {ds.company['entity']['legal_name']}  |  Assessment as of {ds.as_of.isoformat()}", None),
        ("", None),
        ("SYNTHETIC DATA NOTICE", Font(name=FONT, bold=True, color=CRITICAL)),
        (
            "The entity, its systems, staff, test results, findings, bidders and evidence are fictional. No legal compliance, audit assurance or real-world control testing is claimed.",
            None,
        ),
        (
            "Regulatory summaries are the author's paraphrases; no ISO text is reproduced; control mappings are illustrative. Not legal advice.",
            None,
        ),
        ("", None),
        (
            "Colour code: blue = input data · black = formula · green = Python engine value (reconciliation only)",
            Font(name=FONT, bold=True),
        ),
        (
            "Start with 'Reconciliation' (should read ALL CHECKS PASS once formulas are calculated), then the WP (working-paper) sheets.",
            None,
        ),
        ("", None),
        (
            "Formula working papers: Parameters, Controls WP, Evidence WP, Req-Control Links, Requirements WP, Risk-Control Links, Risk WP, RFP Evaluation",
            None,
        ),
        (
            "Registers: Requirements, Risk Register, Sensitivity, Testing Priorities, Gap Register, Remediation Tracker, Third-Party Tiering,",
            None,
        ),
        (
            "Due Diligence, RFI Questions, Reference Verification, Interpretations, V1 vs V2, Heat Maps, Sources, Validation",
            None,
        ),
    ]
    for i, (txt, font) in enumerate(lines, 1):
        ws.cell(row=i, column=1, value=txt).font = font or BLACK
    ws.column_dimensions["A"].width = 140

    ws = wb.create_sheet("Executive Summary")
    ws.cell(row=1, column=1, value="Key indicators (synthetic)").font = Font(name=FONT, bold=True, size=13)
    kpi_rows = [
        {
            "Indicator": "Applicable requirements fully met",
            "Value": f"{k['requirements_met']} / {k['requirements_applicable']}",
        },
        {
            "Indicator": "Partially met / not met / unable to conclude",
            "Value": f"{k['requirements_partial']} / {k['requirements_not_met']} / {k['requirements_unable']}",
        },
        {"Indicator": "Conclusions limited by a gate", "Value": k["requirements_gate_limited"]},
        {"Indicator": "DORA requirements compliant (%)", "Value": k["dora_met_pct"]},
        {"Indicator": "Key controls failed", "Value": f"{k['controls_key_failed']} of {k['controls_key']}"},
        {"Indicator": "Controls not demonstrated (untested)", "Value": k["controls_not_demonstrated"]},
        {"Indicator": "Controls with insufficient evidence", "Value": k["controls_evidence_insufficient"]},
        {
            "Indicator": "Risks above appetite (demonstrated / if assertions proven)",
            "Value": f"{k['risks_above_appetite']} / {k['risks_above_appetite_if_asserted']}",
        },
        {"Indicator": "Remediation actions (P1)", "Value": f"{k['remediation_actions']} ({k['remediation_p1']})"},
        {
            "Indicator": "Tier 1 third parties / high concern",
            "Value": f"{k['third_parties_tier1']} / {k['third_parties_high_concern']}",
        },
    ]
    r = _write_table(ws, kpi_rows, start_row=2, set_widths=False)
    ws.cell(row=r + 1, column=1, value="Conclusions by framework").font = Font(name=FONT, bold=True, size=13)
    _write_table(ws, res.framework_summary, start_row=r + 2, set_widths=False)
    _widths(ws, {"A": 58, "B": 60, "C": 22, "D": 13, "E": 8, "F": 8, "G": 9, "H": 10, "I": 10, "J": 12, "K": 14})

    _parameters_sheet(wb, res)
    n_ctrl = _controls_wp(wb, res)
    n_ev = _evidence_wp(wb, res)
    n_req = _requirements_wp(wb, res)
    n_risk = _risk_wp(wb, res)
    _rfp_wp(wb, res)
    _reconciliation(wb, res, n_ctrl, n_ev, n_req, n_risk)

    specs = [
        (
            "Requirements",
            "requirements",
            ("Compliance status", "Evidence sufficiency", "Assessed effectiveness (weakest)"),
        ),
        ("Risk Register", "risk_register", ("Appetite status", "Status if assertions were proven")),
        ("Sensitivity", "risk_sensitivity", ()),
        ("Testing Priorities", "testing_priorities", ()),
        ("Gap Register", "gap_register", ("Severity",)),
        ("Remediation Tracker", "remediation_tracker", ("Priority",)),
        ("Third-Party Tiering", "third_party_tiering", ("Overall concern",)),
        ("Due Diligence", "technology_due_diligence", ("Result",)),
        ("RFI Questions", "rfi_question_bank", ()),
        ("Reference Verification", "reference_verification", ("Verification status",)),
        ("Interpretations", "legal_interpretations", ()),
        ("V1 vs V2", "v1_v2_requirements", ("V1 status", "V2 conclusion")),
        ("Theme Crosswalk", "theme_crosswalk", ()),
        ("Requirement Overlaps", "requirement_overlaps", ()),
        ("Control Coverage", "control_coverage", ()),
        ("Sources", "sources", ()),
        ("Validation", "validation", ()),
    ]
    for title, key, status_cols in specs:
        ws = wb.create_sheet(title)
        _write_table(ws, t[key], status_cols=status_cols)
        if t[key]:
            _finish(ws, len(t[key][0]), len(t[key]))

    ws = wb.create_sheet("Heat Maps")
    m = ds.methodology
    col0 = 1
    for name in ("inherent", "residual"):
        grid = res.heat_maps()[name]
        ws.cell(
            row=1,
            column=col0,
            value=f"{name.title()} risk ({'demonstrated basis' if name == 'residual' else 'before controls'})",
        ).font = Font(name=FONT, bold=True)
        for li in range(1, 6):
            c = ws.cell(row=2, column=col0 + li, value=f"L{li} {m['likelihood_scale'][li]['label']}")
            c.font = Font(name=FONT, bold=True)
        for row_i, im in enumerate(range(5, 0, -1)):
            ws.cell(row=3 + row_i, column=col0, value=f"I{im}").font = Font(name=FONT, bold=True)
            for li in range(1, 6):
                rating = next(b["rating"] for b in m["rating_bands"] if li * im <= b["max_score"])
                c = ws.cell(row=3 + row_i, column=col0 + li, value="\n".join(grid[im - 1][li - 1]))
                c.fill = PatternFill("solid", fgColor=RATING_FILL[rating])
                c.font = BLACK
                c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
            ws.row_dimensions[3 + row_i].height = 60
        for j in range(col0, col0 + 6):
            ws.column_dimensions[get_column_letter(j)].width = 14
        col0 += 8

    for sheet in wb.worksheets:
        sheet.page_setup.orientation = "landscape"
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
    wb.calculation = CalcProperties(fullCalcOnLoad=True)
    wb.properties.creator = __author__
    wb.properties.title = PROJECT_NAME
    fixed = datetime.combine(ds.as_of, datetime.min.time())
    wb.properties.created = fixed
    wb.properties.modified = fixed
    wb.save(path)
    return path


# =============================================================================
# Manifest
# =============================================================================


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


BINARY = {".xlsx", ".db", ".pdf"}


def write_manifest(
    res: AssessmentResult, outdir: Path, outputs: list[Path], root: Path, extra: dict | None = None
) -> Path:
    import platform

    import openpyxl
    import yaml

    ds = res.dataset
    manifest = {
        "project": PROJECT_NAME,
        "version": __version__,
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "assessment_as_of": ds.as_of.isoformat(),
        "methodology_version": ds.methodology["methodology_version"],
        "python": platform.python_version(),
        "libraries": {"openpyxl": openpyxl.__version__, "pyyaml": yaml.__version__},
        "inputs": {str(Path(p).resolve().relative_to(root.resolve())): sha256(p) for p in ds.input_files},
        "outputs": {
            str(p.resolve().relative_to(outdir.resolve())): (
                sha256(p) if p.suffix not in BINARY else "binary (not byte-reproducible)"
            )
            for p in outputs
        },
        "kpis": res.kpis(),
        **(extra or {}),
        "reproducibility_note": "CSV, JSON, Markdown and HTML outputs are byte-identical for identical inputs; "
        "the manifest timestamp is the only run-specific field.",
    }
    p = outdir / "run_manifest.json"
    p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def theme_label(code: str) -> str:
    return THEME_LABELS.get(code, code)
