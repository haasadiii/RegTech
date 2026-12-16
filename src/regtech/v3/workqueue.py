"""Role work queues, record views, evidence chains and evidence-confidence labels.

This module is a presentation model over the engine result. It adds no scoring, no weights and no
percentages: every status word, number and explanation comes from the V2 engine, the V3 service
layer or ``config/methodology.yaml``. It is pure Python (no Streamlit) so that it can be tested.

Redesign requirements served here (docs/redesign/REQUIREMENTS.md):
R-02 explanations from the engine trace, R-03 confidence from existing states only,
R-04 owner and next action on every item, R-05 role queues, R-06 one documented ordering rule.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

from regtech.mapping import GATE_TEXT
from regtech.v3.service import control_decision_trace, control_state

PERSPECTIVES = (
    "Executive Management",
    "Compliance Officer",
    "Risk Analyst",
    "Control Owner",
    "Internal Auditor",
)

PERSPECTIVE_PURPOSE = {
    "Executive Management": "The position in one sentence and at most five priorities, each with its proof.",
    "Compliance Officer": "Everything that stops a requirement from being concluded, ordered by consequence.",
    "Risk Analyst": "Risks above appetite and the controls and evidence their residual scores rely on.",
    "Control Owner": "Your controls, the evidence they need and the remediation you own.",
    "Internal Auditor": "Read-only. Conclusions to challenge, retests to verify and the integrity of the record.",
}

# --------------------------------------------------------------------------------------------- tones
# A tone only selects a colour. It is always shown together with the engine's own status word.
CONTROL_STATE_TONE = {
    "Effective": "good",
    "Partially effective": "warn",
    "Ineffective": "bad",
    "Not tested": "neutral",
    "Insufficient evidence": "warn",
}
REQUIREMENT_LABEL = {
    "met": "Met",
    "partial": "Partially met",
    "not_met": "Not met",
    "unable": "Unable to conclude",
    "na": "Not applicable",
}
REQUIREMENT_TONE = {"met": "good", "partial": "warn", "not_met": "bad", "unable": "neutral", "na": "neutral"}
EVIDENCE_TONE = {"Available": "good", "Outdated": "warn", "Missing": "bad"}
OPERATING_TONE = {
    "Effective": "good",
    "Effective with exceptions": "warn",
    "Ineffective": "bad",
    "Not tested": "neutral",
}
ACTION_CLOSED = ("Closed", "Risk accepted")
TONE_RANK = {"bad": 0, "warn": 1, "neutral": 2, "good": 3}


# ------------------------------------------------------------------------------- confidence (D-06)
@dataclass(frozen=True)
class Confidence:
    key: str
    label: str  # plain wording (decision D-06)
    detail: str  # why, in plain language
    engine_term: str  # the engine's exact words, always shown in the record panel
    tone: str


def control_confidence(ca) -> Confidence:
    """Map the control's operating basis and evidence sufficiency (engine states) to a plain label."""
    term = f"Operating basis: {ca.operating_basis}; evidence sufficiency: {ca.evidence_sufficiency}"
    if ca.operating_basis != "Demonstrated":
        return Confidence(
            "not_demonstrated", "Not demonstrated", "Not tested within its validity window.", term, "neutral"
        )
    if ca.evidence_sufficiency == "Sufficient":
        return Confidence("demonstrated", "Demonstrated", "Tested, with sufficient current evidence.", term, "good")
    return Confidence(
        "evidence_gap", "Evidence gap", "Tested, but required evidence is out of date or missing.", term, "warn"
    )


# Gate precedence for the label when several gates apply: the most decisive first.
GATE_ORDER = ("DESIGN_GAP", "CRITICAL_CONTROL", "NO_ASSURANCE", "EVIDENCE_CAP", "TESTING_CAP", "DEFICIENCY_CAP")
GATE_LABEL = {
    "DESIGN_GAP": ("No control mapped", "bad"),
    "CRITICAL_CONTROL": ("Overridden by a failed key control", "bad"),
    "NO_ASSURANCE": ("Cannot conclude", "neutral"),
    "EVIDENCE_CAP": ("Capped by evidence", "warn"),
    "TESTING_CAP": ("Capped by testing", "warn"),
    "DEFICIENCY_CAP": ("Capped by a weak control", "warn"),
}


