"""Headless Streamlit smoke tests: every page renders without an exception against an isolated workspace."""

from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
ROOT = Path(__file__).resolve().parents[2]
PAGES = sorted(p.name for p in (ROOT / "app" / "views").glob("*.py"))


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("REGTECH_WORKSPACE_DB", str(tmp_path / "ws.db"))
    monkeypatch.setenv("REGTECH_EVIDENCE_DIR", str(tmp_path / "evidence"))
    monkeypatch.chdir(ROOT)
    import ui  # noqa: F401  (app/ on sys.path via conftest)

    ui._shared_platform.clear()
    yield
    ui._shared_platform.clear()


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(isolated_env, page):
    at = st_testing.AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    at.switch_page(f"views/{page}")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
    assert "synthetic" in text.lower() or "fictional" in text.lower() or page == "search.py"


@pytest.mark.parametrize(
    "raw", ["<script>alert(1)</script>", "<img src=x onerror=alert(1)>", "[click](javascript:alert(1))", "**bold**"]
)
def test_user_text_is_escaped_before_markdown(raw):
    import ui

    out = ui.esc(raw)
    assert "<" not in out and ">" not in out
    assert "](" not in out and "**" not in out


def test_role_switch_is_labelled_as_demo_not_security():
    from regtech.v3.service import ROLE_NOTICE

    assert "not" in ROLE_NOTICE.lower() and (
        "security" in ROLE_NOTICE.lower() or "authentication" in ROLE_NOTICE.lower()
    )
