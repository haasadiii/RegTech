"""Shared UI helpers for the RegTech DRCI V3 Streamlit application.

The UI contains no assessment logic: every number comes from regtech.v3.platform
(which runs the V2 engine). User-entered text is never rendered as HTML or
Markdown; it is shown through st.dataframe / st.text or escaped.
"""

from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from regtech.v3 import V3_VERSION  # noqa: E402
from regtech.v3.platform import Platform  # noqa: E402
from regtech.v3.service import ROLES, ROLE_NOTICE, ServiceError  # noqa: E402
from regtech.v3.settings import Settings  # noqa: E402

PAGES = {
    "Overview": "views/overview.py",
    "Dashboard": "views/dashboard.py",
    "Regulatory": "views/regulatory.py",
    "Controls": "views/controls.py",
    "Evidence": "views/evidence.py",
    "Risk": "views/risk.py",
    "DORA": "views/dora.py",
    "Third parties": "views/third_parties.py",
    "AI governance": "views/ai.py",
    "Remediation": "views/remediation.py",
    "Reports": "views/reports.py",
    "Audit trail": "views/audit.py",
    "Search": "views/search.py",
}

# Reference data-viz palette (validated slots; see docs/V3_ARCHITECTURE.md). Status colours always ship with a text label.
CAT = {
    "light": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    "dark": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
}
STATUS = {"good": "#0aac23", "warning": "#fbb315", "serious": "#f18a59", "critical": "#dc3c3d", "neutral": "#9c9c9c"}
SEQ_BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
SEVERITY_ICON = {"good": "✅", "warn": "⚠️", "bad": "⛔", "neutral": "ℹ️"}
COMPLIANCE_COLORS = {
    "Met": STATUS["good"],
    "Partially met": STATUS["warning"],
    "Not met": STATUS["critical"],
    "Unable to conclude": STATUS["neutral"],
    "Not applicable": "#d0d0d0",
}
STATE_COLORS = {
    "Effective": STATUS["good"],
    "Partially effective": STATUS["warning"],
    "Ineffective": STATUS["critical"],
    "Not tested": STATUS["neutral"],
    "Insufficient evidence": STATUS["serious"],
}


def mode() -> str:
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:  # pragma: no cover - older runtimes
        return "light"


def cat_colors() -> list[str]:
    return CAT[mode()]


@st.cache_resource(show_spinner="Loading assessment engine…")
def _shared_platform() -> Platform:
    return Platform(Settings.from_env())


def platform() -> Platform:
    s = Settings.from_env()
    if s.workspace_mode == "per_session":
        if "platform" not in st.session_state:
            sid = uuid.uuid4().hex[:16]
            base = s.root / "var" / "sessions" / sid
            st.session_state["platform"] = Platform(
                Settings.from_env(workspace_db=base / "workspace.db", evidence_dir=base / "evidence")
            )
        return st.session_state["platform"]
    return _shared_platform()


def esc(text) -> str:
    """Escape Markdown/HTML control characters in user-supplied text."""
    s = "" if text is None else str(text)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|~$])", r"\\\1", s)


def page_header(title: str, subtitle: str = ""):
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def actor() -> str:
    return st.session_state.get("actor", "Demo Assessor")


def role() -> str:
    return st.session_state.get("role", "Assessor")


# Static layout CSS only (no user data is ever interpolated here): lets KPI labels and values wrap instead of truncating.
_CSS = """<style>
[data-testid="stMetricValue"] > div { font-size: 1.6rem; line-height: 1.2; white-space: normal; overflow: visible; text-overflow: clip; overflow-wrap: anywhere; }
[data-testid="stMetricLabel"] p { white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.25; }
[data-testid="stMetricLabel"] > div { overflow: visible; }
</style>"""


