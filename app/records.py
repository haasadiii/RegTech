"""Record panel (redesign R-01, R-02): one renderer for controls, requirements, risks, actions, evidence and incidents.

Every record answers four questions: why it has its status, what evidence supports it, who owns it and what
happens next. All content comes from ``regtech.v3.workqueue.Model``, which reads the engine result only.
Engine text and record titles are synthetic data, but they are still escaped before any HTML is rendered.
"""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

import ui
from regtech.v3.workqueue import Model

KIND_LABEL = {
    "control": "Control",
    "requirement": "Requirement",
    "risk": "Risk",
    "action": "Remediation action",
    "evidence": "Evidence",
    "incident": "Incident",
}


def _e(x) -> str:
    return "" if x is None else html.escape(str(x))


def _d(d) -> str:
    return d.strftime("%d %b %Y").lstrip("0") if d else ""


def model(p=None) -> Model:
    return Model(p or ui.platform())


# ------------------------------------------------------------------ navigation inside the panel
def _go(kind: str, rid: str, in_panel: bool):
    if in_panel:
        st.session_state["panel"] = (kind, rid)
        st.rerun(scope="fragment")
    else:
        open_panel(kind, rid)


def _link(kind: str, rid: str, label: str, right_html: str, key: str, in_panel: bool):
    """A row whose label opens another record; the right side shows its status word."""
    with st.container(horizontal=True, vertical_alignment="center", key=f"lk_{key}"):
        if st.button(label, key=f"lkb_{key}", type="tertiary", width="stretch"):
            _go(kind, rid, in_panel)
        if right_html:
            st.html(right_html, width="content")


def _h(text: str):
    st.html(f'<div class="rec-h">{_e(text)}</div>')


def _header(rec: dict, facts: list[str]):
    st.html(
        f'<div class="rec-id">{_e(KIND_LABEL[rec["kind"]])} {_e(rec["id"])}</div>'
        f'<div class="rec-title">{_e(rec["title"])}</div>'
        f'<div class="rec-facts">{"".join(f"<span>{f}</span>" for f in facts if f)}</div>'
    )


def _confidence(conf):
    st.html(
        f'<p class="rec-p">{ui.tone_word(conf.label, conf.tone)}&nbsp; {_e(conf.detail)}</p>'
        f'<div class="note">Engine: {_e(conf.engine_term)}</div>'
    )


def evidence_block(rec: dict):
    """Evidence items with status, age against validity, location and (for V3 uploads) the SHA-256 hash."""
    if not rec["evidence"]:
        st.html('<p class="rec-p">No evidence is mapped to this control.</p>')
        return
    rows = []
    for ev in rec["evidence"]:
        if ev["status"] == "Missing":
            age = f"None on file; required every {ev['validity_months']} months"
        else:
            age = f"{ev['age_months']} of {ev['validity_months']} months of validity used"
        extra = ""
        if ev.get("sha256"):
            extra = f'<div class="mono-hash">SHA-256 {_e(ev["sha256"])}, uploaded by {_e(ev["uploaded_by"])}</div>'
        rows.append(
            f'<div class="rec-row"><div><b>{_e(ev["id"])}</b> {_e(ev["title"])}'
            f'<div class="sub">{_e(ev["type"])}{", dated " + _d(ev["date"]) if ev["date"] else ""}. {_e(age)}.</div>'
            f'<div class="sub">{_e(ev["location"])}</div>{extra}</div>'
            f"<div>{ui.tone_word(ev['status'], ev['tone'])}</div></div>"
        )
    st.html("".join(rows))