def requirement_confidence(r) -> Confidence:
    """Map the gates that the engine applied (and their engine text) to a plain label."""
    for g in GATE_ORDER:
        if g in (r.gates or []):
            label, tone = GATE_LABEL[g]
            return Confidence(g.lower(), label, GATE_TEXT[g], f"Gate {g}", tone)
    return Confidence(
        "concluded",
        "Concluded on current evidence",
        "No conclusion gate applies; the status follows the mapped controls' demonstrated scores.",
        f"No gate; evidence sufficiency: {r.evidence_sufficiency}",
        "good",
    )


# ------------------------------------------------------------------------------------- work items
@dataclass
class WorkItem:
    kind: str  # control | evidence | requirement | risk | incident | test | action
    id: str
    title: str
    status: str  # engine status word
    tone: str
    owner: Optional[str]
    due: Optional[date]
    due_label: str
    next_action: str
    why: str
    group: str
    tier: int
    affected: int = 0
    record: tuple = ()  # (kind, id) to open in the record panel

    @property
    def owner_label(self) -> str:
        return self.owner or "Unassigned"


# The ordering rule (R-06). Lower tier first; within a tier: earliest due date, then most affected
# requirements, then ID. Documented in docs/redesign/REQUIREMENTS.md.
TIERS = {
    "key_control_failed": 1,
    "regulatory_deadline": 2,
    "key_evidence_gap": 3,
    "cannot_conclude": 4,
    "risk_above_appetite": 5,
    "evidence_gap": 6,
    "awaiting_review": 7,
    "control_not_effective": 8,
    "open_action": 9,
    "conclusion_to_challenge": 10,
}
GROUP_TITLE = {
    "key_control_failed": "Key controls failed",
    "regulatory_deadline": "Regulatory reporting deadlines",
    "key_evidence_gap": "Evidence missing or outdated on key controls",
    "cannot_conclude": "Requirements that cannot be concluded",
    "risk_above_appetite": "Risks above appetite",
    "evidence_gap": "Other evidence missing or outdated",
    "awaiting_review": "Awaiting independent review",
    "control_not_effective": "Controls below Effective",
    "open_action": "Open remediation",
    "conclusion_to_challenge": "Conclusions limited by a gate",
}


def order_key(it: WorkItem):
    return (it.tier, it.due or date.max, -it.affected, it.id)


def sort_items(items: list[WorkItem]) -> list[WorkItem]:
    return sorted(items, key=order_key)


def _fmt(d: Optional[date]) -> str:
    return d.strftime("%d %b %Y").lstrip("0") if d else ""


