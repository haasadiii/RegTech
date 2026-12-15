"""V1 versus V2 comparison.

The V1 method is re-implemented here, unchanged, so that the comparison runs
on the same data and the same assessment date:

  V1 requirement score = mean(control score with untested = 0.5) x evidence factor
                         (1.00 all available, 0.85 some outdated/missing, 0.60 all missing)
  V1 status            = thresholds 0.75 / 0.40, no gates
  V1 residual          = prudent basis (untested = 0.5)

tests/test_v1_v2_comparison.py checks this re-implementation against the
published V1 outputs (tests/fixtures/v1_reference.json).
"""

from __future__ import annotations

from statistics import mean

from .mapping import GATE_TEXT, LEGAL_CATEGORIES

V1_EVIDENCE_FACTOR = {"all_available": 1.0, "some_outdated_or_missing": 0.85, "all_missing": 0.6, "none": 0.6}

FEATURES = [
    (
        "Compliance conclusion",
        "Mean control score x evidence factor; thresholds only",
        "Ordered gates: design gap, critical key-control failure, no assurance, then caps for evidence, testing and deficiency",
    ),
    (
        "Outdated / missing evidence",
        "Reduced the score by 15% — could still be Compliant (e.g. DORA-09-4D)",
        "Evidence gate: cannot be Compliant/Aligned; Unable to conclude if no current evidence at all",
    ),
    (
        "Failed key control",
        "Averaged with other controls",
        "Critical-control gate: Non-compliant regardless of average",
    ),
    (
        "Untested controls",
        "Half credit (0.5) everywhere",
        "No credit on the headline basis; Unable to conclude when nothing is demonstrated",
    ),
    (
        "Control dimensions",
        "One score and rating",
        "Maturity (0-5), assessed effectiveness, evidence sufficiency and three scores kept separate",
    ),
    (
        "Conclusion categories",
        "Compliant / Partially / Non-compliant",
        "Adds 'Unable to conclude'; records score-only status and gates triggered",
    ),
    (
        "Residual risk basis",
        "Prudent (untested = 0.5)",
        "Demonstrated (untested = 0) headline; prudent and asserted shown as sensitivity",
    ),
    ("Sensitivity analysis", "None", "Untested-credit sweep 0-1 and per-control testing priorities"),
    (
        "Remediation",
        "Gap register only",
        "Tracker with root cause, action plan, owner, due date, independent retest, closure evidence and approval workflow",
    ),
    (
        "Third-party risk",
        "Register fields only",
        "Tiering, assurance scoring, technology due diligence, RFI bank (28 questions), RFP evaluation matrix",
    ),
    (
        "Policies",
        "None",
        "5 generated documents: information security, access control, incident response, AI governance, awareness",
    ),
    ("Data store", "CSV / JSON", "Adds a SQLite database and 11 standalone SQL queries incl. reconciliation checks"),
    (
        "Excel workpapers",
        "Values only",
        "Formula-driven controls, evidence, requirements, risk and RFP sheets with engine reconciliation checks",
    ),
    (
        "Reference verification",
        "Source register",
        "Per-reference verification status and a register of 10 unresolved / resolved interpretations",
    ),
    (
        "Automated tests",
        "46",
        "Expanded suite: gates, missing/outdated evidence, key-control failure, conditional applicability, residual bases, remediation workflow, SQL, Excel recalculation, V1 regression",
    ),
]


def v1_requirement(ra, cas, ds) -> tuple[str, float | None]:
    if ra.req.applicability_status == "Not applicable":
        return "Not applicable", None
    m = ds.methodology["compliance"]
    labels = m["status_labels"]["legal" if ra.category in LEGAL_CATEGORIES else "voluntary"]
    mapped = [cas[c] for c in ra.req.controls if c in cas]
    if not mapped:
        return labels["not_met"], 0.0
    statuses = {e.status for ca in mapped for e in ca.evidence}
    if not statuses or statuses == {"Missing"}:
        f = V1_EVIDENCE_FACTOR["all_missing"]
    elif statuses == {"Available"}:
        f = V1_EVIDENCE_FACTOR["all_available"]
    else:
        f = V1_EVIDENCE_FACTOR["some_outdated_or_missing"]
    score = round(mean(ca.scores["prudent"] for ca in mapped) * f, 3)
    t = m["thresholds"]
    status = (
        labels["met"]
        if score >= t["fully_met"]
        else labels["partial"]
        if score >= t["partially_met"]
        else labels["not_met"]
    )
    return status, score


def _rank(status: str) -> int:
    return {
        "Compliant": 3,
        "Aligned": 3,
        "Partially compliant": 2,
        "Partially aligned": 2,
        "Unable to conclude": 1,
        "Non-compliant": 0,
        "Not aligned": 0,
        "Not applicable": -1,
    }[status]


def requirement_comparison(res) -> list[dict]:
    rows = []
    for ra in res.requirements:
        v1_status, v1_score = v1_requirement(ra, res.controls, res.dataset)
        v2 = ra.compliance_status
        if v1_status == v2:
            change = "Unchanged"
        elif v2 == "Unable to conclude":
            change = "Now 'Unable to conclude' (no demonstrated assurance)"
        elif _rank(v2) < _rank(v1_status):
            change = "Downgraded"
        else:
            change = "Upgraded"
        rows.append(
            {
                "Requirement ID": ra.req.id,
                "Framework": ra.req.framework,
                "V1 status": v1_status,
                "V1 score": v1_score,
                "V2 conclusion": v2,
                "V2 demonstrated score": ra.compliance_score,
                "V2 gates": "; ".join(ra.gates),
                "Change": change,
                "Why": (
                    "; ".join(GATE_TEXT[g] for g in ra.gates)
                    if ra.gates
                    else "Demonstrated-score basis: untested controls earn no credit"
                )
                if change != "Unchanged"
                else "",
            }
        )
    return rows