def sidebar(p: Platform):
    st.markdown(_CSS, unsafe_allow_html=True)
    with st.sidebar:
        st.markdown(f"**RegTech DRCI** · V{V3_VERSION}")
        st.caption(
            "Independent portfolio project by Hamid Asadi (University of Luxembourg). "
            "Synthetic data · not affiliated with any firm · not legal advice."
        )
        q = st.text_input(
            "Search everything",
            key="global_search",
            placeholder="e.g. Art. 28, CTL-IAM-03, ransomware",
            help="Searches requirements, controls, risks, evidence, actions, third parties and AI systems.",
        )
        if q and st.session_state.get("_last_search") != q:
            st.session_state["_last_search"] = q
            st.switch_page(PAGES["Search"])
        with st.expander("Global filters", expanded=False):
            res = p.snapshot().result
            fws = sorted({r.req.framework for r in res.requirements})
            st.multiselect(
                "Frameworks", fws, key="flt_frameworks", help="Applied to requirement-based views and the dashboard."
            )
            st.multiselect(
                "Source type",
                [
                    "Legal requirement (EU law)",
                    "Supervisory requirement (CSSF)",
                    "Voluntary framework",
                    "Voluntary standard",
                    "Internal policy",
                ],
                key="flt_source",
            )
        with st.expander("Demonstration identity", expanded=False):
            st.selectbox("Role (demo only)", ROLES, key="role")
            st.text_input("Your name (recorded in the audit trail)", key="actor", max_chars=60)
            st.caption(ROLE_NOTICE)
        st.caption(
            f"Assessment date: **{p.svc.assessment_date}** · workspace revision {p.svc.ws.revision()}"
            + (" · private session workspace" if p.svc.settings.workspace_mode == "per_session" else "")
        )
        st.caption("Theme: app menu ⋮ → Settings → light / dark.")


def filters_requirements(reqs):
    from regtech.v3.platform import SOURCE_CATEGORY

    fw = st.session_state.get("flt_frameworks") or []
    src = st.session_state.get("flt_source") or []
    out = []
    for r in reqs:
        if fw and r.req.framework not in fw:
            continue
        if src and SOURCE_CATEGORY.get(r.category, r.category) not in src:
            continue
        out.append(r)
    return out


def drill(page: str, flt: dict | None = None):
    st.session_state["drill"] = {"page": page, "filter": flt or {}}
    st.switch_page(PAGES[page])


def consume_drill(page: str) -> dict:
    d = st.session_state.get("drill")
    if d and d.get("page") == page:
        st.session_state.pop("drill", None)
        return d.get("filter") or {}
    return {}


def table(df: pd.DataFrame, key: str, height: int | None = None, select: bool = True, column_config=None):
    """Interactive table; returns the selected row (dict) or None."""
    if df.empty:
        st.info("No records match the current filters.")
        return None
    kw = dict(width="stretch", hide_index=True, key=key, column_config=column_config)
    if height:
        kw["height"] = height
    if select:
        ev = st.dataframe(df, on_select="rerun", selection_mode="single-row", **kw)
        rows = ev.selection.rows if ev and ev.selection else []
        return df.iloc[rows[0]].to_dict() if rows else None
    st.dataframe(df, **kw)
    return None


def style_fig(fig, height: int = 360):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", x=0, y=1.02, xanchor="left", yanchor="bottom", traceorder="normal"),
        font=dict(size=13),
        hoverlabel=dict(font_size=13),
    )
    return fig


def kpi_tile(k, key: str):
    with st.container(border=True):
        st.caption(f"{SEVERITY_ICON.get(k.severity, '')} {k.group}")
        st.metric(k.label, k.display, help=k.help)
        if st.button("Records →", key=key, help=f"Open {k.page} filtered to the records behind this indicator"):
            drill(k.page, k.filter)


def run_action(fn, success: str):
    """Execute a service call; show validation errors safely (no stack traces)."""
    try:
        out = fn()
    except ServiceError as e:
        st.error(f"Blocked: {e}")
        return None
    except ValueError as e:  # pydantic ValidationError is a ValueError
        msg = str(e).split("\n")
        st.error(
            "Input rejected: "
            + "; ".join(m.strip() for m in msg[1:] if m.strip() and not m.strip().startswith("For further"))[:600]
            if len(msg) > 1
            else f"Input rejected: {e}"
        )
        return None
    st.success(success)
    return out if out is not None else True


def role_gate(allowed: tuple[str, ...]) -> bool:
    if role() in allowed:
        return True
    st.info(
        f"Switch the demonstration role to {' or '.join(allowed)} in the sidebar to use this form "
        "(demo workflow guard — not a security boundary)."
    )
    return False


def footer():
    st.divider()
    st.caption(
        "RegTech DRCI V3 — independent, AI-assisted portfolio project by Hamid Asadi. All organisational data is synthetic. "
        "Not a certified GRC product, not an audit engagement, not legal advice. No affiliation with any consulting firm or authority."
    )
