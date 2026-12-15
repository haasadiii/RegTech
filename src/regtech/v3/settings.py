"""Environment configuration (12-factor style). All values have safe defaults.

Environment variables (prefix REGTECH_):
  REGTECH_ROOT              project root (default: auto-detected)
  REGTECH_WORKSPACE_DB      SQLite workspace path (default: <root>/var/workspace.db)
  REGTECH_EVIDENCE_DIR      evidence file store (default: <root>/var/evidence)
  REGTECH_MAX_UPLOAD_MB     upload size limit in MB (default 5, max 25)
  REGTECH_LOG_LEVEL         INFO | DEBUG | WARNING (default INFO)
  REGTECH_LOG_JSON          1 = JSON log lines (default 1)
  REGTECH_OFFLINE           1 = never call the network (default 1; the app never needs it)
  REGTECH_WORKSPACE_MODE    shared (default, local use) | per_session (public demo: every browser
                            session gets its own throw-away workspace under var/sessions/)
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _detect_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "config" / "methodology.yaml").exists():
            return parent
    return Path.cwd()


@dataclass(frozen=True)
class Settings:
    root: Path
    workspace_db: Path
    evidence_dir: Path
    max_upload_bytes: int
    log_level: str
    log_json: bool
    offline: bool
    workspace_mode: str = "shared"

    @classmethod
    def from_env(cls, **overrides) -> "Settings":
        root = Path(os.environ.get("REGTECH_ROOT") or _detect_root()).resolve()
        try:
            mb = float(os.environ.get("REGTECH_MAX_UPLOAD_MB", "5"))
        except ValueError:
            mb = 5.0
        mb = min(max(mb, 0.1), 25.0)  # secure default bounds
        level = os.environ.get("REGTECH_LOG_LEVEL", "INFO").upper()
        if level not in ("DEBUG", "INFO", "WARNING", "ERROR"):
            level = "INFO"
        values = dict(
            root=root,
            workspace_db=Path(os.environ.get("REGTECH_WORKSPACE_DB") or root / "var" / "workspace.db"),
            evidence_dir=Path(os.environ.get("REGTECH_EVIDENCE_DIR") or root / "var" / "evidence"),
            max_upload_bytes=int(mb * 1024 * 1024),
            log_level=level,
            log_json=os.environ.get("REGTECH_LOG_JSON", "1") != "0",
            offline=os.environ.get("REGTECH_OFFLINE", "1") != "0",
            workspace_mode="per_session"
            if os.environ.get("REGTECH_WORKSPACE_MODE", "shared") == "per_session"
            else "shared",
        )
        values.update(overrides)
        return cls(**values)
