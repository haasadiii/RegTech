"""DORA operational-resilience workspace (V3).

Incident classification implements Commission Delegated Regulation (EU)
2024/1772, Articles 6, 8(1) and 9 (materiality thresholds), and report time
limits implement Commission Delegated Regulation (EU) 2025/301, Article 5.
Both texts were read on the Official Journal (see verification_v3_checks.yaml:
LEVEL2-1772-*, LEVEL2-301-*).

Simplifications (documented, also shown in the UI):
* recurring-incident aggregation (RTS 2024/1772 Art. 8(2)) is not implemented;
* the reputational criterion (Art. 2) is a single yes/no input;
* weekend extension (RTS 2025/301 Art. 5(4)) is applied for weekends only;
  Luxembourg bank holidays are not modelled; ACFM is assumed not to fall under
  Art. 5(5)/(6) (assumption, not verified with the CSSF);
* this tool NEVER submits anything to the CSSF or CNPD. It prepares
  illustrative report drafts and deadline calendars only.
"""

from __future__ import annotations

import csv
import io
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .schemas import clean_name, clean_text
from .workspace import Workspace, utcnow

INCIDENT_STATES = ["Detected", "Classified", "Escalated", "Under investigation", "Remediation", "Closed"]
INCIDENT_TRANSITIONS = {
    "Detected": {"Classified"},
    "Classified": {"Escalated", "Under investigation"},
    "Escalated": {"Under investigation"},
    "Under investigation": {"Remediation", "Closed"},
    "Remediation": {"Closed"},
    "Closed": set(),
}
NOT_SUBMITTED = (
    "Illustrative draft only: this tool does not submit reports to the CSSF, the CNPD or any authority. "
    "Official submission follows Circular CSSF 25/893 (as amended) and the ITS (EU) 2025/302 templates."
)


def load_v3(root: Path, name: str) -> dict:
    return yaml.safe_load((Path(root) / "data" / "synthetic" / "v3" / name).read_text(encoding="utf-8"))


# ======================================================================= classification
class ClassificationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    critical_services_affected: bool = False
    authorised_services_affected: bool = False
    malicious_unauthorised_access: bool = False
    clients_affected_pct: float = Field(0, ge=0, le=100)
    clients_affected_count: int = Field(0, ge=0, le=100_000_000)
    counterparts_affected_pct: float = Field(0, ge=0, le=100)
    transactions_affected_pct: float = Field(0, ge=0, le=100)
    relevant_clients_affected: bool = False
    reputational_impact: bool = False
    duration_hours: float = Field(0, ge=0, le=10_000)
    cif_service_downtime_hours: float = Field(0, ge=0, le=10_000)
    member_states_affected: int = Field(1, ge=0, le=30)
    data_loss_adverse_impact: bool = False
    economic_impact_eur: float = Field(0, ge=0, le=1e11)


@dataclass
class Classification:
    major: bool
    critical_services: bool
    thresholds: dict  # criterion -> (met: bool, reason)
    other_thresholds_met: int
    malicious_access_threshold: bool
    explanation: list


