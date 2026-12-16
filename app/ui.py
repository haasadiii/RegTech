"""Shared UI helpers for the RegTech DRCI V3 Streamlit application.

The UI contains no assessment logic: every number comes from regtech.v3.platform
(which runs the V2 engine). User-entered text is never rendered as HTML or
Markdown; it is shown through st.dataframe / st.text or escaped.
"""

from __future__ import annotations

import html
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
from regtech.v3.workqueue import PERSPECTIVES  # noqa: E402

PAGES = {
    "Today": "views/today.py",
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
# KPI status: always a word plus a colour, never colour alone. Order = reading order on the dashboard.
SEVERITY_LABEL = {"bad": "Action needed", "warn": "Watch", "neutral": "Info", "good": "On track"}
SEVERITY_COLOR = {
    "bad": STATUS["critical"],
    "warn": STATUS["warning"],
    "neutral": STATUS["neutral"],
    "good": STATUS["good"],
}
ASSETS = Path(__file__).resolve().parent / "assets"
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
    with st.container(key="page_head"):
        st.title(title, anchor=False)
        if subtitle:
            st.caption(subtitle)


def actor() -> str:
    return st.session_state.get("actor", "Demo Assessor")


def role() -> str:
    return st.session_state.get("role", "Assessor")


# Static presentation CSS only (no user data is ever interpolated here). Concept B "Assurance brief":
# top navigation, a context bar, hairline rules instead of boxes, and status shown as a word plus a colour.
_CSS = """<style>
[data-testid="stMainBlockContainer"] { padding-top: 4.25rem; padding-bottom: 4rem; max-width: 1240px; }
[data-testid="stHeader"] { box-shadow: 0 1px 0 var(--line); }
[data-testid="stMain"] h1 { letter-spacing: -0.02em; line-height: 1.2; }
[data-testid="stMain"] h2, [data-testid="stMain"] h3 { letter-spacing: -0.01em; }
[data-testid="stLogo"], [data-testid="stHeaderLogo"] { height: 1.75rem; width: auto; max-width: none; }

/* context bar: perspective, search, settings, freshness (R-07) */
.st-key-ctx_bar { padding: 0.15rem 0 0.85rem; margin-bottom: 0.6rem; box-shadow: 0 1px 0 var(--line); }
.st-key-ctx_bar .ctx-label { font-size: 0.82rem; color: var(--mute); white-space: nowrap; }
.st-key-ctx_bar .asof { font-size: 0.8rem; color: var(--mute); line-height: 1.3; text-align: right; white-space: nowrap; }
.st-key-ctx_bar .asof b { color: inherit; font-weight: 600; }

.st-key-page_head { gap: 0.3rem; padding: 0 0 0.3rem; }
.st-key-page_head [data-testid="stCaptionContainer"] p { font-size: 0.95rem; max-width: 86ch; line-height: 1.5; }

/* tone words: always a status word, colour only reinforces it */
.tone { display: inline-flex; align-items: center; gap: 0.35rem; font-weight: 500; color: var(--c); white-space: nowrap; }
.tone::before { content: ""; width: 0.45rem; height: 0.45rem; border-radius: 50%; background: currentColor; flex: none; }
.t-bad { --c: var(--bad); } .t-warn { --c: var(--warn); } .t-good { --c: var(--good); } .t-neutral { --c: var(--neutral); }

/* executive brief */
.brief-asof { color: var(--mute); font-size: 0.86rem; margin: 0.2rem 0 0.4rem; }
.brief-head { font-size: 1.75rem; line-height: 1.25; font-weight: 500; letter-spacing: -0.02em; max-width: 32ch; margin: 0; }
.brief-sub { color: var(--mute); font-size: 1rem; margin: 0.5rem 0 0.2rem; max-width: 64ch; line-height: 1.5; }
.sec-head { display: flex; justify-content: space-between; align-items: baseline; font-size: 0.85rem; font-weight: 600;
  color: var(--mute); padding: 0.5rem 0 0.45rem; box-shadow: 0 1px 0 var(--line); margin-bottom: 0.1rem; }
.sec-head span { font-weight: 400; }

/* work items */
[class*="st-key-wi_"] { gap: 0.1rem !important; padding: 0.7rem 0 0.75rem; box-shadow: 0 1px 0 var(--line); }
[class*="st-key-wi_"] [data-testid="stButton"] button { padding: 0; min-height: 0; justify-content: flex-start; text-align: left;
  font-weight: 500; font-size: 1rem; color: inherit; }
[class*="st-key-wi_"] [data-testid="stButton"] button:hover { color: var(--accent); text-decoration: underline; text-underline-offset: 3px; }
[class*="st-key-wi_"] [data-testid="stButton"] button p { font-size: 1rem; }
.wi-meta { display: flex; flex-wrap: wrap; gap: 0.15rem 1.1rem; font-size: 0.86rem; color: var(--mute); align-items: baseline; }
.wi-meta b { color: var(--ink); font-weight: 500; }
.wi-meta .wid { color: var(--ink); font-weight: 500; }
.wi-why { font-size: 0.86rem; color: var(--mute); margin-top: 0.15rem; max-width: 96ch; }
.wi-num { color: var(--mute); font-weight: 500; min-width: 1.4rem; display: inline-block; }

/* evidence chain: requirement -> control -> test -> evidence -> action */
.chain { display: flex; gap: 0.4rem; margin: 0.55rem 0 0.2rem; }
.chain .node { flex: 1 1 0; min-width: 0; padding-top: 0.4rem; border-top: 2px solid var(--c); font-size: 0.8rem; line-height: 1.35; }
.chain .node small { display: block; color: var(--mute); font-size: 0.74rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chain .node .st { color: var(--c); font-weight: 500; display: block; }
.chain .node .nt { color: var(--mute); display: block; }

/* side facts on the brief */
.fact { padding: 0.2rem 0 1.1rem; }
.fact .big { font-size: 1.45rem; font-weight: 500; letter-spacing: -0.02em; line-height: 1.2; }
.fact .small { font-size: 0.86rem; color: var(--mute); }
.meter { display: flex; height: 7px; border-radius: 4px; overflow: hidden; gap: 2px; margin: 0.55rem 0 0.5rem; }
.legend { display: grid; grid-template-columns: 1fr auto; gap: 0.15rem 0.5rem; font-size: 0.86rem; }
.legend span::before { content: ""; display: inline-block; width: 0.5rem; height: 0.5rem; border-radius: 2px; margin-right: 0.45rem; background: var(--c); }

/* record panel */
.rec-id { color: var(--mute); font-size: 0.85rem; }
.rec-title { font-size: 1.3rem; font-weight: 600; letter-spacing: -0.01em; margin: 0.1rem 0 0.4rem; line-height: 1.3; }
.rec-facts { display: flex; flex-wrap: wrap; gap: 0.2rem 1.1rem; font-size: 0.86rem; color: var(--mute); padding-bottom: 0.7rem;
  box-shadow: 0 1px 0 var(--line); }
.rec-facts b { color: var(--ink); font-weight: 500; }
.rec-h { font-size: 0.82rem; font-weight: 600; color: var(--mute); margin: 0.5rem 0 0; padding-bottom: 0.3rem; box-shadow: 0 1px 0 var(--line); }
[class*="st-key-lk_"] { box-shadow: 0 1px 0 var(--line); padding: 0.1rem 0; gap: 0.75rem !important; }
[class*="st-key-lk_"] button { justify-content: flex-start; text-align: left; padding: 0.2rem 0; min-height: 0; }
[class*="st-key-lk_"] button p { font-size: 0.92rem; }
[class*="st-key-lk_"] button > div, [class*="st-key-lk_"] button [data-testid="stMarkdownContainer"] { justify-content: flex-start; width: 100%; text-align: left; }
[class*="st-key-lk_"] button:hover p { color: var(--accent); text-decoration: underline; text-underline-offset: 3px; }
[role="dialog"] [data-testid="stVerticalBlock"] { gap: 0.55rem; }
.rec-row { display: flex; justify-content: space-between; gap: 1rem; padding: 0.3rem 0; font-size: 0.92rem; box-shadow: 0 1px 0 var(--line); }
.rec-row .sub { color: var(--mute); font-size: 0.82rem; }
.rec-p { font-size: 0.93rem; line-height: 1.55; margin: 0 0 0.35rem; }
.calc { font-size: 1rem; display: flex; flex-wrap: wrap; gap: 0.35rem; align-items: baseline; }
.calc span { color: var(--mute); font-size: 0.85rem; }
.calc b { font-weight: 600; font-variant-numeric: tabular-nums; }
.note { font-size: 0.8rem; color: var(--mute); margin-top: 0.3rem; }
.mono-hash { font-size: 0.78rem; color: var(--mute); overflow-wrap: anywhere; }

[data-testid="stMetricValue"] > div { font-size: 1.6rem; font-weight: 600; line-height: 1.15; letter-spacing: -0.01em;
  font-variant-numeric: tabular-nums; white-space: normal; overflow: visible; text-overflow: clip; overflow-wrap: anywhere; }
[data-testid="stMetricLabel"] p { white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.3; }
[data-testid="stMetricLabel"] > div { overflow: visible; }

.st-key-kpi_grid, .st-key-guide_grid { display: grid !important; align-items: stretch !important; gap: 0.75rem; }
.st-key-kpi_grid { grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }
.st-key-guide_grid { grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); }
.st-key-kpi_grid > div, .st-key-guide_grid > div { width: auto !important; height: auto !important; min-width: 0; }
[class*="st-key-tile_"] { height: 100%; padding: 0.85rem 1rem 0.55rem !important; gap: 0.45rem !important; }
[class*="st-key-tile_"] [data-testid="stMetricValue"] > div { font-size: 1.7rem; }
[class*="st-key-tile_"] [data-testid="stMetricLabel"] p { font-size: 0.86rem; opacity: 0.85; }
[class*="st-key-tile_"] > [data-testid="stElementContainer"]:has([data-testid="stButton"]) { margin-top: auto; }
[class*="st-key-tile_"] [data-testid="stButton"] button, [class*="st-key-guide_"] [data-testid="stButton"] button {
  padding-left: 0; min-height: 1.8rem; font-size: 0.86rem; text-decoration: underline; text-underline-offset: 3px;
  text-decoration-color: rgba(128, 145, 165, 0.55); }
[class*="st-key-guide_"]:not(.st-key-guide_grid) { height: 100%; }
[class*="st-key-guide_"] > [data-testid="stElementContainer"]:has([data-testid="stButton"]) { margin-top: auto; }
.st-key-disclaimer { border-left: 3px solid var(--accent) !important; }
.st-key-disclaimer p { font-size: 0.9rem; }
.kpi-summary .kpi-total { opacity: 0.75; margin-right: 0.25rem; }
.kpi-head { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; font-size: 0.78rem; }
.kpi-group { opacity: 0.72; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpi-status { display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.08rem 0.5rem 0.08rem 0.4rem;
  border-radius: 999px; font-weight: 500; white-space: nowrap; background: color-mix(in srgb, var(--c) 15%, transparent); }
.kpi-status::before { content: ""; width: 0.5rem; height: 0.5rem; border-radius: 50%; background: var(--c); }
.kpi-summary { display: flex; flex-wrap: wrap; gap: 0.5rem 1.25rem; align-items: center; margin: 0.25rem 0 0.35rem;
  font-size: 0.9rem; }
.kpi-summary .kpi-status { font-size: 0.82rem; }
.kpi-summary b { font-variant-numeric: tabular-nums; font-weight: 600; margin-left: 0.1rem; }

.tag-row { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.1rem 0 0.2rem; }
.tag-row span { font-size: 0.8rem; font-weight: 500; padding: 0.15rem 0.6rem; border-radius: 999px;
  border: 1px solid rgba(128, 145, 165, 0.45); }
hr { margin: 1.25rem 0; }
@media (max-width: 760px) {
  [data-testid="stMainBlockContainer"] { padding-top: 3.75rem; }
  .st-key-kpi_grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.5rem; }
  [class*="st-key-tile_"] { padding: 0.7rem 0.75rem 0.4rem !important; }
  [class*="st-key-tile_"] [data-testid="stMetricValue"] > div { font-size: 1.35rem; }
  .kpi-head { flex-direction: column-reverse; align-items: flex-start; gap: 0.3rem; }
  .brief-head { font-size: 1.4rem; }
  .chain { flex-wrap: wrap; }
  .chain .node { flex: 1 1 40%; }
  .st-key-ctx_bar .asof { text-align: left; }
}
</style>"""

# Theme-dependent colour tokens. Status colours meet 4.5:1 contrast on their own background.
_TOKENS = {
    "light": "--ink:#1a2633;--mute:#5a6876;--line:rgba(26,38,51,0.10);--accent:#0573ae;"
    "--bad:#b8322b;--warn:#9a5b00;--good:#1b7547;--neutral:#5f6b77;",
    "dark": "--ink:#e3eaf1;--mute:#9aa8b6;--line:rgba(227,234,241,0.12);--accent:#5db4e8;"
    "--bad:#ff8a80;--warn:#f0b35a;--good:#5fd08f;--neutral:#a9b4bf;",
}


def tone_word(text: str, tone: str) -> str:
    """HTML for a status word with its colour dot. Text is escaped; tone selects a fixed class."""
    t = tone if tone in ("bad", "warn", "good", "neutral") else "neutral"
    return f'<span class="tone t-{t}">{html.escape(str(text))}</span>'


def chrome(p: Platform):
    """Global page chrome: styles, logo and the context bar shown above every page."""
    st.html(_CSS + f"<style>:root, .stApp {{{_TOKENS[mode()]}}}</style>")  # :root also reaches dialogs
    st.logo(str(ASSETS / "logo.svg"), size="large")  # the top bar shows the full wordmark
    st.session_state.setdefault("perspective", PERSPECTIVES[0])
    with st.container(key="ctx_bar", horizontal=True, vertical_alignment="center", gap="small"):
        st.html('<span class="ctx-label">Viewing as</span>', width="content")
        st.selectbox(
            "Viewing as",
            PERSPECTIVES,
            key="perspective",
            label_visibility="collapsed",
            width=230,
            help="A demonstration perspective. It changes what the Today page shows; it is not a login.",
        )
        q = st.text_input(
            "Search everything",
            key="global_search",
            placeholder="Search controls, evidence, articles, vendors",
            label_visibility="collapsed",
            help="Searches requirements, controls, risks, evidence, actions, third parties and AI systems.",
        )
        if q and st.session_state.get("_last_search") != q:
            st.session_state["_last_search"] = q
            st.switch_page(PAGES["Search"])
        with st.popover("Settings", icon=":material/tune:"):
            st.markdown("**Global filters**")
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
            st.markdown("**Demonstration identity**")
            st.selectbox("Role (demo only)", ROLES, key="role")
            st.text_input("Your name (recorded in the audit trail)", key="actor", max_chars=60)
            st.caption(ROLE_NOTICE)
            st.caption("Theme: app menu ⋮ → Settings → light or dark.")
        private = " (private session)" if p.svc.settings.workspace_mode == "per_session" else ""
        st.html(
            f'<div class="asof">Assessment of record <b>{p.svc.assessment_date:%d %b %Y}</b><br>'
            f"workspace revision {p.svc.ws.revision()}{private}</div>",
            width="content",
        )


sidebar = chrome  # backwards-compatible name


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
    if fig.layout.title.text:  # leave room for title and legend so they never overlap
        fig.update_layout(
            title=dict(x=0, xanchor="left", xref="paper", y=1, yanchor="top", yref="container", pad=dict(t=6)),
        )
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=78 if fig.layout.title.text else 40, b=10),
        legend=dict(orientation="h", x=0, y=1.02, xanchor="left", yanchor="bottom", traceorder="normal"),
        font=dict(size=13),
        hoverlabel=dict(font_size=13),
    )
    return fig


