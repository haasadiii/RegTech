from collections import Counter

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ui
from regtech.v3.service import control_state

p = ui.platform()
snap = p.snapshot()
res = snap.result
ui.page_header(
    "Executive dashboard",
    f"Board and management view · assessment date {p.svc.assessment_date} · "
    f"engine run {snap.duration_ms:.0f} ms · every figure is computed from the current data and links to its records.",
)
if snap.warnings:
    for w in snap.warnings:
        st.warning(w)

kpis = p.kpis()
# Keep each domain's indicators next to each other (groups in first-appearance order, engine order within a group).
group_rank = {g: i for i, g in enumerate(dict.fromkeys(k.group for k in kpis))}
kpis = sorted(kpis, key=lambda k: group_rank[k.group])
ui.kpi_summary(kpis)
with st.container(key="kpi_grid"):
    for k in kpis:
        ui.kpi_tile(k, f"kpi_{k.key}")

st.divider()
c1, c2 = st.columns(2)
with c1:
    st.subheader("Compliance posture by framework")
    reqs = ui.filters_requirements([r for r in res.requirements if r.status_class != "na"])
    lab = {"met": "Met", "partial": "Partially met", "not_met": "Not met", "unable": "Unable to conclude"}
    cnt = Counter((r.req.framework, lab[r.status_class]) for r in reqs)
    fws = sorted({r.req.framework for r in reqs}, key=lambda f: -sum(cnt[(f, s)] for s in lab.values()))
    from regtech.v3.platform import SOURCE_CATEGORY

    src = {r.req.framework: SOURCE_CATEGORY.get(r.category, r.category) for r in reqs}
    fig = go.Figure()
    for s in ["Met", "Partially met", "Not met", "Unable to conclude"]:
        fig.add_bar(
            # Two-line tick labels keep the plot area (and so the legend) wide enough to read.
            y=[f"{f}<br><span style='font-size:11px'>{src[f]}</span>" for f in fws],
            x=[cnt[(f, s)] for f in fws],
            customdata=[f"{f} · {src[f]}" for f in fws],
            name=s,
            orientation="h",
            marker=dict(color=ui.COMPLIANCE_COLORS[s], line=dict(width=2, color="rgba(0,0,0,0)")),
            hovertemplate="%{customdata}<br>" + s + ": %{x}<extra></extra>",
        )
    fig.update_layout(
        barmode="stack", bargap=0.35, xaxis_title="Applicable requirements", yaxis=dict(autorange="reversed")
    )
    st.plotly_chart(ui.style_fig(fig, 380), width="stretch", theme="streamlit")
    st.caption(
        "Source type distinguishes EU law, CSSF supervisory requirements, voluntary frameworks/standards and internal policy. "
        "Statuses are after evidence gates."
    )
with c2:
    st.subheader("Control states (explicit, gate-aware)")
    states = Counter(control_state(c) for c in res.controls.values())
    order = ["Effective", "Partially effective", "Not tested", "Insufficient evidence", "Ineffective"]
    fig = go.Figure(
        go.Bar(
            x=order,
            y=[states.get(s, 0) for s in order],
            marker_color=[ui.STATE_COLORS[s] for s in order],
            text=[states.get(s, 0) for s in order],
            textposition="outside",
            hovertemplate="%{x}: %{y} controls<extra></extra>",
        )
    )
    fig.update_layout(yaxis_title="Controls", showlegend=False)
    st.plotly_chart(ui.style_fig(fig, 380), width="stretch", theme="streamlit")
    st.caption(
        "'Effective' requires a current operating-effectiveness test and sufficient evidence; a policy never suffices."
    )

c3, c4 = st.columns(2)
with c3:
    st.subheader("Risk heat map — inherent vs residual (demonstrated)")
    which = st.segmented_control(
        "Basis",
        ["Inherent", "Residual (demonstrated)", "Residual (asserted)"],
        default="Residual (demonstrated)",
        key="hm_basis",
    )
    z = [[0] * 5 for _ in range(5)]
    names = [[[] for _ in range(5)] for _ in range(5)]
    for ra in res.risks:
        if which == "Inherent":
            L, I = ra.likelihood, ra.impact
        elif which == "Residual (asserted)":
            from regtech.risk import _links, residual_for

            r = residual_for(ra.risk, res.dataset, _links(ra.risk, res.dataset, res.controls), 1.0, True)
            L, I = r["rL"], r["rI"]
        else:
            L, I = ra.residual_likelihood, ra.residual_impact
        li, ii = min(5, max(1, round(L))), min(5, max(1, round(I)))
        z[li - 1][ii - 1] += 1
        names[li - 1][ii - 1].append(ra.risk.id)
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=[1, 2, 3, 4, 5],
            y=[1, 2, 3, 4, 5],
            colorscale=[[0, "rgba(0,0,0,0)"], [0.01, ui.SEQ_BLUE[0]], [1, ui.SEQ_BLUE[-1]]],
            text=[[", ".join(c) for c in row] for row in names],
            hovertemplate="Likelihood %{y} · Impact %{x}<br>%{text}<extra></extra>",
            xgap=2,
            ygap=2,
            showscale=False,
        )
    )
    for i in range(5):
        for j in range(5):
            if z[i][j]:
                fig.add_annotation(
                    x=j + 1,
                    y=i + 1,
                    text=str(z[i][j]),
                    showarrow=False,
                    font=dict(color="#ffffff" if z[i][j] > 2 else "#191919"),
                )
    fig.update_layout(xaxis_title="Impact (1-5)", yaxis_title="Likelihood (1-5)")
    st.plotly_chart(ui.style_fig(fig, 360), width="stretch", theme="streamlit")
    st.caption(
        "Residual positions are rounded to the grid; exact scores are in the risk register. Ordinal scales, not probabilities."
    )
with c4:
    st.subheader("Remediation by priority and status")
    df = pd.DataFrame([{"Priority": a.priority, "Status": a.status} for a in res.actions])
    st_order = ["Open", "In progress", "Ready for retest", "Retest failed", "Retest passed", "Closed", "Risk accepted"]
    fig = go.Figure()
    cc = ui.cat_colors()
    for i, s in enumerate([s for s in st_order if s in set(df["Status"])]):
        sub = df[df["Status"] == s].groupby("Priority").size()
        fig.add_bar(
            x=["P1", "P2", "P3"], y=[int(sub.get(pp, 0)) for pp in ["P1", "P2", "P3"]], name=s, marker_color=cc[i]
        )
    fig.update_layout(barmode="stack", yaxis_title="Actions", showlegend=True, bargap=0.45)
    st.plotly_chart(ui.style_fig(fig, 360), width="stretch", theme="streamlit")
    od = p.overdue(res.actions)
    st.caption(f"{len(od)} overdue at the assessment date. Hypothetical what-if results never appear here.")

st.subheader("Framework summary table")
ui.table(
    pd.DataFrame(p.framework_posture())[
        [
            "Framework",
            "Source type",
            "Requirements",
            "Not applicable",
            "Met",
            "Partial",
            "Not met",
            "Unable to conclude",
            "Gate-limited",
            "Met (%)",
            "Average demonstrated score",
        ]
    ],
    "fw_table",
    select=False,
)
ui.footer()