def classify(inp: ClassificationInput) -> Classification:
    """RTS 2024/1772: critical services (Art. 6) AND (Art. 9(5)(b) met OR >= 2 other thresholds of Art. 9(1)-(6))."""
    critical = inp.critical_services_affected or inp.authorised_services_affected or inp.malicious_unauthorised_access
    t = {}
    c1 = []
    if inp.clients_affected_pct > 10:
        c1.append(f"clients affected {inp.clients_affected_pct}% > 10% (Art. 9(1)(a))")
    if inp.clients_affected_count > 100_000:
        c1.append(f"clients affected {inp.clients_affected_count:,} > 100 000 (Art. 9(1)(b))")
    if inp.counterparts_affected_pct > 30:
        c1.append(f"financial counterparts {inp.counterparts_affected_pct}% > 30% (Art. 9(1)(c))")
    if inp.transactions_affected_pct > 10:
        c1.append(f"transactions {inp.transactions_affected_pct}% > 10% of daily average (Art. 9(1)(d)/(e))")
    if inp.relevant_clients_affected:
        c1.append("relevant clients/counterparts affected (Art. 9(1)(f))")
    t["Clients, counterparts and transactions"] = (bool(c1), "; ".join(c1) or "below thresholds")
    t["Reputational impact"] = (
        inp.reputational_impact,
        "Art. 2 condition reported" if inp.reputational_impact else "none reported",
    )
    dur = []
    if inp.duration_hours > 24:
        dur.append(f"duration {inp.duration_hours}h > 24h (Art. 9(3)(a))")
    if inp.cif_service_downtime_hours > 2:
        dur.append(f"CIF service downtime {inp.cif_service_downtime_hours}h > 2h (Art. 9(3)(b))")
    t["Duration and service downtime"] = (bool(dur), "; ".join(dur) or "below thresholds")
    t["Geographical spread"] = (
        inp.member_states_affected >= 2,
        f"{inp.member_states_affected} Member State(s); threshold: two or more (Art. 9(4))",
    )
    t["Data losses"] = (
        inp.data_loss_adverse_impact,
        "adverse impact on availability/authenticity/integrity/confidentiality of data (Art. 9(5)(a))"
        if inp.data_loss_adverse_impact
        else "no adverse data impact reported",
    )
    t["Economic impact"] = (
        inp.economic_impact_eur > 100_000,
        f"EUR {inp.economic_impact_eur:,.0f}; threshold EUR 100 000 (Art. 9(6))",
    )
    others = sum(1 for v in t.values() if v[0])
    major = critical and (inp.malicious_unauthorised_access or others >= 2)
    expl = [
        f"Critical services affected (RTS Art. 6): {'YES' if critical else 'NO'}"
        + (
            " — "
            + ", ".join(
                x
                for x, f in [
                    ("ICT services supporting a CIF", inp.critical_services_affected),
                    ("authorised/supervised financial services", inp.authorised_services_affected),
                    ("successful malicious unauthorised access", inp.malicious_unauthorised_access),
                ]
                if f
            )
            if critical
            else ""
        ),
        f"Malicious unauthorised access threshold (Art. 9(5)(b)): {'MET' if inp.malicious_unauthorised_access else 'not met'}",
        f"Other materiality thresholds met: {others} of 6 (two or more required)",
        "Conclusion (Art. 8(1)): "
        + (
            "MAJOR ICT-related incident -> reporting obligation under DORA Art. 19(1)"
            if major
            else "not major (record and monitor; Art. 17(2) recording still applies)"
        ),
        "Not modelled: recurring-incident aggregation (Art. 8(2)).",
    ]
    return Classification(major, critical, t, others, inp.malicious_unauthorised_access, expl)


def _next_working_noon(dt: datetime) -> datetime:
    d = dt
    while d.weekday() >= 5:
        d = (d + timedelta(days=1)).replace(hour=12, minute=0)
    return d


