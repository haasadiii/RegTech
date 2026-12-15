"""SQLite analytical store (V2) and runner for the standalone SQL files in sql/.

The database is a denormalised, read-only snapshot of one assessment run.
Every query in sql/*.sql is plain SQLite and can be run with any client, e.g.

    sqlite3 outputs/regtech_drci.db < sql/06_risks_above_appetite.sql
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE run_metadata (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE frameworks (key TEXT PRIMARY KEY, title TEXT, category TEXT, url TEXT, status_on_verification TEXT);
CREATE TABLE requirements (
  id TEXT PRIMARY KEY, framework TEXT REFERENCES frameworks(key), ref TEXT, title TEXT, source_url TEXT,
  applicability TEXT, baseline_status TEXT, conclusion TEXT, status_class TEXT, gates TEXT,
  demonstrated_score REAL, asserted_score REAL, evidence_sufficiency TEXT, maturity_min INTEGER,
  effectiveness_summary TEXT, owner TEXT, frequency TEXT, verification_status TEXT);
CREATE TABLE requirement_controls (requirement_id TEXT REFERENCES requirements(id), control_id TEXT REFERENCES controls(id));
CREATE TABLE requirement_risks (requirement_id TEXT REFERENCES requirements(id), risk_id TEXT REFERENCES risks(id));
CREATE TABLE requirement_themes (requirement_id TEXT REFERENCES requirements(id), theme TEXT);
CREATE TABLE controls (
  id TEXT PRIMARY KEY, name TEXT, domain TEXT, type TEXT, automation TEXT, frequency TEXT, owner TEXT,
  key_control INTEGER, implementation_status TEXT, design_effectiveness TEXT, operating_effectiveness TEXT,
  last_test_date TEXT, operating_basis TEXT, maturity_level INTEGER, assessed_effectiveness TEXT,
  evidence_sufficiency TEXT, score_demonstrated REAL, score_prudent REAL, score_asserted REAL);
CREATE TABLE evidence (id TEXT PRIMARY KEY, control_id TEXT REFERENCES controls(id), title TEXT, evidence_type TEXT,
  date TEXT, age_months REAL, validity_months INTEGER, status TEXT);
CREATE TABLE risks (
  id TEXT PRIMARY KEY, title TEXT, category TEXT, owner TEXT, likelihood INTEGER, impact INTEGER,
  inherent_score INTEGER, inherent_rating TEXT, residual_demonstrated REAL, residual_prudent REAL,
  residual_asserted REAL, residual_rating TEXT, appetite REAL, tolerance REAL, appetite_status TEXT,
  status_if_asserted TEXT, breach_due_to_untested INTEGER, treatment TEXT, plan_due TEXT);
CREATE TABLE risk_controls (risk_id TEXT REFERENCES risks(id), control_id TEXT REFERENCES controls(id), relevance TEXT, score_override REAL);
CREATE TABLE gaps (id TEXT PRIMARY KEY, gap_type TEXT, reference TEXT, framework TEXT, description TEXT, severity TEXT,
  owner TEXT, linked_risks TEXT, linked_requirements TEXT, linked_controls TEXT);
CREATE TABLE remediation_actions (id TEXT PRIMARY KEY, control_id TEXT REFERENCES controls(id), priority TEXT, priority_reason TEXT,
  root_cause_category TEXT, root_cause TEXT, owner TEXT, opened TEXT, due TEXT, status TEXT, retest_by TEXT,
  retest_planned TEXT, retest_result TEXT, approver TEXT, approval_status TEXT);
CREATE TABLE action_gaps (action_id TEXT REFERENCES remediation_actions(id), gap_id TEXT REFERENCES gaps(id));
CREATE TABLE third_parties (id TEXT PRIMARY KEY, name TEXT, real_entity INTEGER, supports_cif INTEGER, tier TEXT,
  inherent_score REAL, assurance_score REAL, overall_concern TEXT, designated_ctpp INTEGER);
CREATE TABLE third_party_cifs (third_party_id TEXT REFERENCES third_parties(id), cif TEXT);
CREATE TABLE due_diligence (third_party_id TEXT, check_id TEXT, check_text TEXT, result TEXT, observed TEXT, reference TEXT);
CREATE TABLE rfp_scores (bidder TEXT, bidder_name TEXT, criterion TEXT, criterion_name TEXT, weight REAL, score INTEGER, knocked_out INTEGER);
CREATE TABLE interpretations (id TEXT PRIMARY KEY, topic TEXT, status TEXT, affects TEXT);
"""


