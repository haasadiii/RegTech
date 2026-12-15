"""Facade used by the Streamlit UI and the FastAPI interface.

One Platform object wires the assessment service (engine + workspace) to the
DORA, vendor and AI-governance services, and computes the executive KPIs.
Every KPI below is computed from the current engine snapshot and registers;
none is hard-coded. Each KPI carries a drill-down target (page + filter).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Optional

from .ai_governance import AIGovernanceService
from .dora import IncidentService, concentration, rto_rpo_monitoring
from .service import AssessmentService, control_state
from .settings import Settings
from .vendors import VendorService

SOURCE_CATEGORY = {
    "legal_requirement": "Legal requirement (EU law)",
    "level2_binding": "Legal requirement (EU Level 2)",
    "supervisory_requirement": "Supervisory requirement (CSSF)",
    "voluntary_framework": "Voluntary framework",
    "voluntary_standard": "Voluntary standard",
    "internal_policy": "Internal policy",
}
CLOSED = ("Closed", "Risk accepted")


@dataclass
class KPI:
    key: str
    label: str
    value: object
    display: str
    help: str
    page: str
    filter: dict = field(default_factory=dict)
    severity: str = "neutral"  # good | warn | bad | neutral
    group: str = ""


class Platform:
    def __init__(self, settings: Optional[Settings] = None):
        self.svc = AssessmentService(settings)
        self.root = self.svc.root
        self.incidents = IncidentService(self.root, self.svc.ws)
        self.vendors = VendorService(self.root, self.svc.ws)
        self.ai = AIGovernanceService(self.root, self.svc.ws)

    # ------------------------------------------------------------------ convenience
    def snapshot(self, include_drafts: bool = False):
        return self.svc.snapshot(include_drafts)

    def actions(self):
        """Live remediation actions (engine actions with workspace events replayed)."""
        return self.snapshot().result.actions

    def overdue(self, actions=None):
        d = self.svc.assessment_date
        return [a for a in (actions or self.actions()) if a.status not in CLOSED and a.due < d]

    # ------------------------------------------------------------------ KPIs
    def kpis(self) -> list[KPI]:
        snap = self.snapshot()
        res = snap.result
        ds = res.dataset
        k = res.kpis()
        out: list[KPI] = []
        pct = lambda a, b: round(100 * a / b, 1) if b else 0.0  # noqa: E731

        app = [r for r in res.requirements if r.status_class != "na"]
        legal = [r for r in app if r.category in ("legal_requirement", "level2_binding", "supervisory_requirement")]
        lm = sum(r.status_class == "met" for r in legal)
        out.append(
            KPI(
                "legal_met",
                "Legal & supervisory met",
                pct(lm, len(legal)),
                f"{pct(lm, len(legal))}%",
                f"{lm} of {len(legal)} applicable DORA, GDPR, AI Act and CSSF requirements concluded 'met' after evidence gates.",
                "Regulatory",
                {"category": "legal"},
                "bad" if pct(lm, len(legal)) < 50 else "warn" if pct(lm, len(legal)) < 80 else "good",
                "Compliance",
            )
        )
        out.append(
            KPI(
                "unable",
                "Unable to conclude",
                k["requirements_unable"],
                str(k["requirements_unable"]),
                "No key-control assurance (NO_ASSURANCE gate): a conclusion cannot be reached without tests/evidence.",
                "Regulatory",
                {"status_class": "unable"},
                "warn" if k["requirements_unable"] else "good",
                "Compliance",
            )
        )
        out.append(
            KPI(
                "gate_limited",
                "Gate-limited conclusions",
                k["requirements_gate_limited"],
                str(k["requirements_gate_limited"]),
                "Requirements whose score-based status was capped or overridden by an evidence, testing or key-control gate.",
                "Regulatory",
                {"gated": True},
                "warn" if k["requirements_gate_limited"] else "good",
                "Compliance",
            )
        )
        states = Counter(control_state(c) for c in res.controls.values())
        eff = states.get("Effective", 0)
        out.append(
            KPI(
                "ctl_effective",
                "Controls effective",
                eff,
                f"{eff} / {len(res.controls)}",
                "Effective = current operating-effectiveness test AND sufficient evidence. A policy alone never qualifies.",
                "Controls",
                {"state": "Effective"},
                "bad" if eff < len(res.controls) / 3 else "warn",
                "Controls",
            )
        )
        out.append(
            KPI(
                "key_failed",
                "Key control failures",
                k["controls_key_failed"],
                str(k["controls_key_failed"]),
                "Failed key controls trigger the CRITICAL_CONTROL gate: every mapped requirement is 'not met', whatever the average.",
                "Controls",
                {"key_failed": True},
                "bad" if k["controls_key_failed"] else "good",
                "Controls",
            )
        )
        out.append(
            KPI(
                "evidence_insufficient",
                "Evidence insufficient",
                k["controls_evidence_insufficient"],
                f"{k['controls_evidence_insufficient']} / {len(res.controls)}",
                "Missing, outdated or unsupported evidence (EVIDENCE gate).",
                "Evidence",
                {"sufficiency": "insufficient"},
                "warn" if k["controls_evidence_insufficient"] else "good",
                "Controls",
            )
        )
        ev = self.svc.evidence_register()
        used = [e for e in ev if e["Used in conclusions"] == "Yes"]
        expired = [
            e
            for e in used
            if e["Days to expiry (monitoring date)"] is not None and e["Days to expiry (monitoring date)"] < 0
        ]
        soon = [
            e
            for e in used
            if e["Days to expiry (monitoring date)"] is not None and 0 <= e["Days to expiry (monitoring date)"] <= 90
        ]
        out.append(
            KPI(
                "evidence_expired",
                "Evidence expired / ≤90 d",
                len(expired),
                f"{len(expired)} / {len(soon)}",
                f"At assessment date {self.svc.assessment_date}: {len(expired)} items past validity, {len(soon)} expiring within 90 days.",
                "Evidence",
                {"expiry": "expired_or_soon"},
                "bad" if expired else "warn" if soon else "good",
                "Controls",
            )
        )
        out.append(
            KPI(
                "risks_above",
                "Risks above appetite",
                k["risks_above_appetite"],
                f"{k['risks_above_appetite']} / {k['risks_total']}",
                f"Headline basis 'demonstrated'. {k['risks_outside_tolerance']} outside tolerance; {k['risks_above_appetite_if_asserted']} if management assertions were proven.",
                "Risk",
                {"appetite": "above"},
                "bad" if k["risks_outside_tolerance"] else "warn" if k["risks_above_appetite"] else "good",
                "Risk",
            )
        )
        out.append(
            KPI(
                "avg_residual",
                "Avg inherent → residual",
                k["avg_residual"],
                f"{k['avg_inherent']} → {k['avg_residual']}",
                "Mean of 1-25 ordinal scores (likelihood × impact). Not a probability or a loss estimate.",
                "Risk",
                {},
                "neutral",
                "Risk",
            )
        )
        acts = res.actions
        open_p1 = [a for a in acts if a.priority == "P1" and a.status not in CLOSED]
        od = self.overdue(acts)
        out.append(
            KPI(
                "p1_open",
                "Open P1 actions",
                len(open_p1),
                f"{len(open_p1)} / {len(acts)}",
                "P1 = key-control failure, legal requirement not met or risk outside tolerance (V2 priority rules).",
                "Remediation",
                {"priority": "P1", "open": True},
                "bad" if open_p1 else "good",
                "Remediation",
            )
        )
        out.append(
            KPI(
                "overdue",
                "Overdue actions",
                len(od),
                str(len(od)),
                f"Open actions with a due date before the assessment date ({self.svc.assessment_date}).",
                "Remediation",
                {"overdue": True},
                "bad" if od else "good",
                "Remediation",
            )
        )
        hc = k["third_parties_high_concern"]
        out.append(
            KPI(
                "tp_high",
                "High-concern vendors",
                hc,
                f"{hc} (Tier 1: {k['third_parties_tier1']})",
                "Tier 1 providers whose assurance score is below 0.6 (contract, exit, due-diligence currency, subcontractors).",
                "Third parties",
                {"concern": "High"},
                "bad" if hc else "good",
                "Third parties",
            )
        )
        conc = concentration(ds)
        top = conc["providers"][0]
        out.append(
            KPI(
                "concentration",
                f"Max CIF concentration ({top['Third party']})",
                top["Share of CIFs (%)"],
                f"{top['Share of CIFs (%)']:.0f}%",
                f"Share of critical or important functions supported by one provider ({top['Third party']}). Spend HHI = {conc['spend_hhi']} (illustrative indicator).",
                "DORA",
                {"tab": "concentration"},
                "warn" if top["Share of CIFs (%)"] >= 50 else "neutral",
                "Third parties",
            )
        )
        incs = self.incidents.all()
        maj_open = [i for i in incs if i.get("major") and i["status"] != "Closed"]
        out.append(
            KPI(
                "incidents",
                "Open major incidents",
                len(maj_open),
                f"{len(maj_open)} / {len(incs)}",
                "Classified with RTS (EU) 2024/1772 thresholds (synthetic incidents). Reports are illustrative drafts, never submitted.",
                "DORA",
                {"tab": "incidents"},
                "bad" if maj_open else "good",
                "Resilience",
            )
        )
        rto = rto_rpo_monitoring(ds, self.root)
        rto_bad = [r for r in rto if r["Status"] != "Within objectives"]
        out.append(
            KPI(
                "rto",
                "CIFs RTO/RPO unproven",
                len(rto_bad),
                f"{len(rto_bad)} / {len(rto)}",
                "Last recovery exercise breached the objective or no exercise is evidenced.",
                "DORA",
                {"tab": "bcp"},
                "bad" if rto_bad else "good",
                "Resilience",
            )
        )
        aie = self.ai.exposure(self.svc.assessment_date)
        out.append(
            KPI(
                "ai",
                f"AI systems: high-risk / with gaps (of {aie['systems']})",
                aie["high_risk"],
                f"{aie['high_risk']} / {aie['with_gaps']}",
                f"Rule-based AI Act screening of {aie['systems']} systems: {aie['high_risk']} high-risk, {aie['with_gaps']} with governance gaps. AI literacy completion {aie['literacy_pct']}%; {aie['open_ai_incidents']} open AI incident(s).",
                "AI governance",
                {},
                "bad" if aie["with_gaps"] else "good",
                "AI",
            )
        )
        ver = Counter(r["Verification status"] for r in res.reference_register)
        vo, tot = ver.get("verified_official", 0), sum(ver.values())
        out.append(
            KPI(
                "verification",
                "References verified",
                vo,
                f"{vo} / {tot}",
                f"Licensed (ISO, not verifiable without a licence): {ver.get('licensed_text', 0)}; internal: {ver.get('internal', 0)}; pending: {ver.get('pending_paragraph', 0)}.",
                "Regulatory",
                {"tab": "sources"},
                "good" if not ver.get("pending_paragraph") else "warn",
                "Compliance",
            )
        )
        concluded = len(app) - k["requirements_unable"]
        tested = len(res.controls) - k["controls_untested"]
        comp = round((pct(concluded, len(app)) + pct(tested, len(res.controls))) / 2, 1)
        out.append(
            KPI(
                "completeness",
                "Assessment completeness",
                comp,
                f"{comp}%",
                f"Mean of: requirements concluded {pct(concluded, len(app))}% and controls with a current test {pct(tested, len(res.controls))}%.",
                "Controls",
                {"state": "Not tested"},
                "warn" if comp < 80 else "good",
                "Compliance",
            )
        )
        return out

    def framework_posture(self) -> list[dict]:
        res = self.snapshot().result
        rows = []
        for f in res.framework_summary:
            app = f["Requirements"] - f["Not applicable"]
            rows.append(
                {
                    **f,
                    "Source type": SOURCE_CATEGORY.get(f["Category"], f["Category"]),
                    "Met (%)": round(100 * f["Met"] / app, 1) if app else None,
                }
            )
        return rows
