import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import ValidationError

import ui
from regtech.v3.vendors import BidderInput

p = ui.platform()
flt = ui.consume_drill("Third parties")
res = p.snapshot().result
ds = res.dataset
ui.page_header(
    "Third-party ICT risk management",
    "Inventory, tiering, due diligence, contractual and exit assessment, DDQ, "
    "multi-bidder comparison with disqualification rules, and downloadable vendor reports. Providers are fictional unless marked.",
)
tabs = st.tabs(["Inventory & tiering", "Vendor assessment", "Due-diligence questionnaire", "RFP comparison"])

with tabs[0]:
    tiers = pd.DataFrame(res.third_party_tiers)
    conc = st.multiselect(
        "Overall concern",
        ["High", "Medium", "Low"],
        default=[flt["concern"]] if flt.get("concern") else [],
        key="tp_conc",
    )
    view = tiers[tiers["Overall concern"].isin(conc)] if conc else tiers
    cols = [
        "Third party",
        "Name",
        "Real entity",
        "Supports CIF",
        "Tier",
        "Inherent score",
        "Assurance score",
        "Overall concern",
        "Assurance gaps",
        "Review frequency",
        "Due diligence age (months)",
        "Notes",
    ]
    ui.table(view[cols], "tp_tiers", select=False)
    fig = go.Figure()
    # Concern is a status, so it uses the status colours (always with the text label in the legend).
    CONCERN_COLORS = {"High": ui.STATUS["critical"], "Medium": ui.STATUS["warning"], "Low": ui.STATUS["good"]}
    for c in ["High", "Medium", "Low"]:
        sub = tiers[tiers["Overall concern"] == c]
        fig.add_scatter(
            x=sub["Assurance score"],
            y=sub["Inherent score"],
            mode="markers+text",
            text=sub["Third party"],
            textposition="top center",
            name=f"Concern: {c}",
            marker=dict(size=11, color=CONCERN_COLORS[c], line=dict(color="rgba(255,255,255,0.8)", width=1.5)),
            hovertemplate="%{text}<br>Assurance %{x} · Inherent %{y}<extra></extra>",
        )
    fig.update_layout(
        xaxis_title="Assurance score (0–1, higher is better)",
        yaxis_title="Inherent score (1–5)",
        title="Inherent exposure vs assurance",
    )
    st.plotly_chart(ui.style_fig(fig, 380), width="stretch", theme="streamlit")
    st.caption("Tiering and assurance weights are in config/methodology.yaml (tprm). Concern uses the V2 rules.")

with tabs[1]:
    tp_ids = [t["id"] for t in ds.third_parties]
    tp_id = st.selectbox(
        "Third party",
        tp_ids,
        format_func=lambda x: f"{x} · {next(t['name'] for t in ds.third_parties if t['id'] == x)}",
        key="tp_sel",
    )
    prof = p.vendors.profile(ds, res, tp_id)
    t, tier = prof["tp"], prof["tier"]
    m = st.columns(5)
    m[0].metric("Tier", tier["Tier"])
    m[1].metric("Overall concern", tier["Overall concern"])
    m[2].metric("Assurance score", tier["Assurance score"])
    m[3].metric("Review frequency", tier["Review frequency"])
    freq_m = {"Annual": 12, "Every 2 years": 24, "Every 3 years": 36}.get(tier["Review frequency"])
    nxt = None
    if freq_m:
        from regtech.v3.service import evidence_expiry

        nxt = evidence_expiry(prof["last_dd"], freq_m)
    m[4].metric(
        "Next review due",
        str(nxt) if nxt else tier["Review frequency"],
        delta="overdue" if nxt and nxt < p.svc.assessment_date else None,
        delta_color="inverse",
    )
    st.caption(
        f"Services: {', '.join(t['services'])} · data location: {t['data_location']} · substitutability: {t['substitutability']} · "
        f"subcontractors documented: {'Yes' if t.get('subcontractors_documented') else 'No'} · due diligence before contract: "
        f"{'Yes' if t.get('due_diligence_before_contract') else 'No'}"
    )
    st.markdown("**Due-diligence results by domain (security, data protection, cloud, resilience, AI)**")
    if prof["due_diligence"]:
        ui.table(
            pd.DataFrame(prof["due_diligence"])[
                [
                    "Check",
                    "Domain",
                    "Due-diligence check",
                    "Observed (register)",
                    "Result",
                    "Reference",
                    "Follow-up RFI questions",
                ]
            ],
            "tp_dd",
            select=False,
        )
    else:
        st.caption("Due diligence checks apply to CIF-supporting providers only.")
    a, b = st.columns(2)
    with a:
        st.markdown("**Contractual requirements (Art. 30)**")
        st.dataframe(
            pd.DataFrame([prof["contract"]]).T.rename(columns={0: ""}) if prof["contract"] else pd.DataFrame(),
            width="stretch",
        )
    with b:
        st.markdown("**Exit strategy (Art. 28(8))**")
        st.dataframe(
            pd.DataFrame([prof["exit"]]).T.rename(columns={0: ""}) if prof["exit"] else pd.DataFrame(), width="stretch"
        )
    st.markdown("**Linked risks and remediation**")
    ui.table(
        pd.DataFrame(
            [
                {"Risk": r.risk.id, "Title": r.risk.title, "Residual": r.residual_score, "Status": r.appetite_status}
                for r in prof["risks"]
            ]
        ),
        "tp_risks",
        select=False,
    )
    ui.table(
        pd.DataFrame(
            [
                {
                    "Action": a_.id,
                    "Control": a_.control_id,
                    "Title": a_.title,
                    "Priority": a_.priority,
                    "Status": a_.status,
                    "Due": a_.due.isoformat(),
                }
                for a_ in prof["actions"]
            ]
        ),
        "tp_acts",
        select=False,
    )
    st.download_button(
        "Download vendor assessment report (HTML)",
        p.vendors.report_html(ds, res, tp_id).encode("utf-8"),
        file_name=f"RegTech_V3_Vendor_Assessment_{tp_id}.html",
        mime="text/html",
    )