def build_database(res, path: Path) -> Path:

    path = Path(path)
    if path.exists():
        path.unlink()
    ds = res.dataset
    con = sqlite3.connect(path)
    try:
        con.executescript(SCHEMA)
        ins = lambda table, rows: (
            con.executemany(  # noqa: E731
                # security review (B608): table names are code constants; values bound
                f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})",
                rows,  # nosec B608
            )
            if rows
            else None
        )
        k = res.kpis()
        ins(
            "run_metadata",
            [
                ("project", "RegTech DRCI"),
                ("version", "2.0.0"),
                ("assessment_as_of", ds.as_of.isoformat()),
                ("methodology_version", ds.methodology["methodology_version"]),
                ("residual_basis", ds.methodology["residual_basis"]),
                ("synthetic", "All organisational data is synthetic (fictional entity)"),
                ("requirements_met", str(k["requirements_met"])),
                ("risks_above_appetite", str(k["risks_above_appetite"])),
            ],
        )
        ins(
            "frameworks",
            [(f.key, f.title, f.category, f.url, f.status_on_verification) for f in ds.frameworks.values()],
        )
        ver = {r["Requirement ID"]: r["Verification status"] for r in res.reference_register}
        ins(
            "requirements",
            [
                (
                    ra.req.id,
                    ra.req.framework,
                    ra.req.ref,
                    ra.req.title,
                    ra.req.source_url,
                    ra.req.applicability_status,
                    ra.baseline_status,
                    ra.compliance_status,
                    ra.status_class,
                    "; ".join(ra.gates),
                    ra.compliance_score,
                    ra.asserted_score,
                    ra.evidence_sufficiency,
                    ra.maturity_min,
                    ra.effectiveness_summary,
                    ra.owner,
                    ra.frequency,
                    ver.get(ra.req.id),
                )
                for ra in res.requirements
            ],
        )
        ins("requirement_controls", [(r.id, c) for r in ds.requirements for c in r.controls])
        ins("requirement_risks", [(r.id, k_) for r in ds.requirements for k_ in r.risks])
        ins("requirement_themes", [(r.id, t) for r in ds.requirements for t in r.themes])
        ins(
            "controls",
            [
                (
                    cid,
                    ca.control.name,
                    ca.control.domain,
                    ca.control.type,
                    ca.control.automation,
                    ca.control.frequency,
                    ca.control.owner,
                    int(ca.key_control),
                    ca.control.implementation_status,
                    ca.control.design_effectiveness,
                    ca.control.operating_effectiveness,
                    ca.control.last_test_date.isoformat() if ca.control.last_test_date else None,
                    ca.operating_basis,
                    ca.maturity_level,
                    ca.assessed_effectiveness,
                    ca.evidence_sufficiency,
                    ca.scores["demonstrated"],
                    ca.scores["prudent"],
                    ca.scores["asserted"],
                )
                for cid, ca in res.controls.items()
            ],
        )
        ins(
            "evidence",
            [
                (
                    e.evidence.id,
                    cid,
                    e.evidence.title,
                    e.evidence.evidence_type,
                    e.evidence.date.isoformat() if e.evidence.date else None,
                    e.age_months,
                    e.validity_months,
                    e.status,
                )
                for cid, ca in res.controls.items()
                for e in ca.evidence
            ],
        )
        ins(
            "risks",
            [
                (
                    ra.risk.id,
                    ra.risk.title,
                    ra.risk.category,
                    ra.risk.owner,
                    ra.likelihood,
                    ra.impact,
                    ra.inherent_score,
                    ra.inherent_rating,
                    ra.residual_by_basis["demonstrated"],
                    ra.residual_by_basis["prudent"],
                    ra.residual_by_basis["asserted"],
                    ra.residual_rating,
                    ra.appetite,
                    ra.tolerance,
                    ra.appetite_status,
                    ra.status_by_basis["asserted"],
                    int(ra.breach_due_to_untested),
                    ra.treatment_decision,
                    ra.plan_due.isoformat() if ra.plan_due else None,
                )
                for ra in res.risks
            ],
        )
        ins(
            "risk_controls", [(r.id, l.control_id, l.relevance, l.score_override) for r in ds.risks for l in r.controls]
        )
        ins(
            "gaps",
            [
                (
                    g["Gap ID"],
                    g["Gap type"],
                    g["Reference"],
                    g["Framework"],
                    g["Description"],
                    g["Severity"],
                    g["Owner"],
                    g["Linked risks"],
                    g["Linked requirements"],
                    g["Linked controls"],
                )
                for g in res.gaps
            ],
        )
        ins(
            "remediation_actions",
            [
                (
                    a.id,
                    a.control_id,
                    a.priority,
                    a.priority_reason,
                    a.root_cause_category,
                    a.root_cause,
                    a.owner,
                    a.opened.isoformat(),
                    a.due.isoformat(),
                    a.status,
                    a.retester,
                    a.retest_planned.isoformat(),
                    a.retest_result,
                    a.approver,
                    "Approved" if a.approved_by else "Pending",
                )
                for a in res.actions
            ],
        )
        ins("action_gaps", [(a.id, g) for a in res.actions for g in a.gap_ids])
        tiers = {t["Third party"]: t for t in res.third_party_tiers}
        ins(
            "third_parties",
            [
                (
                    tp["id"],
                    tp["name"],
                    int(bool(tp.get("real_entity"))),
                    int(tp["supports_cif"]),
                    tiers[tp["id"]]["Tier"],
                    tiers[tp["id"]]["Inherent score"],
                    tiers[tp["id"]]["Assurance score"],
                    tiers[tp["id"]]["Overall concern"],
                    int(bool(tp.get("designated_ctpp"))),
                )
                for tp in ds.third_parties
            ],
        )
        ins("third_party_cifs", [(tp["id"], c) for tp in ds.third_parties for c in tp["cif"]])
        ins(
            "due_diligence",
            [
                (
                    d["Third party"],
                    d["Check"],
                    d["Due-diligence check"],
                    d["Result"],
                    d["Observed (register)"],
                    d["Reference"],
                )
                for d in res.due_diligence
            ],
        )
        rfp = res.rfp
        ins(
            "rfp_scores",
            [
                (r["Bidder"], r["Name"], c["id"], c["name"], c["weight"], r[c["id"]], int(r["Qualified"] == "No"))
                for r in rfp["results"]
                for c in rfp["criteria"]
            ],
        )
        ins("interpretations", [(i["ID"], i["Topic"], i["Status"], i["Affects"]) for i in res.interpretations])
        con.commit()
    finally:
        con.close()
    return path


def run_sql_files(db_path: Path, sql_dir: Path, outdir: Path | None = None) -> dict[str, list[dict]]:
    results: dict[str, list[dict]] = {}
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        for f in sorted(Path(sql_dir).glob("*.sql")):
            rows = [dict(r) for r in con.execute(f.read_text(encoding="utf-8")).fetchall()]
            results[f.stem] = rows
            if outdir is not None:
                outdir.mkdir(parents=True, exist_ok=True)
                with (outdir / f"{f.stem}.csv").open("w", newline="", encoding="utf-8") as fh:
                    if rows:
                        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
                        w.writeheader()
                        w.writerows(rows)
    finally:
        con.close()
    return results