def report_deadlines(
    aware_at: datetime,
    classified_at: datetime,
    initial_submitted: Optional[datetime] = None,
    intermediate_submitted: Optional[datetime] = None,
    weekend_rule: bool = True,
) -> list[dict]:
    """RTS 2025/301 Art. 5(1)-(2), (4). Returns deadline rows; never claims a submission."""
    if classified_at < aware_at:
        raise ValueError("classification cannot precede awareness")
    if classified_at <= aware_at + timedelta(hours=24):
        initial = min(classified_at + timedelta(hours=4), aware_at + timedelta(hours=24))
        basis = "4h from classification, and no later than 24h from awareness (Art. 5(1)(a))"
    else:
        initial = classified_at + timedelta(hours=4)
        basis = "classified as major after 24h: 4h from classification (Art. 5(2))"
    rows = [{"Report": "Initial notification", "Deadline": initial, "Basis": basis}]
    base_inter = initial_submitted or initial
    inter = base_inter + timedelta(hours=72)
    rows.append(
        {
            "Report": "Intermediate report",
            "Deadline": inter,
            "Basis": "72h from submission of the initial notification (Art. 5(1)(b))"
            + ("" if initial_submitted else " — computed from the initial deadline because no submission is recorded"),
        }
    )
    base_final = intermediate_submitted or inter
    m = base_final.month % 12 + 1
    y = base_final.year + (1 if base_final.month == 12 else 0)
    day = min(base_final.day, [31, 29 if y % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    final = base_final.replace(year=y, month=m, day=day)
    rows.append(
        {
            "Report": "Final report",
            "Deadline": final,
            "Basis": "one month after the (latest) intermediate report (Art. 5(1)(c))",
        }
    )
    for r in rows:
        r["Weekend extension (Art. 5(4))"] = ""
        if weekend_rule and r["Deadline"].weekday() >= 5:
            r["Weekend extension (Art. 5(4))"] = (
                _next_working_noon(r["Deadline"]).strftime("%Y-%m-%d %H:%M")
                + " (noon, next working day; bank holidays not modelled)"
            )
    return rows


def gdpr_breach_deadline(aware_at: datetime) -> dict:
    return {
        "Report": "GDPR Art. 33 notification to the CNPD (if risk to individuals)",
        "Deadline": aware_at + timedelta(hours=72),
        "Basis": "without undue delay and, where feasible, within 72h of awareness (GDPR Art. 33(1))",
        "Weekend extension (Art. 5(4))": "n/a",
    }


# ======================================================================= incident workflow
class IncidentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=5, max_length=200)
    category: str = Field(min_length=3, max_length=80)
    aware_at: datetime
    cif: list[str] = Field(default_factory=list, max_length=6)
    third_parties: list[str] = Field(default_factory=list, max_length=20)
    personal_data_breach: bool = False
    reported_by: str

    @field_validator("title", "category")
    @classmethod
    def _t(cls, v):
        return clean_text(v, 200)

    @field_validator("reported_by")
    @classmethod
    def _n(cls, v):
        return clean_name(v)


class IncidentService:
    def __init__(self, root: Path, ws: Workspace):
        self.root, self.ws = Path(root), ws

    def seeded(self) -> list[dict]:
        return load_v3(self.root, "incidents.yaml")["incidents"]

    def all(self) -> list[dict]:
        """Seeded (synthetic register) + workspace incidents, each with current status, events and classification."""
        out = []
        ws_rows = {r["id"]: r for r in self.ws.rows("incidents", order="id")}
        ev_rows = defaultdict(list)
        for e in self.ws.rows("incident_events", order="id"):
            ev_rows[e["incident_id"]].append(
                {"status": e["status"], "at": e["event_time"], "by": e["actor"], "note": e["comment"]}
            )
        for inc in self.seeded():
            rec = json.loads(json.dumps(inc))
            if inc["id"] in ws_rows:  # classification updated in workspace
                rec.update(json.loads(ws_rows[inc["id"]]["payload"]))
            rec["events"] = rec.get("events", []) + ev_rows.get(inc["id"], [])
            rec["status"] = rec["events"][-1]["status"] if rec["events"] else rec.get("status", "Detected")
            rec["source"] = "Synthetic register"
            out.append(rec)
        for iid, row in ws_rows.items():
            if iid in {i["id"] for i in self.seeded()}:
                continue
            rec = json.loads(row["payload"])
            rec["events"] = ev_rows.get(iid, [])
            rec["status"] = rec["events"][-1]["status"] if rec["events"] else "Detected"
            rec["source"] = "V3 workspace"
            out.append(rec)
        for rec in out:
            if rec.get("inputs"):
                c = classify(ClassificationInput(**rec["inputs"]))
                rec["major"], rec["classification"] = c.major, c
            else:
                rec["major"], rec["classification"] = None, None
        return out

    def create(self, inp: IncidentInput, role: str = "Assessor") -> str:
        existing = [i["id"] for i in self.all()]
        year = inp.aware_at.year
        n = 1 + max([int(x.split("-")[2]) for x in existing if x.startswith(f"INC-{year}-")] or [100])
        iid = f"INC-{year}-{n:03d}"
        payload = {
            "id": iid,
            "title": inp.title,
            "category": inp.category,
            "aware_at": inp.aware_at.isoformat(timespec="minutes"),
            "cif": inp.cif,
            "third_parties": inp.third_parties,
            "personal_data_breach": inp.personal_data_breach,
            "synthetic": True,
        }
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO incidents (id, payload, status, created_at, updated_at) VALUES (?,?,?,?,?)",
                (iid, json.dumps(payload), "Detected", utcnow(), utcnow()),
            )
            con.execute(
                "INSERT INTO incident_events (incident_id, status, event_time, actor, comment, created_at) VALUES (?,?,?,?,?,?)",
                (iid, "Detected", payload["aware_at"], inp.reported_by, "Incident recorded", utcnow()),
            )
            self.ws.audit(con, inp.reported_by, role, "incident:created", "incident", iid, payload)
        return iid

    def classify_and_record(
        self, iid: str, inputs: ClassificationInput, classified_at: datetime, actor: str, role: str = "Assessor"
    ) -> Classification:
        actor = clean_name(actor)
        inc = {i["id"]: i for i in self.all()}.get(iid)
        if inc is None:
            raise ValueError("unknown incident")
        if inc["status"] != "Detected":
            raise ValueError(f"incident is '{inc['status']}'; classification is recorded from 'Detected'")
        aware = datetime.fromisoformat(inc["aware_at"])
        if classified_at < aware:
            raise ValueError("classification cannot precede awareness")
        c = classify(inputs)
        payload = {k: v for k, v in inc.items() if k not in ("events", "status", "classification", "major", "source")}
        payload.update({"inputs": inputs.model_dump(), "classified_at": classified_at.isoformat(timespec="minutes")})
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO incidents (id, payload, status, created_at, updated_at) VALUES (?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, status=excluded.status, updated_at=excluded.updated_at",
                (iid, json.dumps(payload), "Classified", utcnow(), utcnow()),
            )
            con.execute(
                "INSERT INTO incident_events (incident_id, status, event_time, actor, comment, created_at) VALUES (?,?,?,?,?,?)",
                (iid, "Classified", payload["classified_at"], actor, "MAJOR" if c.major else "Not major", utcnow()),
            )
            self.ws.audit(
                con,
                actor,
                role,
                "incident:classified",
                "incident",
                iid,
                {"major": c.major, "thresholds_met": c.other_thresholds_met, "inputs": inputs.model_dump()},
            )
        return c

    def transition(
        self,
        iid: str,
        new_status: str,
        at: datetime,
        actor: str,
        comment: str,
        role: str = "Assessor",
        root_cause: str = "",
        post_incident_review: str = "",
    ) -> None:
        actor, comment = clean_name(actor), clean_text(comment, 1000)
        inc = {i["id"]: i for i in self.all()}.get(iid)
        if inc is None:
            raise ValueError("unknown incident")
        if new_status not in INCIDENT_TRANSITIONS.get(inc["status"], set()):
            raise ValueError(f"transition {inc['status']} -> {new_status} not allowed")
        last = (
            datetime.fromisoformat(inc["events"][-1]["at"])
            if inc["events"]
            else datetime.fromisoformat(inc["aware_at"])
        )
        if at < last:
            raise ValueError("event time precedes the previous workflow event")
        if new_status == "Classified":
            raise ValueError("use the classification form")
        if new_status == "Escalated" and not inc.get("major"):
            pass  # escalation of non-major incidents is allowed
        if new_status == "Closed":
            rc = clean_text(root_cause or inc.get("root_cause", ""), 1000)
            if len(rc) < 10 or rc.lower().startswith(("not yet known", "to be confirmed")):
                raise ValueError("closure requires a confirmed root cause (DORA Art. 17(2))")
            if (
                inc.get("major")
                and len(clean_text(post_incident_review or inc.get("post_incident_review", ""), 500)) < 10
            ):
                raise ValueError("a major incident cannot be closed without a post-incident review (DORA Art. 13(2))")
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO incident_events (incident_id, status, event_time, actor, comment, created_at) VALUES (?,?,?,?,?,?)",
                (iid, new_status, at.isoformat(timespec="minutes"), actor, comment, utcnow()),
            )
            if root_cause or post_incident_review:
                payload = {
                    k: v for k, v in inc.items() if k not in ("events", "status", "classification", "major", "source")
                }
                if root_cause:
                    payload["root_cause"] = clean_text(root_cause, 1000)
                if post_incident_review:
                    payload["post_incident_review"] = clean_text(post_incident_review, 500)
                con.execute(
                    "INSERT INTO incidents (id, payload, status, created_at, updated_at) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, status=excluded.status, updated_at=excluded.updated_at",
                    (iid, json.dumps(payload), new_status, utcnow(), utcnow()),
                )
            self.ws.audit(
                con,
                actor,
                role,
                f"incident:{new_status.lower().replace(' ', '_')}",
                "incident",
                iid,
                {"comment": comment},
            )

    def deadlines(self, inc: dict) -> list[dict]:
        rows = []
        if inc.get("major") and inc.get("classified_at"):
            rows = report_deadlines(
                datetime.fromisoformat(inc["aware_at"]), datetime.fromisoformat(inc["classified_at"])
            )
        if inc.get("personal_data_breach"):
            rows.append(gdpr_breach_deadline(datetime.fromisoformat(inc["aware_at"])))
        for r in rows:
            r["Deadline"] = r["Deadline"].strftime("%Y-%m-%d %H:%M")
            r["Submission"] = "Not submitted by this tool (illustrative)"
        return rows


