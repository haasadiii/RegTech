import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import ValidationError

import records
import ui
from regtech.v3.scenarios import HYPOTHETICAL, TEMPLATES, TREATMENTS, ScenarioInput, heat_positions, simulate
from regtech.v3.schemas import AppetiteOverride, ReviewDecision, RiskReassessment

p = ui.platform()
flt = ui.consume_drill("Risk")
res = p.snapshot().result
ds = res.dataset
m = ds.methodology
ui.page_header(
    "ICT risk register & scenario simulator",
    "Observed assessment (engine output) and clearly separated hypothetical scenarios. Scores are ordinal 1–25 judgements, "
    "not calibrated probabilities.",
)
tabs = st.tabs(["Risk register", "Heat maps", "Scenario simulator", "Reassessment & appetite"])
if flt.get("tab") == "simulator":
    st.info(
        "Opened from the guided demo: go to the **Scenario simulator** tab — the ransomware template is pre-selected."
    )
    st.session_state["sim_tpl"] = flt.get("template", "Ransomware")

with tabs[0]:
    c = st.columns([2, 2, 2])
    q = c[0].text_input("Search", key="rk_q")
    cats = c[1].multiselect("Category", sorted({ra.risk.category for ra in res.risks}), key="rk_cat")
    stt = c[2].multiselect(
        "Appetite status",
        ["Within appetite", "Above appetite (within tolerance)", "Outside tolerance"],
        default=["Above appetite (within tolerance)", "Outside tolerance"] if flt.get("appetite") == "above" else [],
        key="rk_st",
    )
    rows = []
    for ra in res.risks:
        if q and q.lower() not in f"{ra.risk.id} {ra.risk.title}".lower():
            continue
        if cats and ra.risk.category not in cats:
            continue
        if stt and ra.appetite_status not in stt:
            continue
        rows.append(
            {
                "Risk": ra.risk.id,
                "Title": ra.risk.title,
                "Category": ra.risk.category,
                "Owner": ra.risk.owner,
                "Inherent": ra.inherent_score,
                "Residual (dem.)": ra.residual_score,
                "Prudent": ra.residual_by_basis["prudent"],
                "Asserted": ra.residual_by_basis["asserted"],
                "Rating": ra.residual_rating,
                "Appetite": ra.appetite,
                "Tolerance": ra.tolerance,
                "Status": ra.appetite_status,
                "Due to untested": "Yes" if ra.breach_due_to_untested else "",
                "Treatment": ra.treatment_decision,
            }
        )
    sel = ui.table(pd.DataFrame(rows), "rk_table", height=380)
    if sel:
        ra = next(x for x in res.risks if x.risk.id == sel["Risk"])
        st.subheader(f"{ra.risk.id} — {ra.risk.title}")
        records.summary("risk", ra.risk.id)
        st.markdown(
            f"**Cause:** {ui.esc(ra.risk.cause)}  \n**Event:** {ui.esc(ra.risk.event)}  \n**Consequence:** {ui.esc(ra.risk.consequence)}"
        )
        a, b = st.columns([3, 2])
        with a:
            vals = [
                ("Inherent", ra.inherent_score),
                ("Demonstrated", ra.residual_score),
                ("Prudent", ra.residual_by_basis["prudent"]),
                ("Asserted", ra.residual_by_basis["asserted"]),
                ("Best case", ra.best_case_residual),
            ]
            fig = go.Figure(
                go.Bar(
                    x=[v[0] for v in vals],
                    y=[v[1] for v in vals],
                    marker_color=ui.cat_colors()[0],
                    text=[v[1] for v in vals],
                    textposition="outside",
                    hovertemplate="%{x}: %{y}<extra></extra>",
                )
            )
            fig.add_hline(
                y=ra.appetite,
                line_dash="dot",
                annotation_text=f"Appetite {ra.appetite}",
                annotation_position="top right",
            )
            fig.add_hline(
                y=ra.tolerance,
                line_dash="dash",
                annotation_text=f"Tolerance {ra.tolerance}",
                annotation_position="top right",
            )
            fig.update_layout(yaxis_title="Score (1–25)", yaxis_range=[0, 26], showlegend=False)
            st.plotly_chart(ui.style_fig(fig, 320), width="stretch", theme="streamlit")
        with b:
            st.metric("Appetite status", ra.appetite_status)
            st.metric("Escalation", ra.escalation)
            st.caption(f"Treatment: {ra.treatment_decision}" + (f" · plan due {ra.plan_due}" if ra.plan_due else ""))
            if ra.untested_controls:
                st.warning("Relies on untested controls: " + ", ".join(ra.untested_controls))
        st.markdown("**Calculation trace**")
        st.text(ra.calculation_trace)
        if st.button("Simulate this risk", key="rk_sim"):
            st.session_state["sim_tpl"] = next((k for k, v in TEMPLATES.items() if v == ra.risk.id), ra.risk.id)
            st.info("Template loaded — open the Scenario simulator tab.")