class Model:
    """Everything the role views need, derived once per engine snapshot."""

    def __init__(self, platform, result=None):
        self.p = platform
        self.res = result if result is not None else platform.snapshot().result
        self.ds = self.res.dataset
        self.as_of: date = platform.svc.assessment_date
        self.controls = self.res.controls
        self.reqs = {r.req.id: r for r in self.res.requirements}
        self.risks = {r.risk.id: r for r in self.res.risks}
        self.actions = {a.id: a for a in self.res.actions}
        self.reqs_by_control: dict[str, list] = {}
        for r in self.res.requirements:
            for cid in r.req.controls:
                self.reqs_by_control.setdefault(cid, []).append(r)
        self.risks_by_control: dict[str, list] = {}
        for ra in self.res.risks:
            for link in ra.risk.controls:
                self.risks_by_control.setdefault(link.control_id, []).append(ra)

    # ----------------------------------------------------------------- lookups
    def open_action_for(self, cid: str):
        acts = [a for a in self.res.actions if a.control_id == cid and a.status not in ACTION_CLOSED]
        return sorted(acts, key=lambda a: (a.due or date.max, a.id))[0] if acts else None

    def failed_key_controls(self) -> list[str]:
        return [cid for cid, ca in self.controls.items() if ca.key_control_failed]

    def evidence_counts(self) -> Counter:
        return Counter(es.status for ca in self.controls.values() for es in ca.evidence)

    def open_major_incidents(self) -> list[dict]:
        return [i for i in self.p.incidents.all() if i.get("major") and i.get("status") != "Closed"]

    # ----------------------------------------------------------------- item builders
    def _control_item(self, cid: str, group: str) -> WorkItem:
        ca = self.controls[cid]
        c = ca.control
        reqs = self.reqs_by_control.get(cid, [])
        n_not_met = sum(1 for r in reqs if r.status_class == "not_met")
        act = self.open_action_for(cid)
        state = control_state(ca)
        if ca.key_control_failed:
            why = (
                f"Key control failed (engine rating {ca.rating}). The CRITICAL_CONTROL gate sets "
                f"{n_not_met} mapped requirement{'s' if n_not_met != 1 else ''} to Not met."
            )
        else:
            why = f"Assessed {ca.rating}; {ca.evidence_sufficiency.lower()} evidence."
        nxt = f"{act.id}: {act.action_plan[0]}" if act and act.action_plan else "Plan remediation"
        return WorkItem(
            "control",
            cid,
            c.name,
            state,
            CONTROL_STATE_TONE.get(state, "neutral"),
            c.owner,
            act.due if act else None,
            f"due {_fmt(act.due)}" if act else "no due date",
            nxt,
            why,
            group,
            TIERS[group],
            affected=n_not_met,
            record=("control", cid),
        )

    def _evidence_items(self, key_only: Optional[bool], owner: Optional[str] = None) -> list[WorkItem]:
        out = []
        for cid, ca in self.controls.items():
            if key_only is not None and bool(ca.key_control) != key_only:
                continue
            if owner and ca.control.owner != owner:
                continue
            for es in ca.evidence:
                if es.status == "Available":
                    continue
                e = es.evidence
                if es.status == "Missing":
                    why = f"Required for {cid}, which needs evidence renewed every {es.validity_months} months; none is on file."
                    nxt = f"Request the evidence from {ca.control.owner}"
                else:
                    why = f"{es.age_months} months old; valid for {es.validity_months}. Caps the conclusion for {cid}."
                    nxt = f"Request an updated version from {ca.control.owner}"
                group = "key_evidence_gap" if ca.key_control else "evidence_gap"
                out.append(
                    WorkItem(
                        "evidence",
                        e.id,
                        e.title,
                        es.status,
                        EVIDENCE_TONE.get(es.status, "neutral"),
                        ca.control.owner,
                        None,
                        "no due date",
                        nxt,
                        why,
                        group,
                        TIERS[group],
                        affected=len(self.reqs_by_control.get(cid, [])),
                        record=("evidence", e.id),
                    )
                )
        return out

    def _cannot_conclude_items(self) -> list[WorkItem]:
        out = []
        for r in self.res.requirements:
            if r.status_class != "unable":
                continue
            out.append(
                WorkItem(
                    "requirement",
                    r.req.id,
                    f"{r.req.framework} {r.req.ref}: {r.req.title}",
                    "Unable to conclude",
                    "neutral",
                    r.owner,
                    None,
                    "no due date",
                    "Plan an operating-effectiveness test of a mapped control",
                    GATE_TEXT["NO_ASSURANCE"],
                    "cannot_conclude",
                    TIERS["cannot_conclude"],
                    record=("requirement", r.req.id),
                )
            )
        return out

    def _incident_items(self) -> list[WorkItem]:
        out = []
        for inc in self.open_major_incidents():
            rows = self.p.incidents.deadlines(inc)
            upcoming = []
            for row in rows:
                try:
                    d = datetime.strptime(row["Deadline"], "%Y-%m-%d %H:%M").date()
                except (KeyError, ValueError):
                    continue
                if d >= self.as_of:
                    upcoming.append((d, row["Report"]))
            if upcoming:
                d, rep = min(upcoming)
                due, due_label = d, f"{rep.lower()} by {_fmt(d)}"
                nxt = f"Prepare the {rep.lower()} (illustrative; this tool never submits)"
            else:
                due, due_label = None, "computed deadlines passed"
                nxt = "Confirm which reports were submitted (submissions are not tracked by this tool)"
            out.append(
                WorkItem(
                    "incident",
                    inc["id"],
                    inc["title"],
                    inc["status"],
                    "bad" if upcoming else "warn",
                    inc.get("owner"),
                    due,
                    due_label,
                    nxt,
                    "Major ICT-related incident under RTS (EU) 2024/1772; reporting deadlines follow RTS (EU) 2025/301.",
                    "regulatory_deadline",
                    TIERS["regulatory_deadline"],
                    record=("incident", inc["id"]),
                )
            )
        return out

    def _risk_items(self, above_only: bool = True) -> list[WorkItem]:
        out = []
        for ra in self.res.risks:
            above = str(ra.appetite_status).startswith("Above")
            if above_only and not above:
                continue
            ctrl = [link.control_id for link in ra.risk.controls]
            weak = [cid for cid in ctrl if cid in self.controls and control_state(self.controls[cid]) != "Effective"]
            why = (
                f"Residual {ra.residual_score:.1f} on the {ra.basis} basis against an appetite of {ra.appetite}"
                f" ({ra.appetite_status.lower()}). {len(weak)} of {len(ctrl)} linked controls are below Effective."
            )
            acts = [a for a in self.res.actions if ra.risk.id in (a.risks or []) and a.status not in ACTION_CLOSED]
            nxt = (
                f"{acts[0].id}: treatment due {_fmt(acts[0].due)}"
                if acts
                else f"Treatment plan due {_fmt(ra.plan_due)}; escalate to {ra.escalation}"
            )
            out.append(
                WorkItem(
                    "risk",
                    ra.risk.id,
                    ra.risk.title,
                    ra.appetite_status,
                    "warn" if above else "good",
                    ra.risk.owner,
                    ra.plan_due,
                    f"plan due {_fmt(ra.plan_due)}",
                    nxt,
                    why,
                    "risk_above_appetite",
                    TIERS["risk_above_appetite"],
                    affected=len(weak),
                    record=("risk", ra.risk.id),
                )
            )
        # most severe first within the tier: by residual score, highest first
        return sorted(out, key=lambda it: -self.risks[it.id].residual_score)

    def _draft_items(self) -> list[WorkItem]:
        out = []
        for t in self.p.svc.control_tests():
            if t["status"] != "Draft":
                continue
            cid = t["control_id"]
            ca = self.controls.get(cid)
            out.append(
                WorkItem(
                    "test",
                    f"TEST-{t['id']}",
                    f"Draft test of {cid}: {t['operating_effectiveness']}",
                    "Draft",
                    "neutral",
                    ca.control.owner if ca else None,
                    None,
                    "no due date",
                    "Review the draft (the reviewer must differ from the tester)",
                    f"Submitted by {t['tester']} on {t['test_date']}. Drafts never change the official result.",
                    "awaiting_review",
                    TIERS["awaiting_review"],
                    record=("control", cid),
                )
            )
        return out

    def _action_items(self, owner: Optional[str] = None) -> list[WorkItem]:
        out = []
        for a in self.res.actions:
            if a.status in ACTION_CLOSED or (owner and a.owner != owner):
                continue
            out.append(
                WorkItem(
                    "action",
                    a.id,
                    a.title,
                    a.status,
                    "bad" if a.is_overdue(self.as_of) else "warn",
                    a.owner,
                    a.due,
                    f"due {_fmt(a.due)}",
                    a.action_plan[0] if a.action_plan else "Follow the action plan",
                    f"{a.priority}: {a.priority_reason}.",
                    "open_action",
                    TIERS["open_action"],
                    record=("action", a.id),
                )
            )
        return out

    def _gate_limited_items(self) -> list[WorkItem]:
        out = []
        for r in self.res.requirements:
            gates = [g for g in (r.gates or []) if g != "NO_ASSURANCE"]
            if not gates:
                continue
            conf = requirement_confidence(r)
            out.append(
                WorkItem(
                    "requirement",
                    r.req.id,
                    f"{r.req.framework} {r.req.ref}: {r.req.title}",
                    REQUIREMENT_LABEL[r.status_class],
                    REQUIREMENT_TONE[r.status_class],
                    r.owner,
                    None,
                    "no due date",
                    "Re-perform: check the gate against the control tests and evidence",
                    f"{conf.label}. {conf.detail}",
                    "conclusion_to_challenge",
                    TIERS["conclusion_to_challenge"],
                    record=("requirement", r.req.id),
                )
            )
        return out

    # ----------------------------------------------------------------- queues per perspective
    def control_owners(self) -> list[str]:
        return sorted({ca.control.owner for ca in self.controls.values()})

    def queue(self, perspective: str, owner: Optional[str] = None) -> list[WorkItem]:
        fk = [self._control_item(cid, "key_control_failed") for cid in self.failed_key_controls()]
        if perspective == "Compliance Officer":
            items = (
                fk
                + self._incident_items()
                + self._evidence_items(None)
                + self._cannot_conclude_items()
                + self._draft_items()
            )
        elif perspective == "Risk Analyst":
            linked = [it for it in fk if self.risks_by_control.get(it.id)]
            items = linked + self._risk_items(above_only=True)
        elif perspective == "Control Owner":
            owner = owner or (self.control_owners()[0] if self.control_owners() else None)
            mine = []
            for cid, ca in self.controls.items():
                if ca.control.owner != owner:
                    continue
                if ca.key_control_failed:
                    mine.append(self._control_item(cid, "key_control_failed"))
                elif control_state(ca) != "Effective":
                    mine.append(self._control_item(cid, "control_not_effective"))
            items = mine + self._evidence_items(None, owner=owner) + self._action_items(owner=owner)
        elif perspective == "Internal Auditor":
            for it in fk:  # the auditor verifies; remediation itself belongs to the owner
                act = self.open_action_for(it.id)
                it.next_action = (
                    f"Re-perform the test; verify {act.id} closure evidence and retest when ready"
                    if act
                    else "Re-perform the operating-effectiveness test"
                )
            items = fk + self._cannot_conclude_items() + self._gate_limited_items()
        elif perspective == "Executive Management":
            return self.executive_priorities()
        else:
            raise ValueError(f"Unknown perspective: {perspective}")
        return sort_items(items)

    def executive_priorities(self, limit: int = 5) -> list[WorkItem]:
        """At most ``limit`` items: the highest tiers across the whole programme (R-06)."""
        pool = (
            [self._control_item(cid, "key_control_failed") for cid in self.failed_key_controls()]
            + self._incident_items()
            + self._risk_items(above_only=True)
        )
        return sort_items(pool)[:limit]

    def headline(self) -> tuple[str, str]:
        """The executive statement, built only from engine counts."""
        fk = self.failed_key_controls()
        held = sum(1 for r in self.res.requirements if "CRITICAL_CONTROL" in (r.gates or []))
        ev = self.evidence_counts()
        gaps = ev.get("Outdated", 0) + ev.get("Missing", 0)
        unable = sum(1 for r in self.res.requirements if r.status_class == "unable")
        if fk:
            head = (
                f"{_num(len(fk)).capitalize()} key control{'s have' if len(fk) != 1 else ' has'} failed, "
                f"holding {_num(held)} requirement{'s' if held != 1 else ''} at Not met."
            )
        else:
            met = sum(1 for r in self.res.requirements if r.status_class == "met")
            head = f"No key control has failed. {met} requirements are met."
        sub = (
            f"{gaps} evidence item{'s are' if gaps != 1 else ' is'} missing or out of date, and {unable} "
            f"requirement{'s' if unable != 1 else ''} cannot be concluded because no mapped control is demonstrated "
            "with current evidence."
        )
        return head, sub

    # ----------------------------------------------------------------- evidence chain
    def chain(self, it: WorkItem) -> list[dict]:
        """Requirement -> control -> test -> evidence -> action, each link with the engine's status word."""
        if it.kind == "control":
            return self.control_chain(it.id)
        if it.kind == "risk":
            return self.risk_chain(it.id)
        if it.kind == "incident":
            return [
                {"label": "Incident", "status": it.status, "tone": it.tone, "note": it.id},
                {
                    "label": "Next report",
                    "status": it.due_label,
                    "tone": it.tone,
                    "note": "illustrative, never submitted",
                },
            ]
        return []

    def control_chain(self, cid: str) -> list[dict]:
        ca = self.controls[cid]
        c = ca.control
        reqs = self.reqs_by_control.get(cid, [])
        if reqs:
            worst = min(reqs, key=lambda r: TONE_RANK[REQUIREMENT_TONE[r.status_class]])
            n_worst = sum(1 for r in reqs if r.status_class == worst.status_class)
            req_node = {
                "label": "Requirements",
                "status": f"{n_worst} {REQUIREMENT_LABEL[worst.status_class]}",
                "tone": REQUIREMENT_TONE[worst.status_class],
                "note": f"{worst.req.framework} {worst.req.ref}"
                + (f" and {len(reqs) - 1} more" if len(reqs) > 1 else ""),
            }
        else:
            req_node = {"label": "Requirements", "status": "None mapped", "tone": "neutral", "note": ""}
        state = control_state(ca)
        ctl_node = {
            "label": "Control",
            "status": state,
            "tone": CONTROL_STATE_TONE.get(state, "neutral"),
            "note": "Key control" if ca.key_control else c.domain,
        }
        if ca.operating_basis == "Demonstrated":
            test_node = {
                "label": f"Test, {_fmt(c.last_test_date)}",
                "status": c.operating_effectiveness,
                "tone": OPERATING_TONE.get(c.operating_effectiveness, "neutral"),
                "note": "",
            }
        else:
            test_node = {"label": "Test", "status": "Not tested", "tone": "neutral", "note": ""}
        if ca.evidence:
            worst_e = min(ca.evidence, key=lambda es: TONE_RANK[EVIDENCE_TONE.get(es.status, "neutral")])
            ev_node = {
                "label": f"Evidence {worst_e.evidence.id}"
                if len(ca.evidence) == 1
                else f"Evidence, {len(ca.evidence)} items",
                "status": worst_e.status,
                "tone": EVIDENCE_TONE.get(worst_e.status, "neutral"),
                "note": (
                    f"{worst_e.age_months} of {worst_e.validity_months} months used"
                    if worst_e.status == "Available" and worst_e.age_months is not None
                    else ""
                ),
            }
        else:
            ev_node = {"label": "Evidence", "status": "None mapped", "tone": "bad", "note": ""}
        act = self.open_action_for(cid)
        act_node = (
            {
                "label": f"Action {act.id}",
                "status": f"{act.status}, {act.priority}",
                "tone": "warn",
                "note": f"due {_fmt(act.due)}",
            }
            if act
            else {"label": "Action", "status": "None open", "tone": "neutral", "note": ""}
        )
        return [req_node, ctl_node, test_node, ev_node, act_node]

    def risk_chain(self, rid: str) -> list[dict]:
        ra = self.risks[rid]
        links = [link.control_id for link in ra.risk.controls if link.control_id in self.controls]
        states = Counter(control_state(self.controls[c]) for c in links)
        eff = states.get("Effective", 0)
        ev = Counter(es.status for c in links for es in self.controls[c].evidence)
        acts = [a for a in self.res.actions if rid in (a.risks or []) and a.status not in ACTION_CLOSED]
        return [
            {
                "label": "Risk",
                "status": ra.appetite_status,
                "tone": "warn" if str(ra.appetite_status).startswith("Above") else "good",
                "note": f"residual {ra.residual_score:.1f}, appetite {ra.appetite}",
            },
            {
                "label": f"Controls, {len(links)} linked",
                "status": f"{eff} Effective",
                "tone": "good" if eff == len(links) else "warn",
                "note": f"{len(links) - eff} below Effective",
            },
            {
                "label": "Evidence",
                "status": f"{ev.get('Outdated', 0) + ev.get('Missing', 0)} gaps",
                "tone": "warn" if (ev.get("Outdated", 0) + ev.get("Missing", 0)) else "good",
                "note": f"{ev.get('Available', 0)} available",
            },
            {
                "label": f"Action {acts[0].id}" if acts else "Action",
                "status": f"{acts[0].status}, {acts[0].priority}" if acts else "None open",
                "tone": "warn" if acts else "neutral",
                "note": f"due {_fmt(acts[0].due)}" if acts else "",
            },
        ]

    # ----------------------------------------------------------------- record views (R-01, R-02)
    def control_record(self, cid: str) -> dict:
        ca = self.controls[cid]
        c = ca.control
        reqs = self.reqs_by_control.get(cid, [])
        act = self.open_action_for(cid)
        versions = {}
        for v in self.p.svc.evidence_versions():
            versions.setdefault(v["evidence_id"], []).append(v)
        evidence = []
        for es in ca.evidence:
            e = es.evidence
            latest = sorted(versions.get(e.id, []), key=lambda v: v["version"])[-1:] or [None]
            evidence.append(
                {
                    "id": e.id,
                    "title": e.title,
                    "type": e.evidence_type,
                    "date": e.date,
                    "status": es.status,
                    "tone": EVIDENCE_TONE.get(es.status, "neutral"),
                    "age_months": es.age_months,
                    "validity_months": es.validity_months,
                    "location": e.location,
                    "sha256": latest[0]["sha256"] if latest[0] else None,
                    "uploaded_by": latest[0]["uploaded_by"] if latest[0] else None,
                }
            )
        why = []
        if c.test_result_note:
            why.append(c.test_result_note)
        if ca.key_control_failed:
            why.append(
                "This is a key control and it failed, so the CRITICAL_CONTROL gate sets every mapped requirement to Not met, "
                "whatever the other controls score."
            )
        if ca.operating_basis != "Demonstrated":
            why.append("No operating-effectiveness test is current, so effectiveness is not demonstrated.")
        if ca.evidence_sufficiency != "Sufficient":
            why.append(f"Evidence sufficiency is '{ca.evidence_sufficiency}', which caps the conclusions it supports.")
        return {
            "kind": "control",
            "id": cid,
            "title": c.name,
            "state": control_state(ca),
            "tone": CONTROL_STATE_TONE.get(control_state(ca), "neutral"),
            "key": bool(ca.key_control),
            "domain": c.domain,
            "owner": c.owner,
            "last_test": c.last_test_date,
            "operating_result": c.operating_effectiveness,
            "why": why or [f"Assessed {ca.rating} with {ca.evidence_sufficiency.lower()} evidence."],
            "requirements": [
                {
                    "id": r.req.id,
                    "name": f"{r.req.framework} {r.req.ref}, {r.req.title}",
                    "status": REQUIREMENT_LABEL[r.status_class],
                    "tone": REQUIREMENT_TONE[r.status_class],
                }
                for r in reqs
            ],
            "risks": [
                {
                    "id": ra.risk.id,
                    "name": ra.risk.title,
                    "status": ra.appetite_status,
                    "residual": ra.residual_score,
                    "appetite": ra.appetite,
                    "tone": "warn" if str(ra.appetite_status).startswith("Above") else "good",
                }
                for ra in self.risks_by_control.get(cid, [])
            ],
            "evidence": evidence,
            "confidence": control_confidence(ca),
            "factors": {
                "implementation": ca.implementation_factor,
                "design": ca.design_factor,
                "operating": ca.operating_factor,
            },
            "scores": dict(ca.scores) if isinstance(ca.scores, dict) else ca.scores,
            "score": ca.score,
            "trace": control_decision_trace(ca, self.ds.methodology),
            "action": self.action_record(act.id) if act else None,
        }

    def requirement_record(self, rid: str) -> dict:
        r = self.reqs[rid]
        conf = requirement_confidence(r)
        acts = [
            a
            for a in self.res.actions
            if (rid in (a.requirements or []) or a.control_id in r.req.controls) and a.status not in ACTION_CLOSED
        ]
        return {
            "kind": "requirement",
            "id": rid,
            "title": f"{r.req.framework} {r.req.ref}: {r.req.title}",
            "status": REQUIREMENT_LABEL[r.status_class],
            "tone": REQUIREMENT_TONE[r.status_class],
            "owner": r.owner,
            "category": r.category,
            "gates": [{"gate": g, "text": GATE_TEXT.get(g, g)} for g in (r.gates or [])],
            "confidence": conf,
            "rationale": r.rationale,
            "controls": [
                {
                    "id": cid,
                    "name": self.controls[cid].control.name,
                    "state": control_state(self.controls[cid]),
                    "tone": CONTROL_STATE_TONE.get(control_state(self.controls[cid]), "neutral"),
                    "key": bool(self.controls[cid].key_control),
                    "confidence": control_confidence(self.controls[cid]),
                }
                for cid in r.req.controls
                if cid in self.controls
            ],
            "evidence_gaps": list(r.evidence_gaps or []),
            "compliance_score": r.compliance_score,
            "asserted_score": r.asserted_score,
            "actions": [
                {"id": a.id, "title": a.title, "status": a.status, "due": a.due, "owner": a.owner} for a in acts
            ],
            "source_url": getattr(r.req, "source_url", None),
        }

    def risk_record(self, rid: str) -> dict:
        ra = self.risks[rid]
        acts = [a for a in self.res.actions if rid in (a.risks or []) and a.status not in ACTION_CLOSED]
        return {
            "kind": "risk",
            "id": rid,
            "title": ra.risk.title,
            "owner": ra.risk.owner,
            "status": ra.appetite_status,
            "tone": "warn" if str(ra.appetite_status).startswith("Above") else "good",
            "inherent": {
                "likelihood": ra.likelihood,
                "impact": ra.impact,
                "score": ra.inherent_score,
                "rating": ra.inherent_rating,
            },
            "residual": {
                "likelihood": ra.residual_likelihood,
                "impact": ra.residual_impact,
                "score": ra.residual_score,
                "rating": ra.residual_rating,
            },
            "by_basis": dict(ra.residual_by_basis),
            "status_by_basis": dict(ra.status_by_basis),
            "appetite": ra.appetite,
            "tolerance": ra.tolerance,
            "plan_due": ra.plan_due,
            "escalation": ra.escalation,
            "trace": _split_trace(ra.calculation_trace),
            "controls": [
                {
                    "id": link.control_id,
                    "relevance": link.relevance,
                    "name": self.controls[link.control_id].control.name
                    if link.control_id in self.controls
                    else link.control_id,
                    "state": control_state(self.controls[link.control_id])
                    if link.control_id in self.controls
                    else "Unknown",
                    "tone": CONTROL_STATE_TONE.get(control_state(self.controls[link.control_id]), "neutral")
                    if link.control_id in self.controls
                    else "neutral",
                }
                for link in ra.risk.controls
            ],
            "actions": [
                {"id": a.id, "title": a.title, "status": a.status, "due": a.due, "owner": a.owner} for a in acts
            ],
        }

    def action_record(self, aid: str) -> dict:
        a = self.actions[aid]
        blockers = []
        if not a.closure_evidence_provided:
            blockers.append(f"Closure evidence not yet provided: {a.closure_evidence_required}")
        if a.retest_result != "Passed":
            blockers.append(f"Independent retest not passed yet ({a.retest_result}); retester: {a.retester}")
        if not a.approved_by:
            blockers.append(f"Approval pending from {a.approver}")
        return {
            "kind": "action",
            "id": aid,
            "title": a.title,
            "status": a.status,
            "priority": a.priority,
            "priority_reason": a.priority_reason,
            "owner": a.owner,
            "accountable": a.accountable,
            "due": a.due,
            "overdue": a.is_overdue(self.as_of),
            "control_id": a.control_id,
            "root_cause": a.root_cause,
            "plan": list(a.action_plan or []),
            "closure_evidence_required": a.closure_evidence_required,
            "retest_procedure": a.retest_procedure,
            "blockers": blockers,
        }

    def evidence_record(self, eid: str) -> dict:
        for cid, ca in self.controls.items():
            for es in ca.evidence:
                if es.evidence.id == eid:
                    rec = next(x for x in self.control_record(cid)["evidence"] if x["id"] == eid)
                    rec.update(
                        kind="evidence",
                        control_id=cid,
                        control=ca.control.name,
                        owner=ca.control.owner,
                        requirements=[r.req.id for r in self.reqs_by_control.get(cid, [])],
                    )
                    return rec
        raise KeyError(eid)

    def incident_record(self, iid: str) -> dict:
        inc = next(i for i in self.p.incidents.all() if i["id"] == iid)
        return {
            "kind": "incident",
            "id": iid,
            "title": inc["title"],
            "status": inc["status"],
            "category": inc.get("category"),
            "aware_at": inc.get("aware_at"),
            "classified_at": inc.get("classified_at"),
            "cif": inc.get("cif", []),
            "third_parties": inc.get("third_parties", []),
            "root_cause": inc.get("root_cause"),
            "owner": inc.get("owner"),
            "deadlines": self.p.incidents.deadlines(inc),
        }

    def record(self, kind: str, rid: str) -> dict:
        return {
            "control": self.control_record,
            "requirement": self.requirement_record,
            "risk": self.risk_record,
            "action": self.action_record,
            "evidence": self.evidence_record,
            "incident": self.incident_record,
        }[kind](rid)


def _split_trace(text) -> list[str]:
    """The engine writes the risk calculation as one string of sentences; show it as steps, unchanged."""
    if not text:
        return []
    if isinstance(text, (list, tuple)):
        return [str(t) for t in text]
    return [s.strip() for s in re.split(r"(?<=[.;])\s+(?=[A-Z])", str(text)) if s.strip()]


_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def _num(n: int) -> str:
    return _WORDS[n] if 0 <= n < len(_WORDS) else str(n)
