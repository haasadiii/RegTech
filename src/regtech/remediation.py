"""Remediation tracker (V2).

One action per control with at least one gap (deficiency, test exception or
evidence gap). Each action links back to its gaps, requirements and risks,
carries a root-cause hypothesis, an action plan, owner, deadline, retest plan,
closure-evidence requirement and approval route.

Workflow (enforced by :func:`apply_updates`):

    Open -> In progress -> Ready for retest -> Retest passed -> Closed
                     ^             |
                     +-- Retest failed
    any open state -> Risk accepted (needs an approver different from the owner)

Rules: "Ready for retest" needs closure evidence; "Retest passed/failed" needs
a retester independent of the owner; "Closed" needs a passed retest and an
approval by someone other than the owner. The shipped dataset records NO
updates, so every action is Open: no remediation or retest result is claimed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import yaml

from .controls import ControlAssessment
from .models import Dataset

STATUSES = ["Open", "In progress", "Ready for retest", "Retest passed", "Retest failed", "Closed", "Risk accepted"]
TRANSITIONS = {
    "Open": {"In progress", "Risk accepted"},
    "In progress": {"Ready for retest", "Risk accepted"},
    "Ready for retest": {"Retest passed", "Retest failed"},
    "Retest failed": {"In progress", "Risk accepted"},
    "Retest passed": {"Closed"},
    "Closed": set(),
    "Risk accepted": set(),
}
NOT_ANALYSED = "Not yet analysed — owner to perform root-cause analysis (no hypothesis recorded)"


class WorkflowError(ValueError):
    pass


@dataclass
class Action:
    id: str
    control_id: str
    title: str
    priority: str
    priority_reason: str
    gap_ids: list[str]
    requirements: list[str]
    risks: list[str]
    root_cause_category: str
    root_cause: str
    action_plan: list[str]
    owner: str
    accountable: str
    opened: date
    due: date
    retest_procedure: str
    retester: str
    retest_planned: date
    closure_evidence_required: str
    approver: str
    status: str = "Open"
    closure_evidence_provided: Optional[str] = None
    retest_performed_by: Optional[str] = None
    retest_date: Optional[date] = None
    retest_result: str = "Not performed"
    approved_by: Optional[str] = None
    approval_date: Optional[date] = None
    history: list[str] = field(default_factory=list)

    def days_to_due(self, as_of: date) -> int:
        return (self.due - as_of).days

    def is_overdue(self, as_of: date) -> bool:
        return self.status not in ("Closed", "Risk accepted") and as_of > self.due

    def as_row(self, as_of: date) -> dict:
        return {
            "Action ID": self.id,
            "Control ID": self.control_id,
            "Title": self.title,
            "Priority": self.priority,
            "Priority reason": self.priority_reason,
            "Linked gaps": "; ".join(self.gap_ids),
            "Linked requirements": "; ".join(self.requirements),
            "Linked risks": "; ".join(self.risks),
            "Root-cause category": self.root_cause_category,
            "Root cause (preliminary hypothesis)": self.root_cause,
            "Action plan": " | ".join(f"{i}. {s}" for i, s in enumerate(self.action_plan, 1)),
            "Owner": self.owner,
            "Accountable executive": self.accountable,
            "Opened": self.opened.isoformat(),
            "Due": self.due.isoformat(),
            "Days to due": self.days_to_due(as_of),
            "Overdue": "Yes" if self.is_overdue(as_of) else "No",
            "Status": self.status,
            "Retest procedure": self.retest_procedure,
            "Retest by (independent)": self.retester,
            "Retest planned": self.retest_planned.isoformat(),
            "Retest result": self.retest_result,
            "Closure evidence required": self.closure_evidence_required,
            "Closure evidence provided": self.closure_evidence_provided or "Pending",
            "Approval required from": self.approver,
            "Approval status": "Approved" if self.approved_by else "Pending",
            "Approved by": self.approved_by or "",
            "Synthetic": "Yes",
        }


ACCOUNTABLE = {
    "Third-party ICT": "COO (Conducting Officer — Operations & IT)",
    "Privacy": "CEO / Conducting Officer",
    "Governance": "CRO (Conducting Officer — Risk)",
    "Risk management": "CRO (Conducting Officer — Risk)",
    "Business continuity": "CRO (Conducting Officer — Risk)",
    "Incident management": "CRO (Conducting Officer — Risk)",
}


def _priority(
    ca: ControlAssessment, gate_reqs: list[str], above_appetite_primary: list[str], deficient: bool
) -> tuple[str, str]:
    if ca.key_control_failed:
        return "P1", "Key control failed"
    if gate_reqs:
        return "P1", "Triggers a critical-control gate on " + ", ".join(gate_reqs)
    if deficient and above_appetite_primary:
        return "P1", "Deficient primary control for risk(s) above appetite: " + ", ".join(above_appetite_primary)
    if deficient:
        return "P2", f"Control assessed {ca.assessed_effectiveness}"
    if ca.key_control and (
        not ca.tested or ca.control.operating_effectiveness != "Effective" or not ca.evidence_sufficient
    ):
        return "P2", "Key control not demonstrated, with exceptions or with insufficient evidence"
    if not ca.tested:
        return "P2", "Operating effectiveness not demonstrated"
    return "P3", "Test exceptions or evidence refresh on a non-key control"


def build_actions(
    ds: Dataset, cas: dict[str, ControlAssessment], ras: list, risk_assessments: list, gaps: list[dict], plans: dict
) -> list[Action]:
    m = ds.methodology["remediation"]
    gaps_by_control: dict[str, list[str]] = {}
    for g in gaps:
        if g["Gap type"] in ("Control", "Control exception", "Evidence"):
            gaps_by_control.setdefault(g["Linked controls"], []).append(g["Gap ID"])
    for g in gaps:  # requirement gaps attach to every mapped control that has an action
        if g["Gap type"] == "Requirement":
            for cid in [c for c in g["Linked controls"].split("; ") if c]:
                if cid in gaps_by_control:
                    gaps_by_control[cid].append(g["Gap ID"])

    status = {ra.risk.id: ra.appetite_status for ra in risk_assessments}
    actions = []
    for i, cid in enumerate(sorted(gaps_by_control), 1):
        ca = cas[cid]
        c = ca.control
        reqs = sorted(r.id for r in ds.requirements if cid in r.controls)
        gate_reqs = sorted(
            ra.req.id
            for ra in ras
            if "CRITICAL_CONTROL" in ra.gates and cid in ra.req.controls and ca.key_control_failed
        )
        risks = sorted(rk.id for rk in ds.risks if any(l.control_id == cid for l in rk.controls))
        above_primary = sorted(
            rk.id
            for rk in ds.risks
            if status[rk.id] != "Within appetite"
            and any(l.control_id == cid and l.relevance == "primary" for l in rk.controls)
        )
        prio, reason = _priority(ca, gate_reqs, above_primary, ca.deficient)
        plan = plans.get(cid, {})
        steps = list(plan.get("actions", []))
        ev_gaps = [e for e in ca.evidence if e.status != "Available"]
        if ev_gaps:
            steps.append(
                "Produce or refresh evidence: " + ", ".join(f"{e.evidence.id} ({e.status.lower()})" for e in ev_gaps)
            )
        if not ca.tested and not any("test" in s.lower() for s in steps):
            steps.append("Perform an operating-effectiveness test and file the workpaper")
        if c.operating_effectiveness == "Effective with exceptions" and cid not in plans:
            steps.insert(0, f"Analyse and remediate the test exceptions: {c.test_result_note}")
        if not steps:
            steps = ["Re-perform the control test and confirm the gap is closed"]
        due = ds.as_of + timedelta(days=m["due_days"][prio])
        retester = m["retester"][prio]
        if retester == c.owner:  # independence: the owner never retests its own action
            retester = "Internal Audit"
        actions.append(
            Action(
                id=f"RA-{i:03d}",
                control_id=cid,
                title=f"Remediate {c.name}",
                priority=prio,
                priority_reason=reason,
                gap_ids=sorted(set(gaps_by_control[cid])),
                requirements=reqs,
                risks=risks,
                root_cause_category=plan.get("root_cause_category", "To be confirmed"),
                root_cause=plan.get("root_cause", NOT_ANALYSED),
                action_plan=steps,
                owner=c.owner,
                accountable=ACCOUNTABLE.get(c.domain, "COO (Conducting Officer — Operations & IT)"),
                opened=ds.as_of,
                due=due,
                retest_procedure=plan.get("retest_procedure", c.test_procedure or "Re-perform the control test"),
                retester=retester,
                retest_planned=due + timedelta(days=m["retest_lag_days"]),
                closure_evidence_required=plan.get(
                    "closure_evidence",
                    "Refreshed evidence items: " + ", ".join(e.evidence.id for e in ev_gaps)
                    if ev_gaps
                    else "Retest workpaper",
                ),
                approver=m["approver"][prio],
            )
        )
    order = {"P1": 0, "P2": 1, "P3": 2}
    actions.sort(key=lambda a: (order[a.priority], a.control_id))
    for i, a in enumerate(actions, 1):
        a.id = f"RA-{i:03d}"
    return actions


def load_plans(root: Path) -> dict:
    p = Path(root) / "data" / "synthetic" / "remediation_plans.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))["plans"] if p.exists() else {}


def load_updates(root: Path) -> list[dict]:
    p = Path(root) / "data" / "synthetic" / "remediation_updates.yaml"
    if not p.exists():
        return []
    return yaml.safe_load(p.read_text(encoding="utf-8")).get("updates") or []


def apply_updates(actions: list[Action], updates: list[dict]) -> list[Action]:
    """Apply recorded workflow events in order; raise WorkflowError on any rule breach."""
    by_id = {a.id: a for a in actions}
    for u in updates:
        a = by_id.get(u["action_id"])
        if a is None:
            raise WorkflowError(f"Unknown action {u['action_id']}")
        new = u["status"]
        if new not in TRANSITIONS[a.status]:
            raise WorkflowError(f"{a.id}: transition {a.status} -> {new} not allowed")
        on = date.fromisoformat(str(u["date"]))
        by = u.get("by", "")
        if new == "Ready for retest":
            if not u.get("closure_evidence"):
                raise WorkflowError(f"{a.id}: closure evidence required before retest")
            a.closure_evidence_provided = u["closure_evidence"]
        if new in ("Retest passed", "Retest failed"):
            if not by or by == a.owner:
                raise WorkflowError(f"{a.id}: retest must be performed by someone independent of the owner")
            a.retest_performed_by, a.retest_date = by, on
            a.retest_result = "Passed" if new == "Retest passed" else "Failed"
        if new == "Closed":
            if a.retest_result != "Passed":
                raise WorkflowError(f"{a.id}: cannot close without a passed retest")
            if not by or by == a.owner:
                raise WorkflowError(f"{a.id}: closure approval must come from someone other than the owner")
            a.approved_by, a.approval_date = by, on
        if new == "Risk accepted":
            if not by or by == a.owner:
                raise WorkflowError(f"{a.id}: risk acceptance needs an approver other than the owner")
            a.approved_by, a.approval_date = by, on
        a.history.append(f"{on.isoformat()} {a.status} -> {new} by {by or 'n/a'}")
        a.status = new
    return actions


def reconcile(gaps: list[dict], actions: list[Action]) -> dict:
    """Every gap must be covered by at least one action (via its controls)."""
    covered = {g for a in actions for g in a.gap_ids}
    controls_with_action = {a.control_id for a in actions}
    uncovered = []
    for g in gaps:
        if g["Gap ID"] in covered:
            continue
        linked = [c for c in g.get("Linked controls", "").split("; ") if c]
        if not any(c in controls_with_action for c in linked):
            uncovered.append(g["Gap ID"])
    return {"gaps": len(gaps), "covered": len(gaps) - len(uncovered), "uncovered": uncovered}