# ======================================================================= resilience views
def rto_rpo_monitoring(ds, root: Path) -> list[dict]:
    res = load_v3(root, "resilience.yaml")["dr_results"]
    by = {r["cif"]: r for r in res}
    rows = []
    for cif in ds.company["entity"]["critical_or_important_functions"]:
        r = by.get(cif["id"], {})
        a_rto, a_rpo = r.get("achieved_rto_hours"), r.get("achieved_rpo_hours")
        if a_rto is None:
            status = "No recovery exercise evidenced"
        elif a_rto > cif["rto_hours"] or a_rpo > cif["rpo_hours"]:
            status = "Objective breached in last exercise"
        else:
            status = "Within objectives"
        age = (ds.as_of - date.fromisoformat(str(r["date"]))).days / 30.4375 if r.get("date") else None
        rows.append(
            {
                "CIF": cif["id"],
                "Function": cif["name"],
                "RTO target (h)": cif["rto_hours"],
                "RPO target (h)": cif["rpo_hours"],
                "Achieved RTO (h)": a_rto,
                "Achieved RPO (h)": a_rpo,
                "Exercise": r.get("exercise") or "—",
                "Exercise date": r.get("date") or "—",
                "Exercise age (months)": round(age, 1) if age is not None else None,
                "Annual test (Art. 11(6), 24(6))": "Current"
                if age is not None and age <= 12
                else "Missing / older than 12 months",
                "Status": status,
            }
        )
    return rows