with tabs[1]:
    hp = pd.DataFrame(heat_positions(res))
    a, b = st.columns(2)
    for col, (title, lx, ix) in zip(
        (a, b), [("Inherent", "Inherent L", "Inherent I"), ("Residual — demonstrated", "Residual L", "Residual I")]
    ):
        with col:
            fig = go.Figure()
            for i in range(1, 6):
                for j in range(1, 6):
                    sc = i * j
                    band = "#e8f4ea" if sc <= 4 else "#fdf3dc" if sc <= 9 else "#fde4d6" if sc <= 14 else "#f9d6d6"
                    fig.add_shape(
                        type="rect",
                        x0=j - 0.5,
                        x1=j + 0.5,
                        y0=i - 0.5,
                        y1=i + 0.5,
                        fillcolor=band,
                        line=dict(color="#ffffff", width=2),
                        layer="below",
                    )
            fig.add_scatter(
                x=hp[ix],
                y=hp[lx],
                mode="markers+text",
                text=hp["Risk"],
                textposition="top center",
                marker=dict(size=10, color=ui.cat_colors()[0], line=dict(color="#ffffff", width=2)),
                customdata=hp[["Title", "Inherent", "Residual"]].values,
                hovertemplate="%{text}: %{customdata[0]}<br>Inherent %{customdata[1]} · Residual %{customdata[2]}<extra></extra>",
            )
            fig.update_layout(
                title=title,
                xaxis=dict(title="Impact", range=[0.5, 5.5], dtick=1),
                yaxis=dict(title="Likelihood", range=[0.5, 5.5], dtick=1),
                showlegend=False,
            )
            st.plotly_chart(ui.style_fig(fig, 460), width="stretch", theme="streamlit")
    st.caption(
        "Background bands: Low ≤4, Moderate ≤9, High ≤14, Critical ≤25 (methodology.yaml). Residual positions are continuous values "
        "from the engine formula. Observed results only — no hypothetical data on this tab."
    )

