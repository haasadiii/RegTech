"""SQLite workspace: the persistent, user-modifiable layer on top of the
read-only V2 synthetic dataset.

* Versioned schema migrations (table ``schema_migrations``).
* Parameterised SQL only (no string-built queries with user values).
* Hash-chained audit log: each event stores SHA-256(prev_hash | canonical event);
  :meth:`Workspace.verify_audit_chain` detects any edited, deleted or reordered row.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

GENESIS = "0" * 64

MIGRATIONS: list[tuple[int, str, str]] = [
    (
        1,
        "initial workspace schema",
        """
CREATE TABLE audit_log (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, actor TEXT NOT NULL, role TEXT NOT NULL,
  action TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, details TEXT NOT NULL,
  prev_hash TEXT NOT NULL, hash TEXT NOT NULL UNIQUE);
CREATE TABLE control_tests (
  id INTEGER PRIMARY KEY AUTOINCREMENT, control_id TEXT NOT NULL, test_date TEXT NOT NULL,
  implementation_status TEXT NOT NULL, design_effectiveness TEXT NOT NULL, operating_effectiveness TEXT NOT NULL,
  procedure TEXT NOT NULL, population INTEGER NOT NULL, sample_size INTEGER NOT NULL, sampling_method TEXT NOT NULL,
  exceptions INTEGER NOT NULL, exception_detail TEXT NOT NULL, conclusion_note TEXT NOT NULL, tester TEXT NOT NULL,
  key_control INTEGER, status TEXT NOT NULL CHECK (status IN ('Draft','Approved','Rejected')),
  reviewer TEXT, review_comment TEXT, reviewed_at TEXT, created_at TEXT NOT NULL, synthetic INTEGER NOT NULL DEFAULT 1);
CREATE INDEX ix_tests_control ON control_tests(control_id);
CREATE TABLE evidence_items (
  id TEXT PRIMARY KEY, control_id TEXT NOT NULL, title TEXT NOT NULL, evidence_type TEXT NOT NULL,
  classification TEXT NOT NULL, owner TEXT NOT NULL, evidence_date TEXT NOT NULL, requirement_ids TEXT NOT NULL,
  supersedes TEXT, description TEXT NOT NULL, review_status TEXT NOT NULL
    CHECK (review_status IN ('Pending review','Accepted','Rejected')),
  reviewer TEXT, review_comment TEXT, reviewed_at TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL,
  synthetic INTEGER NOT NULL DEFAULT 1);
CREATE TABLE evidence_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, evidence_id TEXT NOT NULL REFERENCES evidence_items(id),
  version INTEGER NOT NULL, original_filename TEXT NOT NULL, stored_name TEXT NOT NULL, sha256 TEXT NOT NULL,
  size_bytes INTEGER NOT NULL, detected_type TEXT NOT NULL, uploaded_by TEXT NOT NULL, uploaded_at TEXT NOT NULL,
  UNIQUE (evidence_id, version));
CREATE TABLE risk_reassessments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, risk_id TEXT NOT NULL, likelihood INTEGER NOT NULL, impact TEXT NOT NULL,
  rationale TEXT NOT NULL, assessor TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('Draft','Approved','Rejected')),
  reviewer TEXT, review_comment TEXT, reviewed_at TEXT, created_at TEXT NOT NULL);
CREATE TABLE appetite_overrides (
  id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL, appetite REAL NOT NULL, tolerance REAL NOT NULL,
  rationale TEXT NOT NULL, set_by TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE remediation_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, control_id TEXT NOT NULL, action_id TEXT NOT NULL, status TEXT NOT NULL,
  event_date TEXT NOT NULL, actor TEXT NOT NULL, comment TEXT NOT NULL, closure_evidence_id TEXT,
  acceptance_expiry TEXT, created_at TEXT NOT NULL);
CREATE TABLE action_ids (control_id TEXT PRIMARY KEY, action_id TEXT NOT NULL UNIQUE);
CREATE TABLE incidents (
  id TEXT PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE incident_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT NOT NULL REFERENCES incidents(id), status TEXT NOT NULL,
  event_time TEXT NOT NULL, actor TEXT NOT NULL, comment TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE ai_assessments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, system_id TEXT NOT NULL, answers TEXT NOT NULL, result TEXT NOT NULL,
  assessor TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE vendor_submissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, bidder_id TEXT NOT NULL UNIQUE, payload TEXT NOT NULL,
  created_by TEXT NOT NULL, created_at TEXT NOT NULL);