with tabs[2]:
    st.caption(
        "Request-for-information bank used for onboarding and periodic review. Knock-out questions exclude a CIF provider when answered unsatisfactorily."
    )
    rfi = pd.DataFrame(res.rfi)
    dom = st.multiselect("Domain", sorted(rfi["Domain"].unique()), key="rfi_dom")
    ko = st.toggle("Knock-out questions only", key="rfi_ko")
    if dom:
        rfi = rfi[rfi["Domain"].isin(dom)]
    if ko:
        rfi = rfi[rfi["Knock-out"] == "Yes"]
    ui.table(rfi, "rfi", select=False, height=420)

with tabs[3]:
    doc = p.vendors.rfp_doc()
    st.caption(f"{doc['tender']} · scale: {doc['scale']}")
    st.markdown("**Criterion weights** (must sum to 1.00 — edit to test sensitivity)")
    wdf = pd.DataFrame([{"Criterion": c["id"], "Name": c["name"], "Weight": c["weight"]} for c in doc["criteria"]])
    ed = st.data_editor(
        wdf,
        disabled=["Criterion", "Name"],
        hide_index=True,
        key="rfp_w",
        column_config={"Weight": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.05, format="%.2f")},
    )
    weights = dict(zip(ed["Criterion"], ed["Weight"].astype(float)))
    try:
        cmp_ = p.vendors.compare(weights)
    except ValueError as e:
        st.error(f"{e} (current total {sum(weights.values()):.2f}) — showing documented weights instead.")
        cmp_ = p.vendors.compare()
    if cmp_["note"]:
        st.warning(cmp_["note"])
    df = pd.DataFrame(cmp_["rows"])
    ui.table(df, "rfp_rows", select=False)
    fig = go.Figure()
    fig.add_bar(
        x=df["Bidder"] + " · " + df["Name"].str.replace(" (FICTIONAL)", "", regex=False),
        y=df["Weighted score (%)"],
        marker_color=[ui.cat_colors()[0] if q == "Yes" else ui.STATUS["neutral"] for q in df["Qualified"]],
        marker_pattern_shape=["" if q == "Yes" else "x" for q in df["Qualified"]],
        text=[
            f"{s}% · {'rank ' + str(r) if q == 'Yes' else 'DISQUALIFIED'}"
            for s, r, q in zip(df["Weighted score (%)"], df["Rank"], df["Qualified"])
        ],
        textposition="outside",
        hovertemplate="%{x}<br>%{y}%<extra></extra>",
    )
    fig.update_layout(
        yaxis_title="Weighted score (%)",
        yaxis_range=[0, 110],
        showlegend=False,
        title=f"Recommended: {cmp_['recommended'] or 'none qualified'} (disqualified bidders hatched grey)",
    )
    st.plotly_chart(ui.style_fig(fig, 360), width="stretch", theme="streamlit")
    st.caption(
        "Disqualification happens BEFORE ranking: V2 knock-out questions and the V3 critical floor (any criterion scored 0). "
        f"Tie-break: {cmp_['tie_break']}."
    )
    st.markdown("**Add a fictional bidder**")
    if ui.role_gate(("Assessor", "Administrator")):
        with st.form("bidder"):
            name = st.text_input("Bidder name (will be labelled FICTIONAL)", max_chars=80)
            sc = {}
            cols = st.columns(len(doc["criteria"]))
            for i, c in enumerate(doc["criteria"]):
                sc[c["id"]] = int(cols[i].number_input(c["id"], 0, 5, 3, help=c["name"]))
            kof = st.multiselect("Knock-out questions failed", doc["knock_out_questions"])
            notes = st.text_input("Notes", max_chars=500)
            conf = st.checkbox("I confirm this bidder and its answers are fictional.")
            go_ = st.form_submit_button("Add bidder")
        if go_:
            try:
                bi = BidderInput(name=name, scores=sc, knock_out_failed=kof, notes=notes, synthetic_confirmation=conf)
            except ValidationError as e:
                st.error("Input rejected: " + "; ".join(x["msg"].replace("Value error, ", "") for x in e.errors()))
            else:
                if ui.run_action(lambda: p.vendors.add_bidder(bi, ui.actor(), ui.role()), "Bidder added and audited."):
                    st.rerun()
ui.footer()