with tabs[2]:
    st.error(
        f"{HYPOTHETICAL}. Nothing on this tab changes the assessment, the risk register or remediation status.",
        icon=":material/science:",
    )
    tpl_names = list(TEMPLATES)
    default = st.session_state.get("sim_tpl", "Ransomware")
    tpl = st.selectbox(
        "Scenario template", tpl_names, index=tpl_names.index(default) if default in tpl_names else 0, key="sim_tpl_sel"
    )
    base = next(r for r in ds.risks if r.id == TEMPLATES[tpl])
    obs = next(ra for ra in res.risks if ra.risk.id == base.id)
    st.caption(
        f"Starts from {base.id} '{base.title}' ({base.category}). Observed: inherent {obs.inherent_score}, residual {obs.residual_score} ({obs.appetite_status})."
    )
    a, b, c = st.columns(3)
    with a:
        st.markdown("**Threat & impact assumptions**")
        lik = st.slider("Likelihood", 1, 5, base.likelihood, key=f"sim_L_{tpl}")
        imp = {
            d: st.slider(f"Impact — {d.replace('_', ' ')}", 1, 5, v, key=f"sim_I_{tpl}_{d}")
            for d, v in base.impact.items()
        }
    with b:
        st.markdown("**Evidence & controls**")
        ev = st.select_slider(
            "Evidence assumption for untested controls",
            options=[0.0, 0.25, 0.5, 0.75, 1.0],
            value=0.0,
            key=f"sim_ev_{tpl}",
            help="0 = demonstrated basis (no credit without a test); 0.5 = prudent; 1.0 = management assertion.",
        )
        links = [l.control_id for l in base.controls]
        rem = st.multiselect("Hypothetically remediate (tested effective)", links, key=f"sim_rem_{tpl}")
        ovr = {}
        with st.expander("Override individual control effectiveness"):
            for cid in links:
                if cid in rem:
                    continue
                if st.checkbox(f"{cid}", key=f"sim_o_{tpl}_{cid}"):
                    ovr[cid] = st.slider(f"{cid} effectiveness", 0.0, 1.0, 0.5, 0.05, key=f"sim_ov_{tpl}_{cid}")
    with c:
        st.markdown("**Appetite & treatment**")
        app_ = m["risk_appetite"]["categories"][base.category]
        appetite = st.number_input(
            "Risk appetite (max residual)", 1.0, 25.0, float(app_["appetite"]), 0.5, key=f"sim_app_{tpl}"
        )
        tolerance = st.number_input("Risk tolerance", 1.0, 25.0, float(app_["tolerance"]), 0.5, key=f"sim_tol_{tpl}")
        treat = st.radio("Treatment", list(TREATMENTS), key=f"sim_tr_{tpl}")
        st.caption(TREATMENTS[treat])
        tl = (
            st.slider("Levels of financial impact transferred", 0, 4, 1, key=f"sim_tl_{tpl}")
            if treat == "Transfer"
            else 0
        )
    try:
        sr = simulate(
            res,
            ScenarioInput(
                template=tpl,
                likelihood=lik,
                impact=imp,
                control_scores=ovr,
                untested_credit=ev,
                appetite=appetite,
                tolerance=tolerance,
                treatment=treat,
                remediate_controls=rem,
                transfer_levels=tl,
            ),
        )
    except (ValidationError, ValueError) as e:
        st.error(f"Scenario rejected: {e}")
    else:
        for w in sr.warnings:
            st.warning(w)
        df = pd.DataFrame(sr.rows)
        x, y = st.columns([3, 2])
        with x:
            fig = go.Figure(
                go.Bar(
                    x=df["Measure"],
                    y=df["Score"],
                    text=df["Score"],
                    textposition="outside",
                    marker_color=[
                        ui.cat_colors()[0] if t != "HYPOTHETICAL" else ui.cat_colors()[1] for t in df["Type"]
                    ],
                    marker_pattern_shape=["" if t != "HYPOTHETICAL" else "/" for t in df["Type"]],
                    customdata=df[["Type", "Appetite status"]].values,
                    hovertemplate="%{x}: %{y}<br>%{customdata[0]} · %{customdata[1]}<extra></extra>",
                )
            )
            fig.add_hline(
                y=sr.appetite,
                line_dash="dot",
                annotation_text=f"Appetite {sr.appetite}",
                annotation_position="top right",
            )
            fig.add_hline(
                y=sr.tolerance,
                line_dash="dash",
                annotation_text=f"Tolerance {sr.tolerance}",
                annotation_position="top right",
            )
            fig.update_layout(
                yaxis_title="Score (1–25)",
                yaxis_range=[0, 26],
                showlegend=False,
                title="Observed bases (solid) vs hypothetical (hatched)",
            )
            st.plotly_chart(ui.style_fig(fig, 380), width="stretch", theme="streamlit")
        with y:
            st.markdown("**How the result was computed**")
            for e in sr.explanation:
                st.caption("• " + e)
        ui.table(df, "sim_rows", select=False)
        st.markdown("**Control assumptions**")
        ui.table(pd.DataFrame(sr.controls), "sim_ctl", select=False)
    st.markdown("**Template comparison (default assumptions, observed bases)**")
    comp = []
    for t in TEMPLATES:
        s2 = simulate(res, ScenarioInput(template=t))
        r = {row["Measure"]: row["Score"] for row in s2.rows}
        comp.append(
            {
                "Template": t,
                "Risk": s2.risk_id,
                "Inherent": r["Inherent"],
                "Demonstrated": r["Residual — demonstrated"],
                "Prudent": r["Residual — prudent"],
                "Asserted": r["Residual — asserted"],
                "Best case": r["Best case (all linked controls effective)"],
                "Appetite": s2.appetite,
                "Tolerance": s2.tolerance,
            }
        )
    ui.table(pd.DataFrame(comp), "sim_comp", select=False)