""",
    ),
    (
        2,
        "workspace settings (assessment date)",
        """
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, set_by TEXT NOT NULL, set_at TEXT NOT NULL);
""",
    ),
]


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def event_hash(
    prev_hash: str, ts: str, actor: str, role: str, action: str, entity_type: str, entity_id: str, details: str
) -> str:
    material = "|".join([prev_hash, ts, actor, role, action, entity_type, entity_id, details])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


class Workspace:
    """Thin persistence layer. One connection per call; WAL mode for concurrent readers."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.migrate()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA journal_mode = WAL")
        try:
            yield con
        finally:
            con.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock, self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                yield con
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise

    # ------------------------------------------------------------------ migrations
    def migrate(self) -> list[int]:
        applied = []
        with self._lock, self.connect() as con:
            con.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, description TEXT, applied_at TEXT)"
            )
            done = {r[0] for r in con.execute("SELECT version FROM schema_migrations")}
            for version, desc, sql in MIGRATIONS:
                if version in done:
                    continue
                con.executescript("BEGIN;" + sql + "COMMIT;")
                con.execute("INSERT INTO schema_migrations VALUES (?,?,?)", (version, desc, utcnow()))
                applied.append(version)
        return applied

    def schema_version(self) -> int:
        with self.connect() as con:
            return con.execute("SELECT COALESCE(MAX(version),0) FROM schema_migrations").fetchone()[0]

    # ------------------------------------------------------------------ audit log
    def audit(
        self,
        con: sqlite3.Connection,
        actor: str,
        role: str,
        action: str,
        entity_type: str,
        entity_id: str,
        details: Optional[dict] = None,
    ) -> str:
        """Append an audit event inside the caller's transaction (so data + audit commit together)."""
        row = con.execute("SELECT hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
        prev = row[0] if row else GENESIS
        ts = utcnow()
        det = canonical(details or {})
        h = event_hash(prev, ts, actor, role, action, entity_type, entity_id, det)
        con.execute(
            "INSERT INTO audit_log (ts, actor, role, action, entity_type, entity_id, details, prev_hash, hash) VALUES (?,?,?,?,?,?,?,?,?)",
            (ts, actor, role, action, entity_type, entity_id, det, prev, h),
        )
        return h

    def audit_events(
        self, limit: Optional[int] = None, entity_type: Optional[str] = None, entity_id: Optional[str] = None
    ) -> list[dict]:
        sql, args = "SELECT * FROM audit_log", []
        cond = []
        if entity_type:
            cond.append("entity_type = ?")
            args.append(entity_type)
        if entity_id:
            cond.append("entity_id = ?")
            args.append(entity_id)
        if cond:
            sql += " WHERE " + " AND ".join(cond)
        sql += " ORDER BY seq DESC"
        if limit:
            sql += " LIMIT ?"
            args.append(int(limit))
        with self.connect() as con:
            return [dict(r) for r in con.execute(sql, args)]

    def verify_audit_chain(self) -> dict:
        """Recompute every hash. Returns {'ok', 'events', 'first_broken_seq', 'reason'}."""
        with self.connect() as con:
            rows = [dict(r) for r in con.execute("SELECT * FROM audit_log ORDER BY seq")]
        prev = GENESIS
        for r in rows:
            if r["prev_hash"] != prev:
                return {
                    "ok": False,
                    "events": len(rows),
                    "first_broken_seq": r["seq"],
                    "reason": "chain link broken (row deleted, inserted or reordered)",
                }
            expect = event_hash(
                prev, r["ts"], r["actor"], r["role"], r["action"], r["entity_type"], r["entity_id"], r["details"]
            )
            if expect != r["hash"]:
                return {
                    "ok": False,
                    "events": len(rows),
                    "first_broken_seq": r["seq"],
                    "reason": "event content altered",
                }
            prev = r["hash"]
        return {"ok": True, "events": len(rows), "first_broken_seq": None, "reason": "", "head": prev}

    def revision(self) -> int:
        """Monotonic state counter (audit sequence) used as a cache key for recalculation."""
        with self.connect() as con:
            return con.execute("SELECT COALESCE(MAX(seq),0) FROM audit_log").fetchone()[0]

    CONTENT_TABLES = (
        "control_tests",
        "evidence_items",
        "risk_reassessments",
        "appetite_overrides",
        "remediation_events",
        "incidents",
        "incident_events",
        "ai_assessments",
        "vendor_submissions",
        "settings",
    )

    def has_content(self) -> bool:
        """True if any assessment input has been recorded (audit entries alone, e.g. a reset, do not count)."""
        with self.connect() as con:
            return any(con.execute(f"SELECT 1 FROM {t} LIMIT 1").fetchone() for t in self.CONTENT_TABLES)  # nosec B608

    # ------------------------------------------------------------------ generic reads
    def rows(self, table: str, where: str = "", args: tuple = (), order: str = "") -> list[dict]:
        if table not in _TABLES:
            raise ValueError("unknown table")
        if where and not _SAFE_CLAUSE.fullmatch(where):
            raise ValueError("unsafe where clause")
        if order and not _SAFE_CLAUSE.fullmatch(order):
            raise ValueError("unsafe order clause")
        # security review (B608): table is allow-listed; where/order must match _SAFE_CLAUSE (column names, ?, AND/OR); values are bound
        sql = f"SELECT * FROM {table}" + (f" WHERE {where}" if where else "") + (f" ORDER BY {order}" if order else "")  # nosec B608
        with self.connect() as con:
            return [dict(r) for r in con.execute(sql, args)]


_TABLES = {
    "control_tests",
    "evidence_items",
    "evidence_versions",
    "risk_reassessments",
    "appetite_overrides",
    "remediation_events",
    "action_ids",
    "incidents",
    "incident_events",
    "ai_assessments",
    "vendor_submissions",
    "audit_log",
    "schema_migrations",
    "settings",
}
# Developer-written clauses only: identifiers, comparison operators and '?' placeholders.
import re as _re  # noqa: E402

_SAFE_CLAUSE = _re.compile(r"[A-Za-z_][A-Za-z0-9_ ,=<>?()]*( (AND|OR|DESC|ASC|IN|IS|NOT|NULL) [A-Za-z0-9_ ,=<>?()]*)*")
