"""Redesign phase 2: role homes render, the auditor view is read-only, and tests never touch demo records.

Requirements: R-05 (role homes), R-07 (freshness), R-08 (purpose line), R-17 (test isolation).
"""

import hashlib
from pathlib import Path

import pytest

from regtech.v3.workqueue import PERSPECTIVE_PURPOSE, PERSPECTIVES

st_testing = pytest.importorskip("streamlit.testing.v1")
ROOT = Path(__file__).resolve().parents[2]
MUTATING_WORDS = (
    "submit",
    "approve",
    "reject",
    "close",
    "reset",
    "register",
    "upload",
    "delete",
    "load demo",
    "record",
)


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("REGTECH_WORKSPACE_DB", str(tmp_path / "ws.db"))
    monkeypatch.setenv("REGTECH_EVIDENCE_DIR", str(tmp_path / "evidence"))
    monkeypatch.chdir(ROOT)
    import ui

    ui._shared_platform.clear()
    yield
    ui._shared_platform.clear()


def _run(perspective: str):
    at = st_testing.AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120)
    at.session_state["perspective"] = perspective
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    parts += [getattr(h, "proto", None) and h.proto.body or "" for h in at.get("html")]
    parts += [str(getattr(b, "label", "")) for b in at.button]
    return " ".join(parts)


@pytest.mark.parametrize("perspective", PERSPECTIVES)
def test_today_renders_for_every_perspective(isolated_env, perspective):
    at = _run(perspective)
    text = _text(at)
    assert "synthetic" in text.lower()
    assert "Assessment of record" in text  # R-07: freshness on every page
    if perspective == "Executive Management":
        assert "key controls have failed" in text
    else:
        assert PERSPECTIVE_PURPOSE[perspective] in text  # R-08: purpose line


def test_internal_auditor_home_has_no_mutating_buttons(isolated_env):
    at = _run("Internal Auditor")
    labels = [str(b.label).lower() for b in at.button]
    assert labels, "the queue items should render as buttons that open records"
    offending = [lbl for lbl in labels if lbl.startswith(MUTATING_WORDS)]
    assert not offending, offending
    assert "read-only" in _text(at).lower()


def test_perspectives_are_labelled_as_demonstration_not_login():
    import ui  # noqa: F401  (app/ on sys.path via conftest)

    src = (ROOT / "app" / "ui.py").read_text()
    assert "not a login" in src


def _digest(paths) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(str(p.relative_to(ROOT)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()


DEMO_FILES = [p for d in ("data", "config") for p in (ROOT / d).rglob("*") if p.is_file()]


def test_workflow_tests_do_not_modify_demonstration_records(isolated_env, tmp_path):
    """R-17: run a full mutation workflow, then prove the demo data and default workspace are unchanged."""
    default_ws = ROOT / "var" / "workspace.db"
    before = _digest(DEMO_FILES), default_ws.read_bytes() if default_ws.exists() else None

    from regtech.v3.demo import seed_demo
    from regtech.v3.platform import Platform
    from regtech.v3.settings import Settings

    pf = Platform(Settings.from_env(workspace_db=tmp_path / "ws.db", evidence_dir=tmp_path / "evidence"))
    seed_demo(pf.svc)
    assert pf.svc.ws.revision() > 0  # the isolated workspace did change

    after = _digest(DEMO_FILES), default_ws.read_bytes() if default_ws.exists() else None
    assert before == after


PAGES = sorted(p.name for p in (ROOT / "app" / "views").glob("*.py"))


@pytest.mark.parametrize("page", PAGES)
def test_every_page_shows_the_assessment_date_and_a_purpose_line(isolated_env, page):
    """R-07 freshness and R-08 orientation on every page, not only on Today."""
    at = st_testing.AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120)
    at.run()
    at.switch_page(f"views/{page}")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert "Assessment of record" in _text(at)
    if page != "today.py":  # Today's purpose line is checked per perspective above
        assert at.caption, page
