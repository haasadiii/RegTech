"""Regulatory mapping engine.

* Derives implementation and compliance status for every requirement from the
  effectiveness of its mapped controls and the freshness of their evidence.
* Builds the cross-framework crosswalk (thematic and shared-control overlaps).
* Produces a gap register.

Two kinds of statement are kept apart on purpose:
  - the *obligation* (what the cited provision requires, paraphrased), and
  - the *control mapping* (how the fictional entity chose to meet it), which is
    always flagged as an illustrative mapping, never as a legal requirement.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from statistics import mean
from typing import Optional

from .controls import AVAILABLE, MISSING, OUTDATED, ControlAssessment
from .models import Dataset, Requirement

LEGAL_CATEGORIES = {"legal_requirement", "level2_binding", "supervisory_requirement", "internal_policy"}

OBLIGATION_NATURE = {
    "legal_requirement": "Exact legal obligation (cited article; summary paraphrased)",
    "level2_binding": "Exact Level 2 obligation (cited RTS/ITS; summary paraphrased)",
    "supervisory_requirement": "National supervisory requirement (CSSF circular; summary paraphrased)",
    "voluntary_framework": "Voluntary framework outcome (adopted internally)",
    "voluntary_standard": "Voluntary standard topic (no ISO text reproduced)",
    "internal_policy": "Internal policy requirement (synthetic)",
}
MAPPING_BASIS = "Illustrative control mapping (author's analysis; not prescribed by the source)"

THEME_LABELS = {
    "GOV": "Governance & accountability",
    "RMF": "ICT risk management framework",
    "AUDIT": "Independent audit & review",
    "ASSET": "Asset & data inventory",
    "RISK-ASSESS": "Risk assessment",
    "IAM": "Identity & access management",
    "PROTECT": "Data protection & cryptography",
    "VULN": "Vulnerability, patch & configuration",
    "CHANGE": "Change management",
    "DETECT": "Logging, monitoring & detection",
    "INCIDENT": "Incident management",
    "REPORTING": "Regulatory incident / breach reporting",
    "LEARN": "Lessons learned",
    "BCM": "Business continuity & DR",
    "BACKUP": "Backup & restore",
    "COMMS": "Crisis & stakeholder communication",
    "TESTING": "Resilience & security testing",
    "TPRM": "Third-party ICT risk",
    "CONTRACT": "Contractual provisions",
    "CONCENTRATION": "Concentration risk",
    "AWARENESS": "Awareness & training",
    "PRIVACY-GOV": "Privacy governance",
    "DPIA": "Impact assessment (DPIA)",
    "TRANSFER": "International data transfers",
    "AI-GOV": "AI governance",
    "AI-LITERACY": "AI literacy",
}


GATE_TEXT = {
    "DESIGN_GAP": "No control mapped to an applicable requirement (design gap).",
    "CRITICAL_CONTROL": "A mapped KEY control failed (assessed Weak or Ineffective); averaging cannot offset it.",
    "NO_ASSURANCE": "Assurance is insufficient to conclude: either no mapped control has a current operating-effectiveness test, or none has current evidence; no deficiency is evident.",
    "EVIDENCE_CAP": "Required evidence is outdated or missing for at least one mapped control.",
    "TESTING_CAP": "Operating effectiveness is not demonstrated for at least one mapped control.",
    "DEFICIENCY_CAP": "At least one mapped control is assessed below Effective.",
}
EFFECTIVENESS_ORDER = ["Ineffective", "Weak", "Partially effective", "Not demonstrated", "Effective"]


@dataclass
class RequirementAssessment:
    req: Requirement
    framework_title: str
    category: str
    obligation_nature: str
    owner: str
    frequency: str
    implementation_status: str
    # --- V2: four separated dimensions -------------------------------------
    maturity_min: Optional[int]
    maturity_mean: Optional[float]
    effectiveness_summary: str  # worst assessed effectiveness of mapped controls
    evidence_sufficiency: str  # Sufficient | Insufficient | No evidence | n/a
    compliance_score: Optional[float]  # demonstrated basis
    asserted_score: Optional[float]
    baseline_status: str  # score-only status before gates
    compliance_status: str  # regulatory assessment conclusion (after gates)
    status_class: str  # met | partial | not_met | unable | na
    gates: list[str] = field(default_factory=list)
    testing_gap: bool = False
    evidence_gaps: list[str] = field(default_factory=list)
    control_details: list[dict] = field(default_factory=list)
    rationale: str = ""

    def as_row(self, risk_titles: dict[str, str]) -> dict:
        r = self.req
        return {
            "Requirement ID": r.id,
            "Framework": r.framework,
            "Reference": r.ref,
            "Title": r.title,
            "Source category": self.category,
            "Obligation nature": self.obligation_nature,
            "Official source URL": r.source_url,
            "Level 2 / related acts": "; ".join(r.level2),
            "Requirement summary (paraphrased)": r.summary,
            "Applicability": r.applicability_status,
            "Applicability conditions": r.applicability_condition,
            "Applicability rationale": r.applicability_rationale,
            "Associated risks": "; ".join(f"{k} {risk_titles.get(k, '')}" for k in r.risks),
            "Control objective": r.objective,
            "Proposed controls": "; ".join(f"{d['id']} {d['name']}" for d in self.control_details),
            "Key controls": "; ".join(d["id"] for d in self.control_details if d["key"]),
            "Mapping basis": MAPPING_BASIS if r.controls else "",
            "Required evidence": r.evidence_required,
            "Control owner": self.owner,
            "Assessment frequency": self.frequency,
            "Implementation status": self.implementation_status,
            "Control maturity (min, 0-5)": self.maturity_min,
            "Control maturity (mean)": self.maturity_mean,
            "Assessed effectiveness (weakest)": self.effectiveness_summary,
            "Evidence sufficiency": self.evidence_sufficiency,
            "Demonstrated score": self.compliance_score,
            "Asserted score": self.asserted_score,
            "Score-only status (before gates)": self.baseline_status,
            "Gates triggered": "; ".join(self.gates),
            "Compliance status": self.compliance_status,
            "Testing gap": "Yes" if self.testing_gap else "No",
            "Evidence gaps": "; ".join(self.evidence_gaps),
            "Assessment rationale": self.rationale,
            "Themes": "; ".join(r.themes),
        }


def _implementation_status(cas: list[ControlAssessment]) -> str:
    statuses = [c.control.implementation_status for c in cas]
    if not statuses:
        return "No control mapped"
    if all(s == "Implemented" for s in statuses):
        return "Implemented"
    if any(s in ("Implemented", "Partially implemented") for s in statuses):
        return "Partially implemented"
    return "Not implemented"


def _label(cls: str, labels: dict) -> str:
    return {
        "met": labels["met"],
        "partial": labels["partial"],
        "not_met": labels["not_met"],
        "unable": labels["unable"],
    }[cls]


def assess_requirement(req: Requirement, ds: Dataset, cas: dict[str, ControlAssessment]) -> RequirementAssessment:
    """Form the regulatory assessment conclusion through ordered gates.

    Order: (0) not applicable -> (1) design gap -> (2) critical key-control failure
    -> (3) no assurance -> (4) score baseline -> (5) caps (evidence, testing,
    deficiency) that can only LOWER a conclusion. Averages never override a gate.
    """
    m = ds.methodology["compliance"]
    g = m["gates"]
    fw = ds.frameworks[req.framework]
    legal = fw.category in LEGAL_CATEGORIES
    labels = m["status_labels"]["legal" if legal else "voluntary"]
    mapped = [cas[c] for c in req.controls if c in cas]
    first = mapped[0].control if mapped else None
    owner = req.owner or (first.owner if first else "Unassigned")
    frequency = req.frequency or (first.frequency if first else "Annual")

    details = [
        {
            "id": ca.control.id,
            "name": ca.control.name,
            "key": ca.key_control,
            "score": ca.score,
            "asserted": ca.scores["asserted"],
            "rating": ca.assessed_effectiveness,
            "tested": ca.tested,
            "maturity": ca.maturity_level,
            "evidence": ca.evidence_sufficiency,
            "implementation": ca.control.implementation_status,
        }
        for ca in mapped
    ]
    common = dict(
        req=req,
        framework_title=fw.title,
        category=fw.category,
        obligation_nature=OBLIGATION_NATURE[fw.category],
        owner=owner,
        frequency=frequency,
        control_details=details,
    )

    if req.applicability_status == "Not applicable":
        return RequirementAssessment(
            **common,
            implementation_status="Not applicable",
            maturity_min=None,
            maturity_mean=None,
            effectiveness_summary="n/a",
            evidence_sufficiency="n/a",
            compliance_score=None,
            asserted_score=None,
            baseline_status="Not applicable",
            compliance_status="Not applicable",
            status_class="na",
            rationale=f"Not applicable: {req.applicability_rationale}",
        )
    if not mapped:
        gates = ["DESIGN_GAP"] if g["design_gap"] else []
        return RequirementAssessment(
            **common,
            implementation_status="No control mapped",
            maturity_min=0,
            maturity_mean=0.0,
            effectiveness_summary="No control",
            evidence_sufficiency="No evidence",
            compliance_score=0.0,
            asserted_score=0.0,
            baseline_status=labels["not_met"],
            compliance_status=labels["not_met"],
            status_class="not_met",
            gates=gates,
            testing_gap=True,
            rationale=GATE_TEXT["DESIGN_GAP"],
        )

    demo = round(mean(ca.scores[m["score_basis"]] for ca in mapped), 3)
    asserted = round(mean(ca.scores["asserted"] for ca in mapped), 3)
    t = m["thresholds"]
    baseline = "met" if demo >= t["fully_met"] else "partial" if demo >= t["partially_met"] else "not_met"

    untested = [ca.control.id for ca in mapped if not ca.tested]
    deficient = [ca.control.id for ca in mapped if ca.deficient]
    key_failed = [ca.control.id for ca in mapped if ca.key_control_failed]
    ev_bad = [ca.control.id for ca in mapped if not ca.evidence_sufficient]
    ev_items = [e for ca in mapped for e in ca.evidence]
    ev_gaps = [f"{e.evidence.id} {e.status.lower()}" for e in ev_items if e.status != AVAILABLE]
    no_demo = all(not ca.tested for ca in mapped)
    no_ev = all(not any(e.status == AVAILABLE for e in ca.evidence) for ca in mapped)

    gates: list[str] = []
    if g["critical_control"] and key_failed:
        cls = "not_met"
        gates.append("CRITICAL_CONTROL")
    elif g["no_assurance"] and not deficient and (no_demo or no_ev):
        cls = "unable"
        gates.append("NO_ASSURANCE")
    else:
        cls = baseline
        if cls == "met":
            if g["evidence_cap"] and ev_bad:
                gates.append("EVIDENCE_CAP")
            if g["testing_cap"] and untested:
                gates.append("TESTING_CAP")
            if g["deficiency_cap"] and deficient:
                gates.append("DEFICIENCY_CAP")
            if gates:
                cls = "partial"

    worst = min((ca.assessed_effectiveness for ca in mapped), key=EFFECTIVENESS_ORDER.index)
    suff = "Sufficient" if not ev_bad else "Insufficient"
    parts = [
        "Controls: "
        + ", ".join(
            f"{d['id']}{' [KEY]' if d['key'] else ''} {d['rating'].lower()} (demonstrated {d['score']:.2f}, maturity {d['maturity']}, evidence {d['evidence'].lower()})"
            for d in details
        )
        + ".",
        f"Mean demonstrated score {demo:.2f} (asserted {asserted:.2f}) -> score-only status {_label(baseline, labels)}.",
    ]
    for gate in gates:
        parts.append(f"Gate {gate}: {GATE_TEXT[gate]}")
    if key_failed:
        parts.append("Failed key control(s): " + ", ".join(key_failed) + ".")
    if untested:
        parts.append("Not demonstrated (untested): " + ", ".join(untested) + ".")
    if ev_gaps:
        parts.append("Evidence gaps: " + ", ".join(ev_gaps) + ".")
    for cid in deficient:
        parts.append(f"{cid} finding: {ds.controls[cid].test_result_note}")
    if req.applicability_status == "Conditional":
        parts.append(f"Conditional applicability: {req.applicability_rationale}")
    parts.append(f"Conclusion: {_label(cls, labels)}.")

    return RequirementAssessment(
        **common,
        implementation_status=_implementation_status(mapped),
        maturity_min=min(ca.maturity_level for ca in mapped),
        maturity_mean=round(mean(ca.maturity_level for ca in mapped), 2),
        effectiveness_summary=worst,
        evidence_sufficiency=suff,
        compliance_score=demo,
        asserted_score=asserted,
        baseline_status=_label(baseline, labels),
        compliance_status=_label(cls, labels),
        status_class=cls,
        gates=gates,
        testing_gap=bool(untested),
        evidence_gaps=ev_gaps,
        rationale=" ".join(parts),
    )


def assess_requirements(ds: Dataset, cas: dict[str, ControlAssessment]) -> list[RequirementAssessment]:
    return [assess_requirement(r, ds, cas) for r in ds.requirements]


# --------------------------------------------------------------------------- crosswalk


def theme_matrix(ds: Dataset) -> list[dict]:
    """Theme x framework matrix of requirement IDs (illustrative thematic crosswalk)."""
    fws = list(ds.frameworks)
    by_theme: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for r in ds.requirements:
        for t in r.themes:
            by_theme[t][r.framework].append(r.id)
    rows = []
    for theme in sorted(by_theme, key=lambda t: list(THEME_LABELS).index(t) if t in THEME_LABELS else 99):
        row = {"Theme": theme, "Theme label": THEME_LABELS.get(theme, theme)}
        for fw in fws:
            row[fw] = ", ".join(by_theme[theme].get(fw, []))
        row["Frameworks covering"] = sum(1 for fw in fws if by_theme[theme].get(fw))
        rows.append(row)
    return rows


def requirement_overlaps(ds: Dataset) -> list[dict]:
    """Pairs of requirements from DIFFERENT frameworks that share a theme and at
    least one control. Strength = Jaccard similarity of their control sets."""
    reqs = [r for r in ds.requirements if r.controls]
    rows = []
    for a, b in combinations(reqs, 2):
        if a.framework == b.framework:
            continue
        shared_themes = sorted(set(a.themes) & set(b.themes))
        shared_ctrls = sorted(set(a.controls) & set(b.controls))
        if not shared_themes or not shared_ctrls:
            continue
        jac = len(shared_ctrls) / len(set(a.controls) | set(b.controls))
        strength = "Strong" if jac >= 0.67 else "Moderate" if jac >= 0.34 else "Partial"
        rows.append(
            {
                "Requirement A": a.id,
                "Framework A": a.framework,
                "Requirement B": b.id,
                "Framework B": b.framework,
                "Shared themes": "; ".join(shared_themes),
                "Shared controls": "; ".join(shared_ctrls),
                "Overlap (Jaccard)": round(jac, 2),
                "Overlap strength": strength,
                "Mapping basis": "Illustrative (shared theme + shared control); not an official mapping",
            }
        )
    rows.sort(key=lambda r: (-r["Overlap (Jaccard)"], r["Requirement A"], r["Requirement B"]))
    return rows


def control_coverage(ds: Dataset, cas: dict[str, ControlAssessment]) -> list[dict]:
    """'Test once, comply many': requirements and risks served by each control."""
    fws = list(ds.frameworks)
    rows = []
    for cid, ca in cas.items():
        row = {
            "Control ID": cid,
            "Control": ca.control.name,
            "Owner": ca.control.owner,
            "Effectiveness": ca.rating,
            "Score": ca.score,
        }
        total = 0
        for fw in fws:
            ids = [r.id for r in ds.requirements if r.framework == fw and cid in r.controls]
            row[fw] = len(ids)
            total += len(ids)
        row["Requirements served"] = total
        row["Frameworks served"] = sum(1 for fw in fws if row[fw])
        row["Risks mitigated"] = len([rk for rk in ds.risks if any(l.control_id == cid for l in rk.controls)])
        rows.append(row)
    rows.sort(key=lambda r: (-r["Requirements served"], r["Control ID"]))
    return rows


# --------------------------------------------------------------------------- gaps


def gap_register(ds: Dataset, ras: list[RequirementAssessment], cas: dict[str, ControlAssessment]) -> list[dict]:
    """Requirement, control, control-exception and evidence gaps."""
    gaps: list[dict] = []
    reqs_by_control: dict[str, list[str]] = defaultdict(list)
    for r in ds.requirements:
        for c in r.controls:
            reqs_by_control[c].append(r.id)
    risks_by_control = {
        cid: "; ".join(rk.id for rk in ds.risks if any(l.control_id == cid for l in rk.controls)) for cid in cas
    }

    for ra in ras:
        if ra.status_class in ("partial", "not_met", "unable"):
            legal = ra.category in LEGAL_CATEGORIES
            if ra.status_class == "not_met":
                sev = "High" if legal else "Medium"
            elif ra.status_class == "unable":
                sev = "Medium" if legal else "Low"
            else:
                sev = "Medium" if legal else "Low"
            if "CRITICAL_CONTROL" in ra.gates:
                sev = "High"
            gaps.append(
                {
                    "Gap type": "Requirement",
                    "Reference": ra.req.id,
                    "Framework": ra.req.framework,
                    "Description": f"{ra.req.title}: {ra.compliance_status}"
                    + (f" (gates: {', '.join(ra.gates)})" if ra.gates else "")
                    + f"; demonstrated score {ra.compliance_score:.2f}",
                    "Severity": sev,
                    "Owner": ra.owner,
                    "Linked risks": "; ".join(ra.req.risks),
                    "Linked requirements": ra.req.id,
                    "Linked controls": "; ".join(ra.req.controls),
                }
            )
    for cid, ca in cas.items():
        c = ca.control
        problems = []
        if c.implementation_status != "Implemented":
            problems.append(f"implementation: {c.implementation_status}")
        if c.design_effectiveness != "Effective":
            problems.append(f"design: {c.design_effectiveness}")
        if c.operating_effectiveness == "Ineffective":
            problems.append("operating: Ineffective")
        if not ca.tested:
            problems.append(f"operating effectiveness {ca.operating_basis.lower()}")
        if problems:
            if ca.key_control_failed:
                sev = "High"
            elif ca.assessed_effectiveness in ("Weak", "Ineffective"):
                sev = "High"
            elif ca.key_control or ca.assessed_effectiveness == "Partially effective":
                sev = "Medium"
            else:
                sev = "Low"
            gaps.append(
                {
                    "Gap type": "Control",
                    "Reference": cid,
                    "Framework": "",
                    "Description": f"{c.name}{' [KEY]' if ca.key_control else ''} — {'; '.join(problems)}. {c.test_result_note}",
                    "Severity": sev,
                    "Owner": c.owner,
                    "Linked risks": risks_by_control[cid],
                    "Linked requirements": "; ".join(reqs_by_control.get(cid, [])),
                    "Linked controls": cid,
                }
            )
        elif c.operating_effectiveness == "Effective with exceptions":
            gaps.append(
                {
                    "Gap type": "Control exception",
                    "Reference": cid,
                    "Framework": "",
                    "Description": f"{c.name}{' [KEY]' if ca.key_control else ''} — test exceptions: {c.test_result_note}",
                    "Severity": "Medium" if ca.key_control else "Low",
                    "Owner": c.owner,
                    "Linked risks": risks_by_control[cid],
                    "Linked requirements": "; ".join(reqs_by_control.get(cid, [])),
                    "Linked controls": cid,
                }
            )
        for es in ca.evidence:
            if es.status in (OUTDATED, MISSING):
                gaps.append(
                    {
                        "Gap type": "Evidence",
                        "Reference": es.evidence.id,
                        "Framework": "",
                        "Description": f"{es.evidence.title} ({cid}) is {es.status.lower()}"
                        + (
                            f": {es.age_months} months old vs {es.validity_months}-month validity"
                            if es.status == OUTDATED
                            else ""
                        ),
                        "Severity": "Medium" if (es.status == MISSING or ca.key_control) else "Low",
                        "Owner": c.owner,
                        "Linked risks": "",
                        "Linked requirements": "; ".join(reqs_by_control.get(cid, [])),
                        "Linked controls": cid,
                    }
                )
    order = {"High": 0, "Medium": 1, "Low": 2}
    type_order = {"Requirement": 0, "Control": 1, "Control exception": 2, "Evidence": 3}
    gaps.sort(key=lambda g: (order[g["Severity"]], type_order[g["Gap type"]], g["Reference"]))
    out = []
    for i, g in enumerate(gaps, 1):
        out.append({"Gap ID": f"GAP-{i:03d}", **g})
    return out


def framework_summary(ds: Dataset, ras: list[RequirementAssessment]) -> list[dict]:
    rows = []
    for key, fw in ds.frameworks.items():
        sub = [ra for ra in ras if ra.req.framework == key]
        if not sub:
            continue
        scored = [ra.compliance_score for ra in sub if ra.compliance_score is not None]
        count = lambda c: sum(1 for ra in sub if ra.status_class == c)  # noqa: E731
        rows.append(
            {
                "Framework": key,
                "Title": fw.title,
                "Category": fw.category,
                "Requirements": len(sub),
                "Met": count("met"),
                "Partial": count("partial"),
                "Not met": count("not_met"),
                "Unable to conclude": count("unable"),
                "Not applicable": count("na"),
                "Gate-limited": sum(1 for ra in sub if ra.gates),
                "Average demonstrated score": round(mean(scored), 3) if scored else None,
            }
        )
    return rows