def testing_coverage(ds, root: Path) -> tuple[list[dict], list[dict]]:
    reg = load_v3(root, "resilience.yaml")["testing_register"]
    tested: dict[str, str] = {}
    for t in reg:
        for a in t["scope"]:
            if a not in tested or t["date"] > tested[a]:
                tested[a] = t["date"]
    cov = []
    for a in ds.assets:
        if not a.get("cif"):
            continue
        last = tested.get(a["id"])
        age = (ds.as_of - date.fromisoformat(last)).days / 30.4375 if last else None
        cov.append(
            {
                "Asset": a["id"],
                "Name": a["name"],
                "CIFs": ", ".join(a["cif"]),
                "Last test": last or "—",
                "Age (months)": round(age, 1) if age is not None else None,
                "Annual testing (Art. 24(6))": "Covered" if age is not None and age <= 12 else "GAP",
            }
        )
    return reg, cov


def concentration(ds) -> dict:
    tps = {t["id"]: t for t in ds.third_parties}
    cif_ids = [c["id"] for c in ds.company["entity"]["critical_or_important_functions"]]
    rows = []
    for t in ds.third_parties:
        rows.append(
            {
                "Third party": t["id"],
                "Name": t["name"],
                "CIFs supported": len(t["cif"]),
                "Share of CIFs (%)": round(100 * len(t["cif"]) / len(cif_ids), 1),
                "Substitutability": t["substitutability"],
                "Annual spend (EUR k)": t.get("annual_spend_eur_k", 0),
                "Designated CTPP": "Yes" if t.get("designated_ctpp") else "No",
            }
        )
    spend = [t.get("annual_spend_eur_k", 0) for t in ds.third_parties]
    tot = sum(spend) or 1
    hhi = round(sum((100 * s / tot) ** 2 for s in spend))
    per_cif = []
    for cid in cif_ids:
        provs = [t["id"] for t in ds.third_parties if cid in t["cif"]]
        hard = [p for p in provs if tps[p]["substitutability"] in ("Complex", "Highly complex")]
        per_cif.append(
            {
                "CIF": cid,
                "Providers": ", ".join(provs),
                "Not easily substitutable (Art. 29(1)(a))": ", ".join(hard) or "—",
                "Single point of dependency": "Yes" if len(provs) == 1 else "No",
            }
        )
    return {
        "providers": sorted(rows, key=lambda r: -r["CIFs supported"]),
        "spend_hhi": hhi,
        "per_cif": per_cif,
        "hhi_note": "Herfindahl-Hirschman index on annual ICT spend (0-10 000). Illustrative indicator chosen by the author; DORA prescribes no index.",
    }


