import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import ValidationError

import records
import ui
from regtech.remediation import TRANSITIONS
from regtech.v3.schemas import RemediationEventInput

p = ui.platform()
flt = ui.consume_drill("Remediation")
snap = p.snapshot()
res = snap.result
ad = p.svc.assessment_date
ui.page_header(
    "Remediation & workflow",
    "Owner, root cause, corrective action, target date, evidence, independent retest, approval and "
    "risk acceptance — with enforced state transitions and segregation of duties.",
)
for w in snap.warnings:
    st.warning(w)
CLOSED = ("Closed", "Risk accepted")
tabs = st.tabs(["Action tracker", "Board progress", "What-if (hypothetical)"])

with tabs[0]:
    c = st.columns([2, 1, 2, 1, 1])
    q = c[0].text_input("Search", value=flt.get("action", ""), key="rm_q", placeholder="RA-008, CTL-IAM-03, owner…")
    pr = c[1].multiselect(
        "Priority", ["P1", "P2", "P3"], default=[flt["priority"]] if flt.get("priority") else [], key="rm_pr"
    )
    stt = c[2].multiselect("Status", list(TRANSITIONS), key="rm_st")
    op = c[3].toggle("Open only", value=bool(flt.get("open")), key="rm_open")
    od = c[4].toggle("Overdue only", value=bool(flt.get("overdue")), key="rm_od")
    rows = []
    for a in res.actions:
        if q and q.lower() not in f"{a.id} {a.control_id} {a.title} {a.owner}".lower():
            continue
        if pr and a.priority not in pr:
            continue
        if stt and a.status not in stt:
            continue
        if op and a.status in CLOSED:
            continue
        overdue = a.status not in CLOSED and a.due < ad
        if od and not overdue:
            continue
        rows.append(
            {
                "Action": a.id,
                "Control": a.control_id,
                "Title": a.title,
                "Priority": a.priority,
                "Owner": a.owner,
                "Status": a.status,
                "Due": a.due.isoformat(),
                "Days to due": (a.due - ad).days,
                "Overdue": "OVERDUE" if overdue else "",
                "Root cause category": a.root_cause_category,
                "Origin": snap.action_meta.get(a.id, {}).get("origin", ""),
            }
        )
    st.caption(f"{len(rows)} of {len(res.actions)} actions · overdue measured at the assessment date {ad}.")
    sel = ui.table(pd.DataFrame(rows), "rm_table", height=340)
    if sel is None and len(rows) == 1:
        sel = rows[0]
    if sel:
        a = next(x for x in res.actions if x.id == sel["Action"])
        meta = snap.action_meta.get(a.id, {})
        st.subheader(f"{a.id} — {a.title}")
        records.summary("action", a.id)
        m = st.columns(5)
        m[0].metric("Status", a.status)
        m[1].metric("Priority", a.priority)
        m[2].metric(
            "Due",
            a.due.isoformat(),
            delta=f"{(a.due - ad).days} days",
            delta_color="normal" if a.due >= ad else "inverse",
        )
        m[3].metric("Owner", a.owner)
        m[4].metric("Approver", a.approver)
        if meta.get("note"):
            st.info(meta["note"])
        st.caption(f"Why this priority: {a.priority_reason}")
        x, y = st.columns(2)
        with x:
            st.markdown(f"**Root cause ({ui.esc(a.root_cause_category)}):** {ui.esc(a.root_cause)}")
            st.markdown("**Corrective action plan**")
            for s in a.action_plan:
                st.markdown("- " + ui.esc(s))
            st.markdown(
                f"**Linked requirements:** {', '.join(a.requirements)}  \n**Linked risks:** {', '.join(a.risks)}  \n**Gaps:** {', '.join(a.gap_ids)}"
            )
        with y:
            st.markdown(f"**Closure criteria (evidence required):** {ui.esc(a.closure_evidence_required)}")
            st.markdown(
                f"**Independent retest:** {ui.esc(a.retest_procedure)} — by {ui.esc(a.retester)}, planned {a.retest_planned}"
            )
            st.markdown(
                f"**Evidence provided:** {a.closure_evidence_provided or '—'} · **Retest:** {a.retest_result}"
                + (f" by {a.retest_performed_by} on {a.retest_date}" if a.retest_performed_by else "")
                + f" · **Approved by:** {a.approved_by or '—'}"
            )
            st.caption(
                "Rules: 'Ready for retest' needs ACCEPTED workspace evidence for this control; 'Retest passed' needs an APPROVED "
                "independent test (tester ≠ owner) recorded by that tester; 'Closed' needs an approver ≠ owner and ≠ retester AND the "
                "live engine showing the control Effective with sufficient, demonstrated evidence. Risk acceptance needs a rationale "
                "and an expiry date."
            )
        st.markdown("**History**")
        hist = [
            {
                "Date": e["event_date"],
                "Status": e["status"],
                "By": e["actor"],
                "Role": e.get("role", ""),
                "Comment": e.get("comment", ""),
                "Evidence": e.get("closure_evidence_id") or "",
            }
            for e in p.svc.remediation_events(a.id)
        ]
        ui.table(
            pd.DataFrame(hist)
            if hist
            else pd.DataFrame([{"Date": str(a.opened), "Status": "Open", "By": "Assessment of record"}]),
            "rm_hist",
            select=False,
        )
        nxt = sorted(TRANSITIONS[a.status])
        if nxt:
            st.markdown("**Record the next workflow step**")
            with st.form("rm_event"):
                ns = st.selectbox("New status", nxt)
                ed = st.date_input("Event date", value=ad, min_value=a.opened, max_value=ad)
                ws_ev = [e["id"] for e in p.svc.workspace_evidence() if e["control_id"] == a.control_id]
                ev = st.selectbox(
                    "Closure evidence (for 'Ready for retest')",
                    ["—"] + ws_ev,
                    help="Register and get the evidence accepted in the Evidence register first.",
                )
                exp = st.date_input("Risk-acceptance expiry (for 'Risk accepted')", value=None, min_value=ad)
                com = st.text_area("Comment / rationale", max_chars=1500)
                go_ = st.form_submit_button(f"Record as {ui.actor()} ({ui.role()})")
            if go_:
                try:
                    inp = RemediationEventInput(
                        action_id=a.id,
                        status=ns,
                        event_date=ed,
                        actor=ui.actor(),
                        comment=com,
                        closure_evidence_id=None if ev == "—" else ev,
                        acceptance_expiry=exp,
                    )
                except ValidationError as e:
                    st.error("Input rejected: " + "; ".join(x["msg"].replace("Value error, ", "") for x in e.errors()))
                else:
                    if ui.run_action(
                        lambda: p.svc.record_remediation_event(inp, ui.role()), f"{a.id} → {ns} recorded and audited."
                    ):
                        st.rerun()
        else:
            st.success(f"{a.id} is {a.status}: terminal state.")