# ------------------------------------------------------------------ renderers per kind
def _control(rec: dict, in_panel: bool):
    facts = [
        ui.tone_word(rec["state"], rec["tone"]),
        "<b>Key control</b>" if rec["key"] else "",
        _e(rec["domain"]),
        f"Owner <b>{_e(rec['owner'])}</b>",
        f"Last tested <b>{_d(rec['last_test'])}</b>" if rec["last_test"] else "Not tested",
    ]
    _header(rec, facts)
    _h("Why it has this status")
    st.html("".join(f'<p class="rec-p">{_e(w)}</p>' for w in rec["why"]))
    _h("Evidence confidence")
    _confidence(rec["confidence"])
    if rec["requirements"] or rec["risks"]:
        _h("What it affects")
        for r in rec["requirements"]:
            _link(
                "requirement",
                r["id"],
                r["name"],
                ui.tone_word(r["status"], r["tone"]),
                f"{rec['id']}_r_{r['id']}",
                in_panel,
            )
        for r in rec["risks"]:
            right = ui.tone_word("Above appetite" if r["tone"] == "warn" else "Within appetite", r["tone"])
            _link("risk", r["id"], f"Risk {r['id']}, {r['name']}", right, f"{rec['id']}_k_{r['id']}", in_panel)
    _h("Evidence")
    evidence_block(rec)
    _h("How the score was calculated")
    f, sc = rec["factors"], rec["scores"]
    st.html(
        f'<div class="calc"><span>Implementation</span><b>{f["implementation"]}</b><span>× design</span><b>{f["design"]}</b>'
        f"<span>× operating</span><b>{f['operating']}</b><span>=</span><b>{rec['score']:.2f}</b></div>"
        f'<div class="note">By basis: demonstrated {sc.get("demonstrated", 0):.2f}, prudent {sc.get("prudent", 0):.2f}, '
        f"asserted {sc.get('asserted', 0):.2f}. Factors from config/methodology.yaml.</div>"
    )
    with st.expander("Engine decision trace"):
        st.html("<ol>" + "".join(f'<li class="rec-p">{_e(t)}</li>' for t in rec["trace"]) + "</ol>")
    _h("Next action")
    a = rec["action"]
    if a:
        _action_summary(a, in_panel, key=f"{rec['id']}_a")
    else:
        st.html('<p class="rec-p">No open remediation action.</p>')


def _action_summary(a: dict, in_panel: bool, key: str):
    st.html(
        f'<p class="rec-p"><b>{_e(a["id"])}</b> {_e(a["title"])}. {_e(a["priority"])}, {_e(a["status"].lower())}, '
        f"due {_d(a['due'])}. Owner <b>{_e(a['owner'])}</b>, accountable {_e(a['accountable'])}.</p>"
        + (
            '<div class="note">Blocking closure:</div><ul>'
            + "".join(f'<li class="rec-p">{_e(b)}</li>' for b in a["blockers"])
            + "</ul>"
            if a["blockers"]
            else ""
        )
    )
    with st.container(horizontal=True):
        if st.button(f"Open {a['id']}", key=f"oa_{key}", type="primary"):
            _go("action", a["id"], in_panel)
        if st.button("Go to the remediation workflow", key=f"gr_{key}"):
            ui.drill("Remediation", {"action": a["id"]})


def _requirement(rec: dict, in_panel: bool):
    _header(rec, [ui.tone_word(rec["status"], rec["tone"]), f"Owner <b>{_e(rec['owner'])}</b>", _e(rec["category"])])
    _h("Why it has this status")
    _confidence(rec["confidence"])
    for g in rec["gates"]:
        st.html(f'<p class="rec-p"><b>{_e(g["gate"])}</b>: {_e(g["text"])}</p>')
    st.html(f'<div class="note">{_e(rec["rationale"])}</div>')
    _h("Mapped controls")
    for c in rec["controls"]:
        right = ui.tone_word(c["state"], c["tone"])
        label = f"{c['id']}{' (key)' if c['key'] else ''}, {c['name']}"
        _link("control", c["id"], label, right, f"{rec['id']}_c_{c['id']}", in_panel)
    _h("Evidence gaps")
    if rec["evidence_gaps"]:
        st.html("".join(f'<p class="rec-p">{_e(g)}</p>' for g in rec["evidence_gaps"]))
    else:
        st.html('<p class="rec-p">None. The required evidence for the mapped controls is current.</p>')
    _h("Scores")
    st.html(
        f'<div class="calc"><span>Demonstrated</span><b>{rec["compliance_score"]:.2f}</b>'
        f"<span>asserted</span><b>{rec['asserted_score']:.2f}</b></div>"
        '<div class="note">Before gates. The status above is after gates.</div>'
    )
    if rec["actions"]:
        _h("Open remediation")
        for a in rec["actions"]:
            _link(
                "action",
                a["id"],
                f"{a['id']}, {a['title']}",
                f"due {_d(a['due'])}",
                f"{rec['id']}_a_{a['id']}",
                in_panel,
            )