def contract_gaps(ds, root: Path) -> list[dict]:
    clauses = load_v3(root, "resilience.yaml")["contract_reviews"]["clauses"]
    rows = []
    for t in ds.third_parties:
        if not t["supports_cif"]:
            continue
        missing = [c for c, present in clauses.items() if t["id"] not in present]
        rows.append(
            {
                "Third party": t["id"],
                "Name": t["name"],
                "Register status (Art. 30)": t["art30_contract_status"],
                "Clauses present": len(clauses) - len(missing),
                "Clauses reviewed": len(clauses),
                "Missing clauses": "; ".join(missing) or "—",
                "Consistency check": "INCONSISTENT: register says Compliant but clauses are missing"
                if missing and t["art30_contract_status"] == "Compliant"
                else "Consistent",
            }
        )
    return rows


def exit_strategy_assessment(ds, root: Path) -> list[dict]:
    ex = {e["third_party"]: e for e in load_v3(root, "resilience.yaml")["exit_strategies"]}
    rows = []
    for t in ds.third_parties:
        if not t["supports_cif"]:
            continue
        e = ex.get(t["id"], {})
        plan = t["exit_plan"]
        if plan.startswith("Documented and tested"):
            verdict = "Meets Art. 28(8) expectation (documented and tested)"
        elif plan.startswith("Documented"):
            verdict = "Partial: documented, not tested (Art. 28(8) requires sufficiently tested plans)"
        elif "Not required" in plan:
            verdict = "Gap: exemption claimed; no exemption found in Art. 28(8) (INT-06, unresolved)"
        else:
            verdict = "Gap: no exit plan"
        rows.append(
            {
                "Third party": t["id"],
                "Name": t["name"],
                "Exit plan (register)": plan,
                "Alternative identified": e.get("alternative", "Not documented"),
                "Transition period (months)": e.get("transition_months"),
                "Last review": e.get("last_review") or "—",
                "Assessment": verdict,
            }
        )
    return rows