with tabs[1]:
    df = pd.DataFrame(
        [
            {"Action": a.id, "Priority": a.priority, "Status": a.status, "Due": a.due, "Open": a.status not in CLOSED}
            for a in res.actions
        ]
    )
    k = st.columns(4)
    k[0].metric("Actions", len(df))
    k[1].metric("Closed / accepted", int((~df["Open"]).sum()))
    k[2].metric("Open P1", int(((df["Priority"] == "P1") & df["Open"]).sum()))
    k[3].metric("Overdue", len(p.overdue(res.actions)))
    a, b = st.columns(2)
    with a:
        fig = go.Figure()
        for i, pr_ in enumerate(["P1", "P2", "P3"]):
            sub = df[df["Priority"] == pr_]
            fig.add_bar(
                x=["Open", "Closed / accepted"],
                y=[int(sub["Open"].sum()), int((~sub["Open"]).sum())],
                name=pr_,
                marker_color=ui.cat_colors()[i],
            )
        fig.update_layout(barmode="group", title="Progress by priority", yaxis_title="Actions")
        st.plotly_chart(ui.style_fig(fig, 340), width="stretch", theme="streamlit")
    with b:
        df["Due month"] = pd.to_datetime(df["Due"]).dt.to_period("M").astype(str)
        g = df[df["Open"]].groupby(["Due month", "Priority"]).size().unstack(fill_value=0)
        fig = go.Figure()
        for i, pr_ in enumerate(["P1", "P2", "P3"]):
            if pr_ in g:
                fig.add_bar(x=list(g.index), y=list(g[pr_]), name=pr_, marker_color=ui.cat_colors()[i])
        fig.update_layout(barmode="stack", title="Open actions by due month", yaxis_title="Actions")
        st.plotly_chart(ui.style_fig(fig, 340), width="stretch", theme="streamlit")
    st.caption(
        "Board reporting counts only recorded workflow states. Hypothetical what-if improvements never appear here."
    )

with tabs[2]:
    st.error(
        "HYPOTHETICAL — shows the potential effect IF selected actions were completed and the controls tested effective with current "
        "evidence. It does not change any action status, finding or official KPI.",
        icon=":material/science:",
    )
    open_actions = [a for a in res.actions if a.status not in CLOSED]
    default = [a.id for a in open_actions if a.priority == "P1"]
    pick = st.multiselect(
        "Actions to assume completed",
        [a.id for a in open_actions],
        default=default,
        format_func=lambda i: f"{i} · {next(x.control_id for x in open_actions if x.id == i)}",
    )
    if pick:
        ctl = [next(x.control_id for x in open_actions if x.id == i) for i in pick]
        hyp = p.svc.hypothetical(ctl)
        k0, k1 = res.kpis(), hyp.kpis()
        rows = [
            {"Indicator": lbl, "Observed": k0[key], "Hypothetical": k1[key], "Change": round(k1[key] - k0[key], 2)}
            for key, lbl in [
                ("requirements_met", "Requirements met"),
                ("requirements_not_met", "Requirements not met"),
                ("requirements_unable", "Unable to conclude"),
                ("controls_key_failed", "Key control failures"),
                ("controls_evidence_insufficient", "Controls with insufficient evidence"),
                ("risks_above_appetite", "Risks above appetite"),
                ("risks_outside_tolerance", "Risks outside tolerance"),
                ("avg_residual", "Average residual score"),
            ]
        ]
        ui.table(pd.DataFrame(rows), "wi_rows", select=False)
        rr = [
            {
                "Risk": r0.risk.id,
                "Title": r0.risk.title,
                "Observed residual": r0.residual_score,
                "Hypothetical residual": next(r1.residual_score for r1 in hyp.risks if r1.risk.id == r0.risk.id),
                "Observed status": r0.appetite_status,
                "Hypothetical status": next(r1.appetite_status for r1 in hyp.risks if r1.risk.id == r0.risk.id),
            }
            for r0 in res.risks
        ]
        rr = [r for r in rr if r["Observed residual"] != r["Hypothetical residual"]]
        st.markdown("**Risks whose residual would change**")
        ui.table(pd.DataFrame(rr), "wi_risks", select=False)
ui.footer()