def _risk(rec: dict, in_panel: bool):
    _header(
        rec,
        [
            ui.tone_word(rec["status"], rec["tone"]),
            f"Owner <b>{_e(rec['owner'])}</b>",
            f"Appetite <b>{_e(rec['appetite'])}</b>, tolerance <b>{_e(rec['tolerance'])}</b>",
        ],
    )
    _h("Residual by basis")
    rows = "".join(
        f'<div class="rec-row"><span>{_e(b.capitalize())}</span><span><b>{v:.1f}</b> '
        f"{ui.tone_word(rec['status_by_basis'].get(b, ''), 'warn' if str(rec['status_by_basis'].get(b, '')).startswith('Above') else 'good')}</span></div>"
        for b, v in rec["by_basis"].items()
    )
    i = rec["inherent"]
    st.html(
        rows + f'<div class="note">Inherent {i["likelihood"]} × {i["impact"]} = {i["score"]} ({_e(i["rating"])}).</div>'
    )
    _h("How it was calculated")
    st.html("<ol>" + "".join(f'<li class="rec-p">{_e(t)}</li>' for t in rec["trace"]) + "</ol>")
    _h("Linked controls")
    for c in rec["controls"]:
        _link(
            "control",
            c["id"],
            f"{c['id']} ({c['relevance']}), {c['name']}",
            ui.tone_word(c["state"], c["tone"]),
            f"{rec['id']}_c_{c['id']}",
            in_panel,
        )
    _h("Next action")
    if rec["actions"]:
        for a in rec["actions"]:
            _link(
                "action",
                a["id"],
                f"{a['id']}, {a['title']}",
                f"due {_d(a['due'])}",
                f"{rec['id']}_a_{a['id']}",
                in_panel,
            )
    else:
        st.html(
            f'<p class="rec-p">Treatment plan due {_d(rec["plan_due"])}; escalation to {_e(rec["escalation"])}.</p>'
        )


def _action(rec: dict, in_panel: bool):
    _header(
        rec,
        [
            ui.tone_word(rec["status"], "bad" if rec["overdue"] else "warn"),
            f"<b>{_e(rec['priority'])}</b>",
            f"Owner <b>{_e(rec['owner'])}</b>",
            f"Due <b>{_d(rec['due'])}</b>" + (" (overdue)" if rec["overdue"] else ""),
        ],
    )
    _h("Why it exists")
    st.html(
        f'<p class="rec-p">{_e(rec["priority_reason"])}.</p><p class="rec-p">Root cause: {_e(rec["root_cause"])}</p>'
    )
    _link("control", rec["control_id"], f"Control {rec['control_id']}", "", f"{rec['id']}_c", in_panel)
    _h("Plan")
    st.html("<ol>" + "".join(f'<li class="rec-p">{_e(s)}</li>' for s in rec["plan"]) + "</ol>")
    _h("What closure needs")
    st.html(
        f'<p class="rec-p">Evidence: {_e(rec["closure_evidence_required"])}</p>'
        f'<p class="rec-p">Independent retest: {_e(rec["retest_procedure"])}</p>'
        + "".join(f'<p class="rec-p">{ui.tone_word("Blocking", "warn")}&nbsp; {_e(b)}</p>' for b in rec["blockers"])
    )
    if st.button("Go to the remediation workflow", key=f"gr_{rec['id']}"):
        ui.drill("Remediation", {"action": rec["id"]})


def _evidence(rec: dict, in_panel: bool):
    _header(
        rec,
        [ui.tone_word(rec["status"], rec["tone"]), _e(rec["type"]), f"Owner <b>{_e(rec['owner'])}</b>"],
    )
    _h("Evidence")
    evidence_block({"evidence": [rec]})
    _h("Supports")
    _link("control", rec["control_id"], f"{rec['control_id']}, {rec['control']}", "", f"{rec['id']}_c", in_panel)
    for rid in rec["requirements"]:
        _link("requirement", rid, rid, "", f"{rec['id']}_r_{rid}", in_panel)