def dependency_edges(ds) -> list[tuple[str, str, int]]:
    """(source, target, weight) edges CIF <- asset <- provider for a Sankey diagram."""
    edges = []
    for a in ds.assets:
        prov = a.get("provider") or "In-house"
        edges.append((prov, a["id"], 1))
        for c in a.get("cif", []):
            edges.append((a["id"], c, 1))
    return edges


# ======================================================================= register of information
ROI_NOTICE = (
    "ILLUSTRATIVE extract inspired by the templates of Commission Implementing Regulation (EU) 2024/2956 "
    "(B_01.01, B_02.01, B_05.01, B_06.01, B_07.01). Column names are descriptive, NOT the official data-point "
    "codes; the file is NOT validated against the ESA data point model or taxonomy and is not a submission."
)


def register_of_information(ds) -> dict[str, list[dict]]:
    e = ds.company["entity"]
    lei = "SYNTHETIC-LEI-ACFM-0000000000"  # fictional entity: no real LEI
    b0101 = [
        {
            "Entity name": e["legal_name"],
            "Identifier (synthetic)": lei,
            "Country": "LU",
            "Entity type": e["dora_classification"]["financial_entity_type"],
            "Competent authority": e["supervisor"],
            "Reporting date": ds.as_of.isoformat(),
        }
    ]
    b0201, b0501, b0701 = [], [], []
    for i, t in enumerate(ds.third_parties, 1):
        ref = f"CA-{i:03d}"
        b0201.append(
            {
                "Contractual arrangement ref": ref,
                "Third party": t["id"],
                "ICT service type": t["ict_service_type"],
                "Supports CIF": "Yes" if t["supports_cif"] else "No",
                "Functions": "; ".join(t["cif"]),
                "Annual expense (EUR k)": t.get("annual_spend_eur_k", ""),
                "Data location": t["data_location"],
            }
        )
        b0501.append(
            {
                "Third party": t["id"],
                "Name": t["name"],
                "Real entity": "Yes" if t.get("real_entity") else "No (fictional)",
                "Identifier (synthetic)": f"SYNTHETIC-{t['id']}",
                "Designated CTPP": "Yes" if t.get("designated_ctpp") else "No",
                "Subcontractors documented": "Yes" if t.get("subcontractors_documented") else "No",
            }
        )
        if t["supports_cif"]:
            b0701.append(
                {
                    "Contractual arrangement ref": ref,
                    "Third party": t["id"],
                    "Substitutability": t["substitutability"],
                    "Exit plan": t["exit_plan"],
                    "Last due diligence": str(t["last_due_diligence"]),
                    "Art. 30 status": t["art30_contract_status"],
                }
            )
    b0601 = [
        {
            "Function ID": c["id"],
            "Function name": c["name"],
            "Critical or important": "Yes",
            "RTO (h)": c["rto_hours"],
            "RPO (h)": c["rpo_hours"],
        }
        for c in e["critical_or_important_functions"]
    ]
    return {
        "B_01.01 (illustrative)": b0101,
        "B_02.01 (illustrative)": b0201,
        "B_05.01 (illustrative)": b0501,
        "B_06.01 (illustrative)": b0601,
        "B_07.01 (illustrative)": b0701,
    }


def roi_csv_zip(ds) -> bytes:
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.txt", ROI_NOTICE + "\nAll data is synthetic (fictional entity).\n")
        for name, rows in register_of_information(ds).items():
            s = io.StringIO()
            w = csv.DictWriter(s, fieldnames=list(rows[0]))
            w.writeheader()
            for r in rows:
                w.writerow({k: _csv_safe(v) for k, v in r.items()})
            z.writestr(name.split(" ")[0] + ".csv", s.getvalue())
    return buf.getvalue()


def _csv_safe(v):
    """Neutralise spreadsheet formula injection in exported CSV cells."""
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s
