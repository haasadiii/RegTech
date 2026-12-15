"""AssessmentService: the single entry point used by the UI, the API and the tests.

Flow:   V2 synthetic dataset (YAML, read-only)
        + reviewer-approved workspace inputs (tests, evidence, reassessments, appetite)
        -> deep-copied Dataset -> V2 engine ``assess_dataset`` -> AssessmentResult
        -> remediation tracker with stable IDs + workflow events (V2 rules + V3 rules)

Nothing here re-implements a V2 calculation. Conclusion gates, residual-risk
bases, priorities and workflow transitions all come from the engine.
"""

from __future__ import annotations

import copy
import json
import shutil
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from ..controls import FAILED_RATINGS, SUFFICIENT, ControlAssessment
from ..engine import AssessmentResult, assess_dataset
from ..loaders import load_dataset
from ..models import Dataset, Evidence
from ..remediation import Action, WorkflowError, apply_updates
from .evidence_store import EvidenceStore, UploadRejected
from .logging_setup import get_logger
from .schemas import (
    AppetiteOverride,
    ControlTestInput,
    EvidenceMetadata,
    RemediationEventInput,
    ReviewDecision,
    RiskReassessment,
)
from .settings import Settings
from .workspace import Workspace, utcnow

log = get_logger("service")

# V3 explicit control conclusion states (precedence: first match wins)
STATE_INEFFECTIVE = "Ineffective"
STATE_INSUFFICIENT = "Insufficient evidence"
STATE_NOT_TESTED = "Not tested"
STATE_PARTIAL = "Partially effective"
STATE_EFFECTIVE = "Effective"
CONTROL_STATES = [STATE_EFFECTIVE, STATE_PARTIAL, STATE_INEFFECTIVE, STATE_NOT_TESTED, STATE_INSUFFICIENT]

ROLES = ("Viewer", "Assessor", "Reviewer", "Risk Committee", "Administrator")
ROLE_NOTICE = (
    "Role switching is a DEMONSTRATION feature, not a security boundary: there is no authentication. "
    "Segregation-of-duties rules are enforced on the names entered (e.g. reviewer must differ from tester)."
)


class ServiceError(ValueError):
    """User-facing validation or workflow error (safe to display)."""


@dataclass
class Snapshot:
    result: AssessmentResult
    revision: int
    include_drafts: bool
    action_meta: dict = field(default_factory=dict)
    applied: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    duration_ms: float = 0.0


def control_state(ca: ControlAssessment) -> str:
    """Map the engine's separate dimensions onto the five explicit V3 states.

    A policy document never makes a control 'Effective': only a current
    operating-effectiveness test (engine basis 'Demonstrated') can.
    """
    if ca.assessed_effectiveness in FAILED_RATINGS:
        return STATE_INEFFECTIVE
    if ca.evidence_sufficiency != SUFFICIENT:
        return STATE_INSUFFICIENT
    if not ca.tested:
        return STATE_NOT_TESTED
    if ca.assessed_effectiveness == "Partially effective":
        return STATE_PARTIAL
    return STATE_EFFECTIVE


def control_decision_trace(ca: ControlAssessment, methodology: dict) -> list[str]:
    c, ce = ca.control, methodology["control_effectiveness"]
    steps = [
        f"Implementation '{c.implementation_status}' -> factor {ca.implementation_factor}",
        f"Design '{c.design_effectiveness}' -> factor {ca.design_factor}",
        f"Operating basis: {ca.operating_basis}"
        + (
            f" (last test {c.last_test_date}, validity {ce['test_validity_months']} months)"
            if c.last_test_date
            else " (no test date)"
        ),
    ]
    if ca.operating_factor is not None:
        steps.append(f"Operating result '{c.operating_effectiveness}' -> factor {ca.operating_factor}")
    else:
        steps.append(
            f"No current test: untested credit demonstrated={ce['untested_credit']['demonstrated']}, "
            f"prudent={ce['untested_credit']['prudent']}, asserted={ce['untested_credit']['asserted']}"
        )
    steps.append("Scores (impl x design x operating): " + ", ".join(f"{b}={v:.2f}" for b, v in ca.scores.items()))
    steps.append(
        f"Engine assessed effectiveness: {ca.assessed_effectiveness}"
        + (" (untested controls are 'Not demonstrated' unless a deficiency is evident)" if not ca.tested else "")
    )
    for e in ca.evidence:
        steps.append(
            f"Evidence {e.evidence.id} dated {e.evidence.date or 'n/a'}: {e.status}"
            + (f" ({e.age_months} months vs {e.validity_months}-month validity)" if e.age_months is not None else "")
        )
    steps.append(f"Evidence sufficiency: {ca.evidence_sufficiency}")
    steps.append(f"Maturity (derived rubric): {ca.maturity_level} {ca.maturity_label}")
    steps.append(
        f"V3 state: {control_state(ca)} (precedence: Ineffective > Insufficient evidence > Not tested > Partially effective > Effective)"
    )
    if ca.key_control_failed:
        steps.append("KEY CONTROL FAILED -> CRITICAL_CONTROL gate sets every mapped requirement to 'not met'")
    return steps