def _incident(rec: dict, in_panel: bool):
    _header(
        rec,
        [
            ui.tone_word(rec["status"], "warn"),
            _e(rec["category"]),
            f"Owner <b>{_e(rec['owner'] or 'Unassigned')}</b>",
            f"Aware {_e(rec['aware_at'])}",
        ],
    )
    _h("Reporting deadlines (illustrative)")
    st.html(
        '<p class="rec-p">Computed with RTS (EU) 2025/301. This tool never submits a report and does not track '
        "submissions, so a past deadline is not evidence that a report is late.</p>"
    )
    if rec["deadlines"]:
        st.dataframe(pd.DataFrame(rec["deadlines"]), hide_index=True, width="stretch")
    _h("Context")
    st.html(
        f'<p class="rec-p">Critical or important functions: {_e(", ".join(rec["cif"]) or "none")}. '
        f"Third parties: {_e(', '.join(rec['third_parties']) or 'none')}.</p>"
        f'<p class="rec-p">Root cause: {_e(rec["root_cause"])}</p>'
    )


RENDER = {
    "control": _control,
    "requirement": _requirement,
    "risk": _risk,
    "action": _action,
    "evidence": _evidence,
    "incident": _incident,
}


def render(kind: str, rid: str, in_panel: bool = True, m: Model | None = None):
    m = m or model()
    try:
        rec = m.record(kind, rid)
    except (KeyError, StopIteration):
        st.info(f"{KIND_LABEL.get(kind, kind)} {rid} is not in the current assessment.")
        return
    RENDER[kind](rec, in_panel)
    st.html(
        '<div class="note" style="margin-top:1rem">Synthetic data. Every status and number above comes from the '
        "assessment engine; nothing is estimated by this panel.</div>"
    )


@st.dialog("Record", position="right", width=760)
def _panel():
    kind, rid = st.session_state.get("panel", (None, None))
    if kind:
        render(kind, rid, in_panel=True)


def open_panel(kind: str, rid: str):
    """Open the right-side record sheet (one click from any list)."""
    st.session_state["panel"] = (kind, rid)
    _panel()


def handle_deeplink():
    """`?record=control:CTL-IAM-03` opens that record when the link is first loaded."""
    val = st.query_params.get("record")
    if val and st.session_state.get("_deeplink") != val and ":" in val:
        st.session_state["_deeplink"] = val
        kind, rid = val.split(":", 1)
        if kind in RENDER:
            open_panel(kind, rid)


def summary(kind: str, rid: str):
    """Inline 'evidence behind this record' block for list pages (R-01): visible right after a row is selected."""
    m = model()
    try:
        rec = m.record(kind, rid)
    except (KeyError, StopIteration):
        return
    with st.container(border=True, key=f"sum_{kind}_{rid}"):
        st.html('<div class="rec-h" style="margin-top:0">Evidence behind this record</div>')
        if kind == "control":
            _confidence(rec["confidence"])
            evidence_block(rec)
        elif kind == "requirement":
            _confidence(rec["confidence"])
            for c in rec["controls"]:
                st.html(
                    f'<p class="rec-p"><b>{_e(c["id"])}</b> {_e(c["name"])}&nbsp; {ui.tone_word(c["state"], c["tone"])}</p>'
                )
                evidence_block(m.control_record(c["id"]))
        elif kind == "risk":
            for c in rec["controls"]:
                st.html(
                    f'<p class="rec-p"><b>{_e(c["id"])}</b> ({_e(c["relevance"])}) {_e(c["name"])}&nbsp; '
                    f"{ui.tone_word(c['state'], c['tone'])}</p>"
                )
                if c["id"] in m.controls:
                    evidence_block(m.control_record(c["id"]))
        elif kind == "action":
            evidence_block(m.control_record(rec["control_id"]))
            st.html(f'<p class="rec-p">Closure needs: {_e(rec["closure_evidence_required"])}</p>')
        elif kind == "evidence":
            evidence_block({"evidence": [rec]})
        if st.button("Open the full record", key=f"sumopen_{kind}_{rid}", icon=":material/right_panel_open:"):
            open_panel(kind, rid)