with tabs[3]:
    st.caption(
        "Re-assessment inputs become effective only after independent approval; appetite changes are a Risk Committee decision. All audited."
    )
    a, b = st.columns(2)
    with a:
        st.markdown("**Propose a risk re-assessment**")
        if ui.role_gate(("Assessor", "Administrator")):
            with st.form("rr_form"):
                rid = st.selectbox("Risk", [r.id for r in ds.risks])
                base = next(r for r in ds.risks if r.id == rid)
                L = st.slider("Likelihood", 1, 5, 3)
                dims = {
                    d: st.slider(d.replace("_", " "), 1, 5, 3, key=f"rr_{d}")
                    for d in ["financial", "operational", "regulatory", "data_protection", "reputational"]
                }
                rat = st.text_area("Rationale (min 10 characters)", max_chars=1500)
                go_ = st.form_submit_button("Submit for approval")
            if go_:
                try:
                    inp = RiskReassessment(risk_id=rid, likelihood=L, impact=dims, rationale=rat, assessor=ui.actor())
                except ValidationError as e:
                    st.error("Input rejected: " + "; ".join(x["msg"] for x in e.errors()))
                else:
                    ui.run_action(lambda: p.svc.submit_risk_reassessment(inp, ui.role()), "Submitted (Draft).")
        pend = [r for r in p.svc.ws.rows("risk_reassessments", order="id DESC") if r["status"] == "Draft"]
        if pend:
            ui.table(
                pd.DataFrame(pend)[["id", "risk_id", "likelihood", "impact", "assessor", "created_at"]],
                "rr_pend",
                select=False,
            )
            if ui.role_gate(("Reviewer", "Administrator")):
                with st.form("rr_rev"):
                    rid2 = st.selectbox("Proposal", [r["id"] for r in pend])
                    dec = st.radio("Decision", ["Approve", "Reject"], horizontal=True)
                    com = st.text_area("Comment", max_chars=1000)
                    go2 = st.form_submit_button("Record decision")
                if go2:
                    try:
                        d = ReviewDecision(decision=dec, reviewer=ui.actor(), comment=com)
                    except ValidationError as e:
                        st.error("Input rejected: " + "; ".join(x["msg"] for x in e.errors()))
                    else:
                        if ui.run_action(
                            lambda: p.svc.review_risk_reassessment(int(rid2), d, ui.role()),
                            "Decision recorded; engine re-run.",
                        ):
                            st.rerun()
    with b:
        st.markdown("**Risk appetite & tolerance (Risk Committee)**")
        cur = m["risk_appetite"]["categories"]
        ui.table(pd.DataFrame([{"Category": k, **v} for k, v in cur.items()]), "app_tbl", select=False)
        if ui.role_gate(("Risk Committee", "Administrator")):
            with st.form("app_form"):
                cat = st.selectbox("Category", list(cur))
                ap = st.number_input("Appetite", 1.0, 25.0, float(cur[cat]["appetite"]), 0.5)
                to = st.number_input("Tolerance", 1.0, 25.0, float(cur[cat]["tolerance"]), 0.5)
                rat = st.text_area("Rationale / minute reference (min 10 characters)", max_chars=1000)
                go3 = st.form_submit_button("Record Risk Committee decision")
            if go3:
                try:
                    inp = AppetiteOverride(category=cat, appetite=ap, tolerance=to, rationale=rat, set_by=ui.actor())
                except ValidationError as e:
                    st.error("Input rejected: " + "; ".join(x["msg"].replace("Value error, ", "") for x in e.errors()))
                else:
                    if ui.run_action(lambda: p.svc.set_appetite(inp, ui.role()), "Appetite updated; engine re-run."):
                        st.rerun()
ui.footer()