def evidence_expiry(ev_date: Optional[date], validity_months: int) -> Optional[date]:
    if ev_date is None:
        return None
    # engine rule: outdated when age (days/30.4375) > validity months
    return ev_date + timedelta(days=int(validity_months * 30.4375))


class AssessmentService:
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings.from_env()
        self.root = self.settings.root
        self.ws = Workspace(self.settings.workspace_db)
        self.store = EvidenceStore(self.settings.evidence_dir, self.settings.max_upload_bytes)
        self._base: Optional[Dataset] = None
        self._baseline: Optional[AssessmentResult] = None
        self._cache: dict = {}

    # ================================================================ dataset assembly
    @property
    def base_dataset(self) -> Dataset:
        if self._base is None:
            self._base = load_dataset(self.root)
        return self._base

    def baseline(self) -> AssessmentResult:
        """Assessment of record: V2 dataset with no workspace input (what V2 reported)."""
        if self._baseline is None:
            self._baseline = assess_dataset(copy.deepcopy(self.base_dataset), root=self.root)
        return self._baseline

    @property
    def as_of(self) -> date:
        """Assessment date of record (V2: 2026-12-14). Never changes."""
        return self.base_dataset.as_of

    @property
    def assessment_date(self) -> date:
        """Current assessment date (rolled forward in the workspace to monitor remediation over time)."""
        rows = self.ws.rows("settings", "key = ?", ("assessment_date",))
        return date.fromisoformat(rows[0]["value"]) if rows else self.as_of

    def latest_input_date(self) -> date:
        dates = [date.fromisoformat(t["test_date"]) for t in self.control_tests()]
        dates += [date.fromisoformat(e["evidence_date"]) for e in self.workspace_evidence()]
        dates += [date.fromisoformat(e["event_date"]) for e in self.remediation_events()]
        return max(dates, default=self.as_of)

    def set_assessment_date(self, new: date, actor: str, role: str = "Administrator") -> None:
        if new < self.as_of:
            raise ServiceError(f"the assessment date cannot precede the assessment of record ({self.as_of})")
        if new > self.as_of + timedelta(days=730):
            raise ServiceError("the assessment date can be rolled forward by at most two years")
        if new < self.latest_input_date():
            raise ServiceError(f"recorded inputs are dated up to {self.latest_input_date()}; choose a later date")
        old = self.assessment_date
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO settings (key, value, set_by, set_at) VALUES ('assessment_date', ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, set_by=excluded.set_by, set_at=excluded.set_at",
                (new.isoformat(), actor, utcnow()),
            )
            self.ws.audit(
                con,
                actor,
                role,
                "workspace:assessment_date",
                "workspace",
                "assessment_date",
                {"from": old.isoformat(), "to": new.isoformat()},
            )

    def _check_input_date(self, d: date, what: str) -> None:
        if d > self.assessment_date:
            raise ServiceError(
                f"{what} ({d}) is after the current assessment date ({self.assessment_date}); "
                "roll the assessment date forward first (Administration page)"
            )

    def _latest(self, rows: list[dict], key: str, order=("created_at", "id")) -> dict:
        out: dict = {}
        for r in sorted(rows, key=lambda x: tuple(str(x[k]) for k in order)):
            out[r[key]] = r
        return out

    def control_tests(self, control_id: Optional[str] = None) -> list[dict]:
        if control_id:
            return self.ws.rows("control_tests", "control_id = ?", (control_id,), "id DESC")
        return self.ws.rows("control_tests", order="id DESC")

    def effective_tests(self, include_drafts: bool = False) -> dict[str, dict]:
        statuses = ("Approved", "Draft") if include_drafts else ("Approved",)
        rows = [r for r in self.control_tests() if r["status"] in statuses]
        return self._latest(rows, "control_id", order=("test_date", "id"))

    def workspace_evidence(self) -> list[dict]:
        return self.ws.rows("evidence_items", order="id")

    def build_dataset(
        self, include_drafts: bool = False, hypothetical_controls: Optional[list[str]] = None
    ) -> tuple[Dataset, dict]:
        ds = copy.deepcopy(self.base_dataset)
        ds.methodology["assessment_as_of"] = self.assessment_date.isoformat()
        applied = {"control_tests": [], "evidence": [], "superseded": [], "risk_reassessments": [], "appetite": []}
        for cid, t in self.effective_tests(include_drafts).items():
            c = ds.controls.get(cid)
            if c is None:
                continue
            c.implementation_status = t["implementation_status"]
            c.design_effectiveness = t["design_effectiveness"]
            c.operating_effectiveness = t["operating_effectiveness"]
            c.last_test_date = (
                None if t["operating_effectiveness"] == "Not tested" else date.fromisoformat(t["test_date"])
            )
            c.test_procedure = t["procedure"]
            c.test_result_note = (
                f"V3 test #{t['id']} ({t['status']}) by {t['tester']} on {t['test_date']}: "
                f"{t['sample_size']}/{t['population']} sampled ({t['sampling_method']}), {t['exceptions']} exception(s)."
                + (f" {t['exception_detail']}" if t["exception_detail"] else "")
                + (f" {t['conclusion_note']}" if t["conclusion_note"] else "")
            )
            if t["key_control"] is not None:
                c.key_control = bool(t["key_control"])
            applied["control_tests"].append({"control_id": cid, "test_id": t["id"], "status": t["status"]})
        ok_ev = ("Accepted", "Pending review") if include_drafts else ("Accepted",)
        for e in self.workspace_evidence():
            if e["review_status"] not in ok_ev or e["control_id"] not in ds.controls:
                continue
            if e["supersedes"]:
                before = len(ds.evidence)
                ds.evidence = [x for x in ds.evidence if x.id != e["supersedes"]]
                if len(ds.evidence) < before:
                    applied["superseded"].append({"old": e["supersedes"], "new": e["id"]})
            ds.evidence.append(
                Evidence(
                    e["id"],
                    e["control_id"],
                    e["title"],
                    e["evidence_type"],
                    date.fromisoformat(e["evidence_date"]),
                    f"WORKSPACE://evidence/{e['id']}",
                )
            )
            applied["evidence"].append(e["id"])
        statuses = ("Approved", "Draft") if include_drafts else ("Approved",)
        rr = [r for r in self.ws.rows("risk_reassessments", order="id") if r["status"] in statuses]
        for rid, r in self._latest(rr, "risk_id").items():
            for risk in ds.risks:
                if risk.id == rid:
                    risk.likelihood = r["likelihood"]
                    risk.impact = json.loads(r["impact"])
                    risk.likelihood_rationale = f"V3 reassessment #{r['id']} by {r['assessor']}: {r['rationale']}"
                    applied["risk_reassessments"].append(rid)
        cats = ds.methodology["risk_appetite"]["categories"]
        for cat, o in self._latest(self.ws.rows("appetite_overrides", order="id"), "category").items():
            if cat in cats:
                cats[cat]["appetite"], cats[cat]["tolerance"] = o["appetite"], o["tolerance"]
                applied["appetite"].append(cat)
        if hypothetical_controls:
            for cid in hypothetical_controls:
                c = ds.controls.get(cid)
                if c is None:
                    continue
                c.implementation_status, c.design_effectiveness, c.operating_effectiveness = (
                    "Implemented",
                    "Effective",
                    "Effective",
                )
                c.last_test_date = ds.as_of
                c.test_result_note = "HYPOTHETICAL: assumed remediated and retested effective (what-if only)."
                for ev in ds.evidence:
                    if ev.control_id == cid:
                        ev.date = ds.as_of
        return ds, applied

    def snapshot(self, include_drafts: bool = False) -> Snapshot:
        rev = self.ws.revision()
        key = (rev, include_drafts)
        if key in self._cache:
            return self._cache[key]
        t0 = time.perf_counter()
        ds, applied = self.build_dataset(include_drafts)
        res = assess_dataset(ds, root=self.root, remediation_updates=[])
        meta, warnings = self._remediation(res)
        snap = Snapshot(res, rev, include_drafts, meta, applied, warnings, round(1000 * (time.perf_counter() - t0), 1))
        self._cache = {k: v for k, v in self._cache.items() if k[0] == rev}
        self._cache[key] = snap
        log.info("recalculated", extra={"event": "recalc", "duration_ms": snap.duration_ms, "outcome": f"rev={rev}"})
        return snap

    def result(self, include_drafts: bool = False) -> AssessmentResult:
        return self.snapshot(include_drafts).result

    def hypothetical(self, controls: list[str]) -> AssessmentResult:
        """What-if: selected controls assumed remediated. Never persisted, never mixed with observed results."""
        ds, _ = self.build_dataset(False, hypothetical_controls=controls)
        return assess_dataset(ds, root=self.root, remediation_updates=[])

    # ================================================================ remediation
    def _action_id_for(self, control_id: str, baseline_ids: dict) -> str:
        if control_id in baseline_ids:
            return baseline_ids[control_id]
        rows = self.ws.rows("action_ids", "control_id = ?", (control_id,))
        if rows:
            return rows[0]["action_id"]
        with self.ws.transaction() as con:
            n = con.execute("SELECT COUNT(*) FROM action_ids").fetchone()[0]
            aid = f"RA-{101 + n:03d}"
            con.execute("INSERT INTO action_ids VALUES (?,?)", (control_id, aid))
        return aid

    def _remediation(self, res: AssessmentResult) -> tuple[dict, list]:
        base = self.baseline()
        baseline_ids = {a.control_id: a.id for a in base.actions}
        live = {a.control_id: a for a in res.actions}
        actions: list[Action] = []
        meta: dict = {}
        base_by_control = {a.control_id: a for a in base.actions}
        for a in live.values():
            a.id = self._action_id_for(a.control_id, baseline_ids)
            if a.control_id in base_by_control:  # opened at the assessment of record: keep its dates
                b = base_by_control[a.control_id]
                a.opened, a.due, a.retest_planned = b.opened, b.due, b.retest_planned
            actions.append(a)
            meta[a.id] = {
                "gap_currently_observed": True,
                "origin": "Assessment of record (V2)"
                if a.control_id in baseline_ids
                else "Raised from V3 workspace results",
            }
        for a in base.actions:
            if a.control_id not in live:
                carried = copy.deepcopy(a)
                carried.status, carried.history = "Open", []
                actions.append(carried)
                meta[a.id] = {
                    "gap_currently_observed": False,
                    "origin": "Assessment of record (V2)",
                    "note": "Gap no longer observed in the current recalculation; closure still requires the full workflow.",
                }
        warnings = []
        events = self.ws.rows("remediation_events", order="id")
        updates = [self._to_update(e) for e in events]
        try:
            apply_updates(actions, updates)
        except WorkflowError as exc:  # stored events were validated on entry; report rather than hide
            warnings.append(f"Stored remediation events could not be replayed: {exc}")
        order = {"P1": 0, "P2": 1, "P3": 2}
        actions.sort(key=lambda a: (order[a.priority], a.id))
        res.actions = actions
        return meta, warnings

    @staticmethod
    def _to_update(e: dict) -> dict:
        u = {"action_id": e["action_id"], "status": e["status"], "date": e["event_date"], "by": e["actor"]}
        if e["closure_evidence_id"]:
            u["closure_evidence"] = e["closure_evidence_id"]
        return u

    def remediation_events(self, action_id: Optional[str] = None) -> list[dict]:
        if action_id:
            return self.ws.rows("remediation_events", "action_id = ?", (action_id,), "id")
        return self.ws.rows("remediation_events", order="id")

    def record_remediation_event(self, inp: RemediationEventInput, role: str = "Assessor") -> dict:
        snap = self.snapshot()
        actions = {a.id: a for a in snap.result.actions}
        a = actions.get(inp.action_id)
        if a is None:
            raise ServiceError(f"unknown action {inp.action_id}")
        prior = self.remediation_events(inp.action_id)
        self._check_input_date(inp.event_date, "event date")
        if inp.event_date < a.opened:
            raise ServiceError("event date is before the action was opened")
        if prior and inp.event_date < date.fromisoformat(prior[-1]["event_date"]):
            raise ServiceError("event date is before the previous workflow event")
        ca = snap.result.controls[a.control_id]
        if inp.status == "Ready for retest":
            ev = {e["id"]: e for e in self.workspace_evidence()}.get(inp.closure_evidence_id or "")
            if ev is None or ev["review_status"] != "Accepted":
                raise ServiceError("closure evidence must be an ACCEPTED item in the evidence register")
            if ev["control_id"] != a.control_id:
                raise ServiceError("closure evidence must relate to the action's control")
            if date.fromisoformat(ev["evidence_date"]) < a.opened:
                raise ServiceError("closure evidence predates the action")
        if inp.status == "Retest passed":
            tests = [
                t
                for t in self.control_tests(a.control_id)
                if t["status"] == "Approved"
                and date.fromisoformat(t["test_date"]) >= a.opened
                and t["tester"] != a.owner
                and t["implementation_status"] == "Implemented"
                and t["design_effectiveness"] == "Effective"
                and t["operating_effectiveness"] in ("Effective", "Effective with exceptions")
            ]
            if not tests:
                raise ServiceError(
                    "'Retest passed' needs an APPROVED independent control test (tester other than the owner) "
                    "dated on/after the action was opened, concluding Implemented / Effective design / effective operation"
                )
            if inp.actor != tests[0]["tester"]:
                raise ServiceError(
                    f"the retest result must be recorded by the independent tester ({tests[0]['tester']})"
                )
        if inp.status == "Closed":
            retester = next((e["actor"] for e in reversed(prior) if e["status"] == "Retest passed"), None)
            if retester and inp.actor == retester:
                raise ServiceError(
                    "closure approval must come from someone other than the retester (segregation of duties)"
                )
            if ca.assessed_effectiveness != "Effective" or not ca.tested or ca.evidence_sufficiency != SUFFICIENT:
                raise ServiceError(
                    "closure criteria not met in the current recalculation: the control must be Effective on a "
                    f"demonstrated basis with sufficient evidence (now: {ca.assessed_effectiveness}, "
                    f"{ca.operating_basis}, evidence {ca.evidence_sufficiency})"
                )
        # Dry run through the V2 workflow engine (transition rules, independence, approvals)
        trial = copy.deepcopy([x for x in self.result_actions_fresh()])
        try:
            apply_updates(
                trial,
                [self._to_update(e) for e in self.remediation_events()]
                + [
                    {
                        "action_id": inp.action_id,
                        "status": inp.status,
                        "date": inp.event_date.isoformat(),
                        "by": inp.actor,
                        **({"closure_evidence": inp.closure_evidence_id} if inp.closure_evidence_id else {}),
                    }
                ],
            )
        except WorkflowError as exc:
            raise ServiceError(str(exc)) from None
        with self.ws.transaction() as con:
            cur = con.execute(
                "INSERT INTO remediation_events (control_id, action_id, status, event_date, actor, comment, closure_evidence_id, acceptance_expiry, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    a.control_id,
                    inp.action_id,
                    inp.status,
                    inp.event_date.isoformat(),
                    inp.actor,
                    inp.comment,
                    inp.closure_evidence_id,
                    inp.acceptance_expiry.isoformat() if inp.acceptance_expiry else None,
                    utcnow(),
                ),
            )
            self.ws.audit(
                con,
                inp.actor,
                role,
                f"remediation:{inp.status}",
                "remediation_action",
                inp.action_id,
                {
                    "event_id": cur.lastrowid,
                    "from": a.status,
                    "to": inp.status,
                    "comment": inp.comment,
                    "closure_evidence": inp.closure_evidence_id,
                },
            )
        return {"action_id": inp.action_id, "from": a.status, "to": inp.status}

    def result_actions_fresh(self) -> list[Action]:
        """Current action list with every status reset to Open (for replaying events)."""
        out = []
        for a in self.snapshot().result.actions:
            b = copy.deepcopy(a)
            b.status, b.history = "Open", []
            b.closure_evidence_provided = b.retest_performed_by = b.retest_date = b.approved_by = b.approval_date = None
            b.retest_result = "Not performed"
            out.append(b)
        return out

    # ================================================================ control tests
    def submit_control_test(self, inp: ControlTestInput, role: str = "Assessor") -> int:
        if inp.control_id not in self.base_dataset.controls:
            raise ServiceError(f"unknown control {inp.control_id}")
        self._check_input_date(inp.test_date, "test date")
        with self.ws.transaction() as con:
            cur = con.execute(
                "INSERT INTO control_tests (control_id, test_date, implementation_status, design_effectiveness, operating_effectiveness, "
                "procedure, population, sample_size, sampling_method, exceptions, exception_detail, conclusion_note, tester, key_control, "
                "status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    inp.control_id,
                    inp.test_date.isoformat(),
                    inp.implementation_status,
                    inp.design_effectiveness,
                    inp.operating_effectiveness,
                    inp.procedure,
                    inp.population,
                    inp.sample_size,
                    inp.sampling_method,
                    inp.exceptions,
                    inp.exception_detail,
                    inp.conclusion_note,
                    inp.tester,
                    None if inp.key_control is None else int(inp.key_control),
                    "Draft",
                    utcnow(),
                ),
            )
            tid = cur.lastrowid
            self.ws.audit(
                con,
                inp.tester,
                role,
                "control_test:submitted",
                "control",
                inp.control_id,
                {"test_id": tid, **inp.model_dump(mode="json")},
            )
        return tid

    def review_control_test(self, test_id: int, dec: ReviewDecision, role: str = "Reviewer") -> None:
        rows = self.ws.rows("control_tests", "id = ?", (int(test_id),))
        if not rows:
            raise ServiceError("unknown test")
        t = rows[0]
        if t["status"] != "Draft":
            raise ServiceError(f"test #{test_id} is already {t['status']}")
        if dec.reviewer == t["tester"]:
            raise ServiceError("the reviewer must be independent of the tester")
        status = "Approved" if dec.decision == "Approve" else "Rejected"
        with self.ws.transaction() as con:
            con.execute(
                "UPDATE control_tests SET status=?, reviewer=?, review_comment=?, reviewed_at=? WHERE id=? AND status='Draft'",
                (status, dec.reviewer, dec.comment, utcnow(), int(test_id)),
            )
            self.ws.audit(
                con,
                dec.reviewer,
                role,
                f"control_test:{status.lower()}",
                "control",
                t["control_id"],
                {"test_id": int(test_id), "comment": dec.comment},
            )

    # ================================================================ evidence
    def _next_evidence_id(self) -> str:
        nums = [int(e.id.split("-")[1]) for e in self.base_dataset.evidence]
        nums += [int(e["id"].split("-")[1]) for e in self.workspace_evidence()]
        return f"EVD-{max(100, max(nums)) + 1:03d}"

    def register_evidence(
        self, meta: EvidenceMetadata, filename: str, data: bytes, actor: str, role: str = "Assessor"
    ) -> str:
        if meta.control_id not in self.base_dataset.controls:
            raise ServiceError(f"unknown control {meta.control_id}")
        known_reqs = {r.id for r in self.base_dataset.requirements}
        bad = [r for r in meta.requirement_ids if r not in known_reqs]
        if bad:
            raise ServiceError(f"unknown requirement(s): {', '.join(bad)}")
        if meta.supersedes:
            known = {e.id: e.control_id for e in self.base_dataset.evidence} | {
                e["id"]: e["control_id"] for e in self.workspace_evidence()
            }
            if meta.supersedes not in known:
                raise ServiceError(f"cannot supersede unknown evidence {meta.supersedes}")
            if known[meta.supersedes] != meta.control_id:
                raise ServiceError("superseded evidence must belong to the same control")
        self._check_input_date(meta.evidence_date, "evidence date")
        eid = self._next_evidence_id()
        try:
            vf, stored = self.store.save(eid, 1, filename, data)
        except UploadRejected as exc:
            self._audit_rejection(actor, role, filename, str(exc))
            raise ServiceError(f"upload rejected: {exc}") from None
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO evidence_items (id, control_id, title, evidence_type, classification, owner, evidence_date, requirement_ids, "
                "supersedes, description, review_status, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    eid,
                    meta.control_id,
                    meta.title,
                    meta.evidence_type,
                    meta.classification,
                    meta.owner,
                    meta.evidence_date.isoformat(),
                    json.dumps(meta.requirement_ids),
                    meta.supersedes,
                    meta.description,
                    "Pending review",
                    actor,
                    utcnow(),
                ),
            )
            con.execute(
                "INSERT INTO evidence_versions (evidence_id, version, original_filename, stored_name, sha256, size_bytes, detected_type, uploaded_by, uploaded_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (eid, 1, vf.display_name, stored, vf.sha256, len(vf.data), vf.detected_type, actor, utcnow()),
            )
            self.ws.audit(
                con,
                actor,
                role,
                "evidence:registered",
                "evidence",
                eid,
                {
                    "control_id": meta.control_id,
                    "sha256": vf.sha256,
                    "size": len(vf.data),
                    "file": vf.display_name,
                    "supersedes": meta.supersedes,
                    "synthetic_confirmation": True,
                },
            )
        return eid

    def add_evidence_version(
        self, evidence_id: str, filename: str, data: bytes, actor: str, role: str = "Assessor"
    ) -> int:
        items = [e for e in self.workspace_evidence() if e["id"] == evidence_id]
        if not items:
            raise ServiceError("only workspace evidence can be versioned (V2 synthetic items are read-only)")
        versions = self.ws.rows("evidence_versions", "evidence_id = ?", (evidence_id,), "version")
        n = (versions[-1]["version"] if versions else 0) + 1
        try:
            vf, stored = self.store.save(evidence_id, n, filename, data)
        except UploadRejected as exc:
            self._audit_rejection(actor, role, filename, str(exc))
            raise ServiceError(f"upload rejected: {exc}") from None
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO evidence_versions (evidence_id, version, original_filename, stored_name, sha256, size_bytes, detected_type, uploaded_by, uploaded_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (evidence_id, n, vf.display_name, stored, vf.sha256, len(vf.data), vf.detected_type, actor, utcnow()),
            )
            con.execute(
                "UPDATE evidence_items SET review_status='Pending review', reviewer=NULL, review_comment=NULL, reviewed_at=NULL WHERE id=?",
                (evidence_id,),
            )
            self.ws.audit(
                con, actor, role, "evidence:new_version", "evidence", evidence_id, {"version": n, "sha256": vf.sha256}
            )
        return n

    def review_evidence(self, evidence_id: str, dec: ReviewDecision, role: str = "Reviewer") -> None:
        items = [e for e in self.workspace_evidence() if e["id"] == evidence_id]
        if not items:
            raise ServiceError("unknown workspace evidence")
        e = items[0]
        if e["review_status"] != "Pending review":
            raise ServiceError(f"evidence is already {e['review_status']}")
        if dec.reviewer in (e["created_by"], e["owner"]):
            raise ServiceError("the reviewer must differ from the uploader and the evidence owner")
        status = "Accepted" if dec.decision == "Approve" else "Rejected"
        with self.ws.transaction() as con:
            con.execute(
                "UPDATE evidence_items SET review_status=?, reviewer=?, review_comment=?, reviewed_at=? WHERE id=?",
                (status, dec.reviewer, dec.comment, utcnow(), evidence_id),
            )
            self.ws.audit(
                con, dec.reviewer, role, f"evidence:{status.lower()}", "evidence", evidence_id, {"comment": dec.comment}
            )

    def evidence_versions(self, evidence_id: Optional[str] = None) -> list[dict]:
        if evidence_id:
            return self.ws.rows("evidence_versions", "evidence_id = ?", (evidence_id,), "version")
        return self.ws.rows("evidence_versions", order="evidence_id, version")

    def verify_evidence_integrity(self) -> list[dict]:
        return [
            {
                "Evidence": v["evidence_id"],
                "Version": v["version"],
                "SHA-256": v["sha256"],
                "Integrity": "OK" if self.store.verify(v["stored_name"], v["sha256"]) else "MISMATCH / MISSING",
            }
            for v in self.evidence_versions()
        ]

    def _audit_rejection(self, actor: str, role: str, filename: str, reason: str) -> None:
        from .evidence_store import safe_display_name

        with self.ws.transaction() as con:
            self.ws.audit(
                con,
                actor,
                role,
                "evidence:upload_rejected",
                "evidence",
                "-",
                {"file": safe_display_name(filename), "reason": reason},
            )

    def evidence_register(self, monitoring_date: Optional[date] = None, include_drafts: bool = False) -> list[dict]:
        """All evidence (V2 synthetic + workspace) with engine status and expiry monitoring."""
        res = self.result(include_drafts)
        mon = monitoring_date or self.assessment_date
        ws = {e["id"]: e for e in self.workspace_evidence()}
        reqs_by_control: dict[str, list[str]] = {}
        for r in self.base_dataset.requirements:
            for c in r.controls:
                reqs_by_control.setdefault(c, []).append(r.id)
        seen, rows = set(), []
        for cid, ca in res.controls.items():
            for es in ca.evidence:
                e = es.evidence
                seen.add(e.id)
                w = ws.get(e.id)
                exp = evidence_expiry(e.date, es.validity_months)
                rows.append(
                    {
                        "Evidence ID": e.id,
                        "Control ID": cid,
                        "Control": ca.control.name,
                        "Title": e.title,
                        "Type": e.evidence_type,
                        "Source": "V3 workspace" if w else "V2 synthetic dataset",
                        "Owner": w["owner"] if w else ca.control.owner,
                        "Classification": w["classification"] if w else "Internal (synthetic)",
                        "Evidence date": e.date.isoformat() if e.date else "",
                        "Validity (months)": es.validity_months,
                        "Expires on": exp.isoformat() if exp else "",
                        "Days to expiry (monitoring date)": (exp - mon).days if exp else None,
                        "Engine status (as of assessment)": es.status,
                        "Review status": w["review_status"] if w else "Accepted (V2 baseline)",
                        "Requirements": "; ".join(json.loads(w["requirement_ids"]))
                        if w and json.loads(w["requirement_ids"])
                        else "; ".join(reqs_by_control.get(cid, [])),
                        "Supersedes": (w or {}).get("supersedes") or "",
                        "Used in conclusions": "Yes",
                    }
                )
        for eid, w in ws.items():
            if eid in seen:
                continue
            rows.append(
                {
                    "Evidence ID": eid,
                    "Control ID": w["control_id"],
                    "Control": self.base_dataset.controls[w["control_id"]].name,
                    "Title": w["title"],
                    "Type": w["evidence_type"],
                    "Source": "V3 workspace",
                    "Owner": w["owner"],
                    "Classification": w["classification"],
                    "Evidence date": w["evidence_date"],
                    "Validity (months)": None,
                    "Expires on": "",
                    "Days to expiry (monitoring date)": None,
                    "Engine status (as of assessment)": "Not used",
                    "Review status": w["review_status"],
                    "Requirements": "; ".join(json.loads(w["requirement_ids"])),
                    "Supersedes": w["supersedes"] or "",
                    "Used in conclusions": "No — "
                    + ("awaiting review" if w["review_status"] == "Pending review" else "rejected"),
                }
            )
        superseded = {s["old"] for s in self.snapshot(include_drafts).applied["superseded"]}
        for e in self.base_dataset.evidence:
            if e.id in superseded:
                rows.append(
                    {
                        "Evidence ID": e.id,
                        "Control ID": e.control_id,
                        "Control": self.base_dataset.controls[e.control_id].name,
                        "Title": e.title,
                        "Type": e.evidence_type,
                        "Source": "V2 synthetic dataset",
                        "Owner": self.base_dataset.controls[e.control_id].owner,
                        "Classification": "Internal (synthetic)",
                        "Evidence date": e.date.isoformat() if e.date else "",
                        "Validity (months)": None,
                        "Expires on": "",
                        "Days to expiry (monitoring date)": None,
                        "Engine status (as of assessment)": "Superseded",
                        "Review status": "Accepted (V2 baseline)",
                        "Requirements": "; ".join(reqs_by_control.get(e.control_id, [])),
                        "Supersedes": "",
                        "Used in conclusions": "No — superseded",
                    }
                )
        return sorted(rows, key=lambda r: r["Evidence ID"])

    # ================================================================ risk inputs
    def submit_risk_reassessment(self, inp: RiskReassessment, role: str = "Assessor") -> int:
        if inp.risk_id not in {r.id for r in self.base_dataset.risks}:
            raise ServiceError("unknown risk")
        with self.ws.transaction() as con:
            cur = con.execute(
                "INSERT INTO risk_reassessments (risk_id, likelihood, impact, rationale, assessor, status, created_at) VALUES (?,?,?,?,?,?,?)",
                (
                    inp.risk_id,
                    inp.likelihood,
                    json.dumps(inp.impact, sort_keys=True),
                    inp.rationale,
                    inp.assessor,
                    "Draft",
                    utcnow(),
                ),
            )
            self.ws.audit(
                con,
                inp.assessor,
                role,
                "risk:reassessment_submitted",
                "risk",
                inp.risk_id,
                {"id": cur.lastrowid, **inp.model_dump()},
            )
        return cur.lastrowid

    def review_risk_reassessment(self, rid: int, dec: ReviewDecision, role: str = "Reviewer") -> None:
        rows = self.ws.rows("risk_reassessments", "id = ?", (int(rid),))
        if not rows or rows[0]["status"] != "Draft":
            raise ServiceError("reassessment not found or already reviewed")
        if dec.reviewer == rows[0]["assessor"]:
            raise ServiceError("the reviewer must be independent of the assessor")
        status = "Approved" if dec.decision == "Approve" else "Rejected"
        with self.ws.transaction() as con:
            con.execute(
                "UPDATE risk_reassessments SET status=?, reviewer=?, review_comment=?, reviewed_at=? WHERE id=?",
                (status, dec.reviewer, dec.comment, utcnow(), int(rid)),
            )
            self.ws.audit(
                con,
                dec.reviewer,
                role,
                f"risk:reassessment_{status.lower()}",
                "risk",
                rows[0]["risk_id"],
                {"id": int(rid)},
            )

    def set_appetite(self, inp: AppetiteOverride, role: str = "Risk Committee") -> None:
        cats = self.base_dataset.methodology["risk_appetite"]["categories"]
        if inp.category not in cats:
            raise ServiceError("unknown risk category")
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO appetite_overrides (category, appetite, tolerance, rationale, set_by, created_at) VALUES (?,?,?,?,?,?)",
                (inp.category, inp.appetite, inp.tolerance, inp.rationale, inp.set_by, utcnow()),
            )
            self.ws.audit(
                con,
                inp.set_by,
                role,
                "risk:appetite_changed",
                "appetite",
                inp.category,
                {
                    "from": cats[inp.category],
                    "to": {"appetite": inp.appetite, "tolerance": inp.tolerance},
                    "rationale": inp.rationale,
                },
            )

    # ================================================================ administration
    def reset_workspace(self, actor: str = "Administrator") -> None:
        """Clean reset: delete the workspace DB and evidence files (only inside the configured var paths)."""
        db, ev = self.settings.workspace_db.resolve(), self.settings.evidence_dir.resolve()
        for p in (db, Path(str(db) + "-wal"), Path(str(db) + "-shm")):
            if p.exists():
                p.unlink()
        if ev.exists() and ev.name == "evidence":
            shutil.rmtree(ev)
        self.ws = Workspace(self.settings.workspace_db)
        self.store = EvidenceStore(self.settings.evidence_dir, self.settings.max_upload_bytes)
        self._cache.clear()
        with self.ws.transaction() as con:
            self.ws.audit(
                con,
                actor,
                "Administrator",
                "workspace:reset",
                "workspace",
                "-",
                {"note": "clean reset to V2 assessment of record"},
            )