def status_badge(severity: str, text: str | None = None) -> str:
    """HTML for a status pill (dot + word). Only fixed labels and engine-computed text, always escaped."""
    sev = severity if severity in SEVERITY_LABEL else "neutral"
    label = html.escape(text if text is not None else SEVERITY_LABEL[sev])
    return f'<span class="kpi-status" style="--c:{SEVERITY_COLOR[sev]}">{label}</span>'


def kpi_summary(kpis) -> None:
    """One line that says how many indicators need attention; doubles as the status legend."""
    counts = {s: sum(1 for k in kpis if k.severity == s) for s in SEVERITY_LABEL}
    parts = [f'<span class="kpi-total">{len(kpis)} indicators</span>']
    parts += [f"<span>{status_badge(s)}<b>{n}</b></span>" for s, n in counts.items() if n]
    st.html(f'<div class="kpi-summary">{"".join(parts)}</div>')


def kpi_tile(k, key: str):
    with st.container(border=True, key=f"tile_{key}"):
        st.html(
            f'<div class="kpi-head"><span class="kpi-group">{html.escape(k.group)}</span>{status_badge(k.severity)}</div>'
        )
        st.metric(k.label, k.display, help=k.help)
        if st.button(
            "View records",
            key=key,
            type="tertiary",
            help=f"Open {k.page} filtered to the records behind this indicator",
        ):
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
        f"RegTech DRCI {V3_VERSION}: independent, AI-assisted portfolio project by Hamid Asadi. All organisational data is synthetic. "
        "Not a certified GRC product, not an audit engagement, not legal advice. No affiliation with any consulting firm or authority."
    )
