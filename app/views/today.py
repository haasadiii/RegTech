"""Today: one home per demonstration perspective (redesign R-04, R-05, R-06, R-08).

Executive Management sees the position in one sentence and at most five priorities, each with its evidence
chain. The other perspectives see one queue that combines controls, evidence, requirements, risks, incidents
and actions, ordered by one documented rule. Clicking an item opens its record on the right.
"""

import html

import streamlit as st

import records
import ui
from regtech.v3.workqueue import GROUP_TITLE, PERSPECTIVE_PURPOSE, Model

p = ui.platform()
m = Model(p)
per = st.session_state.get("perspective", "Executive Management")
VISIBLE_PER_GROUP = 3  # keeps the first screen to a handful of items (R-05); the rest is one click away


def _e(x) -> str:
    return html.escape("" if x is None else str(x))


def chain_html(nodes: list[dict]) -> str:
    out = []
    for n in nodes:
        tone = n["tone"] if n["tone"] in ("bad", "warn", "good", "neutral") else "neutral"
        out.append(
            f'<div class="node t-{tone}"><small>{_e(n["label"])}</small><span class="st">{_e(n["status"])}</span>'
            f'<span class="nt">{_e(n["note"])}</span></div>'
        )
    return f'<div class="chain">{"".join(out)}</div>'


def item(it, n: int | None = None, show_chain: bool = False):
    with st.container(key=f"wi_{it.kind}_{it.id}"):
        num = f"{n}. " if n else ""
        if st.button(f"{num}{it.title}", key=f"open_{it.kind}_{it.id}", type="tertiary", help=f"Open {it.id}"):
            records.open_panel(*it.record)
        meta = (
            f'<div class="wi-meta"><span class="wid">{_e(it.id)}</span>{ui.tone_word(it.status, it.tone)}'
            f"<span>Owner <b>{_e(it.owner_label)}</b></span>"
            f"<span>{_e(it.due_label)}</span><span>Next: {_e(it.next_action)}</span></div>"
        )
        body = chain_html(m.chain(it)) if show_chain else ""
        st.html(meta + body + f'<div class="wi-why">{_e(it.why)}</div>')


# ------------------------------------------------------------------ executive brief
if per == "Executive Management":
    left, right = st.columns([2.6, 1], gap="large")
    with left:
        head, sub = m.headline()
        st.html(
            '<div class="brief-asof">Synthetic data for a fictional Luxembourg management company. '
            "Demonstration perspective: Executive Management.</div>"
            f'<h1 class="brief-head">{_e(head)}</h1><p class="brief-sub">{_e(sub)}</p>'
            '<div class="sec-head">Priorities<span>ordered by consequence, then due date</span></div>'
        )
        for i, it in enumerate(m.executive_priorities(), 1):
            item(it, n=i, show_chain=True)
    with right:
        ev = m.evidence_counts()
        total = sum(ev.values())
        avail, outd, miss = ev.get("Available", 0), ev.get("Outdated", 0), ev.get("Missing", 0)
        unable = sum(1 for r in m.res.requirements if r.status_class == "unable")
        above = [r for r in m.res.risks if str(r.appetite_status).startswith("Above")]
        beyond_tol = [r for r in above if "within tolerance" not in str(r.appetite_status)]
        st.html(
            '<div class="sec-head">Evidence health</div>'
            f'<div class="fact"><div class="big">{avail} of {total}</div><div class="small">evidence items are current</div>'
            f'<div class="meter"><i style="flex:{avail};background:var(--good)"></i><i style="flex:{outd};background:var(--warn)"></i>'
            f'<i style="flex:{miss};background:var(--bad)"></i></div><div class="legend">'
            f'<span style="--c:var(--good)">Available</span><b>{avail}</b><span style="--c:var(--warn)">Outdated</span><b>{outd}</b>'
            f'<span style="--c:var(--bad)">Missing</span><b>{miss}</b></div></div>'
            '<div class="sec-head">Cannot be concluded</div>'
            f'<div class="fact"><div class="big">{unable}</div><div class="small">requirements have no control demonstrated '
            "with current evidence (NO_ASSURANCE gate).</div></div>"
            '<div class="sec-head">Risks above appetite</div>'
            f'<div class="fact"><div class="big">{len(above)} of {len(m.res.risks)}</div><div class="small">'
            + (
                "all within tolerance on the demonstrated basis."
                if not beyond_tol
                else f"{len(beyond_tol)} beyond tolerance on the demonstrated basis."
            )
            + "</div></div>"
        )
        if st.button("See every indicator on the dashboard", key="to_dash"):
            st.switch_page(ui.PAGES["Dashboard"])
        st.button(  # a callback, because the perspective widget is already rendered in the context bar
            "Work through it as Compliance Officer",
            key="to_co",
            on_click=lambda: st.session_state.update(perspective="Compliance Officer"),
        )

# ------------------------------------------------------------------ practitioner queues
else:
    ui.page_header(f"Today, as {per}", PERSPECTIVE_PURPOSE[per])
    owner = None
    if per == "Control Owner":
        owners = m.control_owners()
        owner = st.selectbox(
            "Whose work",
            owners,
            index=owners.index("CISO") if "CISO" in owners else 0,
            key="today_owner",
            help="A demonstration choice of control owner, not a login.",
            width=320,
        )
    q = m.queue(per, owner=owner)
    unassigned = sum(1 for it in q if it.owner is None)
    groups: dict[str, list] = {}
    for it in q:
        groups.setdefault(it.group, []).append(it)
    note = (
        "Read-only: nothing on this page changes data. Tests, reviews and closures are recorded by other roles under "
        "segregation of duties. "
        if per == "Internal Auditor"
        else ""
    )
    st.html(
        f'<p class="wi-why">{note}{len(q)} items in {len(groups)} groups, '
        + (f"{unassigned} without an owner (shown as Unassigned). " if unassigned else "each with an owner. ")
        + "Ordered by consequence, then due date.</p>"
    )
    if not q:
        st.info("Nothing needs attention from this perspective in the current assessment.")
    for g, items in groups.items():
        st.html(f'<div class="sec-head">{_e(GROUP_TITLE[g])}<span>{len(items)}</span></div>')
        for it in items[:VISIBLE_PER_GROUP]:
            item(it, show_chain=it.kind in ("control", "risk") and per != "Control Owner")
        if len(items) > VISIBLE_PER_GROUP:
            with st.expander(f"Show {len(items) - VISIBLE_PER_GROUP} more"):
                for it in items[VISIBLE_PER_GROUP:]:
                    item(it)

ui.footer()