def risk_comparison(res) -> list[dict]:
    rows = []
    for ra in sorted(res.risks, key=lambda r: r.risk.id):
        app = (ra.appetite, ra.tolerance)
        v1 = ra.residual_by_basis["prudent"]
        v1_status = (
            "Within appetite"
            if v1 <= app[0]
            else "Above appetite (within tolerance)"
            if v1 <= app[1]
            else "Outside tolerance"
        )
        rows.append(
            {
                "Risk ID": ra.risk.id,
                "Category": ra.risk.category,
                "V1 residual (prudent)": v1,
                "V1 status": v1_status,
                "V2 residual (demonstrated)": ra.residual_score,
                "V2 status": ra.appetite_status,
                "V2 residual if assertions proven": ra.residual_by_basis["asserted"],
                "Change": "Unchanged" if v1_status == ra.appetite_status else f"{v1_status} -> {ra.appetite_status}",
            }
        )
    return rows


def summary(res) -> dict:
    req = requirement_comparison(res)
    rk = risk_comparison(res)
    count = lambda rows, key, val: sum(1 for r in rows if r[key] == val)  # noqa: E731
    v1_met = sum(1 for r in req if r["V1 status"] in ("Compliant", "Aligned"))
    v2_met = sum(1 for r in req if r["V2 conclusion"] in ("Compliant", "Aligned"))
    return {
        "requirements_changed": sum(1 for r in req if r["Change"] != "Unchanged"),
        "downgraded": count(req, "Change", "Downgraded"),
        "now_unable": sum(1 for r in req if r["Change"].startswith("Now")),
        "upgraded": count(req, "Change", "Upgraded"),
        "v1_met": v1_met,
        "v2_met": v2_met,
        "v1_risks_above_appetite": sum(1 for r in rk if r["V1 status"] != "Within appetite"),
        "v2_risks_above_appetite": sum(1 for r in rk if r["V2 status"] != "Within appetite"),
        "risks_status_changed": sum(1 for r in rk if r["Change"] != "Unchanged"),
        "reviewer_cases": {
            rid: next(r for r in req if r["Requirement ID"] == rid) for rid in ("DORA-09-4D", "GDPR-32", "ISO-A.8.24")
        },
    }


def comparison_markdown(res, n_tests: int | None = None) -> str:
    s = summary(res)
    req = requirement_comparison(res)
    rk = risk_comparison(res)
    lines = [
        "# RegTech DRCI — V1 versus V2",
        "",
        "Same synthetic dataset and assessment date (14 Dec 2026). Differences come from methodology only.",
        "",
        "## Reviewer findings on V1",
        "",
        "| Requirement | V1 status (score) | V2 conclusion | V2 gates | Why |",
        "|---|---|---|---|---|",
    ]
    for rid, r in s["reviewer_cases"].items():
        lines.append(
            f"| {rid} | {r['V1 status']} ({r['V1 score']}) | {r['V2 conclusion']} | {r['V2 gates']} | {r['Why']} |"
        )
    lines += [
        "",
        "## Headline numbers",
        "",
        "| Measure | V1 | V2 |",
        "|---|---|---|",
        f"| Requirements fully met (Compliant/Aligned) | {s['v1_met']} | {s['v2_met']} |",
        f"| Requirement conclusions changed | — | {s['requirements_changed']} (downgraded {s['downgraded']}, now unable to conclude {s['now_unable']}, upgraded {s['upgraded']}) |",
        f"| Risks above appetite | {s['v1_risks_above_appetite']} (prudent basis) | {s['v2_risks_above_appetite']} (demonstrated basis) |",
        f"| Risk appetite statuses changed | — | {s['risks_status_changed']} |",
        "",
        "## Method and feature changes",
        "",
        "| Area | V1 | V2 |",
        "|---|---|---|",
    ]
    for area, v1, v2 in FEATURES:
        if area == "Automated tests" and n_tests:
            v2 = str(n_tests)
        lines.append(f"| {area} | {v1} | {v2} |")
    lines += [
        "",
        "## Requirement conclusions that changed",
        "",
        "| Requirement | V1 | V2 | Gates | Change |",
        "|---|---|---|---|---|",
    ]
    for r in req:
        if r["Change"] != "Unchanged":
            lines.append(
                f"| {r['Requirement ID']} | {r['V1 status']} | {r['V2 conclusion']} | {r['V2 gates']} | {r['Change']} |"
            )
    lines += [
        "",
        "## Risk appetite status",
        "",
        "| Risk | V1 residual | V1 status | V2 residual | V2 status | If assertions proven |",
        "|---|---|---|---|---|---|",
    ]
    for r in rk:
        lines.append(
            f"| {r['Risk ID']} | {r['V1 residual (prudent)']} | {r['V1 status']} | {r['V2 residual (demonstrated)']} | {r['V2 status']} | {r['V2 residual if assertions proven']} |"
        )
    lines += [
        "",
        "*All organisational data is synthetic. No real control testing, audit assurance or legal compliance is claimed.*",
        "",
    ]
    return "\n".join(lines)
