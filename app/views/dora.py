from datetime import datetime, time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import ValidationError

import ui
from regtech.v3.dora import (
    INCIDENT_TRANSITIONS,
    NOT_SUBMITTED,
    ROI_NOTICE,
    ClassificationInput,
    IncidentInput,
    concentration,
    contract_gaps,
    dependency_edges,
    exit_strategy_assessment,
    register_of_information,
    roi_csv_zip,
    rto_rpo_monitoring,
    testing_coverage,
)
from regtech.v3.service import control_state

p = ui.platform()
flt = ui.consume_drill("DORA")
res = p.snapshot().result
ds = res.dataset
ui.page_header(
    "DORA operational-resilience workspace",
    "Fictional Luxembourg ManCo/AIFM (ACFM). Incident thresholds and deadlines implement RTS (EU) 2024/1772 and (EU) 2025/301 "
    "as read on the Official Journal. " + NOT_SUBMITTED,
)
names = [
    "ICT assets & dependencies",
    "ICT risk management",
    "Incidents",
    "Resilience testing",
    "BCP / DR (RTO-RPO)",
    "Third-party register",
    "Contracts (Art. 30)",
    "Exit strategies",
    "Concentration",
    "Register of Information",
]
hint = {"incidents": "Incidents", "bcp": "BCP / DR (RTO-RPO)", "concentration": "Concentration"}.get(flt.get("tab", ""))
if hint:
    st.info(f"Opened from the dashboard: see the **{hint}** tab.")
tabs = st.tabs(names)

with tabs[0]:
    cif = {c["id"]: c["name"] for c in ds.company["entity"]["critical_or_important_functions"]}
    rows = [
        {
            "Asset": a["id"],
            "Name": a["name"],
            "Type": a["type"],
            "Hosting": a["hosting"],
            "Provider": a.get("provider") or "In-house",
            "CIFs": ", ".join(a.get("cif", [])),
            "Criticality": a["criticality"],
            "Personal data": "Yes" if a.get("personal_data") else "",
            "Legacy": "Yes" if a.get("legacy") else "",
        }
        for a in ds.assets
    ]
    ui.table(pd.DataFrame(rows), "assets", select=False, height=300)
    st.markdown("**Dependency map: provider → ICT asset → critical or important function**")
    edges = [e for e in dependency_edges(ds) if e[1] in {a["id"] for a in ds.assets if a.get("cif")} or e[1] in cif]
    labels = sorted({e[0] for e in edges} | {e[1] for e in edges})
    idx = {l: i for i, l in enumerate(labels)}
    disp = [f"{l} · {cif[l]}" if l in cif else l for l in labels]
    fig = go.Figure(
        go.Sankey(
            node=dict(label=disp, pad=12, thickness=12, color=ui.cat_colors()[0]),
            link=dict(
                source=[idx[e[0]] for e in edges],
                target=[idx[e[1]] for e in edges],
                value=[e[2] for e in edges],
                color="rgba(120,140,160,0.35)",
            ),
        )
    )
    st.plotly_chart(ui.style_fig(fig, 520), width="stretch", theme="streamlit")

with tabs[1]:
    dr = [r for r in res.requirements if r.req.framework == "DORA"]
    lab = {
        "met": "Met",
        "partial": "Partially met",
        "not_met": "Not met",
        "unable": "Unable to conclude",
        "na": "Not applicable",
    }
    rows = [
        {
            "Requirement": r.req.id,
            "Article": r.req.ref,
            "Title": r.req.title,
            "Conclusion": lab[r.status_class],
            "Gates": ", ".join(r.gates),
            "Weakest control": r.effectiveness_summary,
            "Evidence": r.evidence_sufficiency,
        }
        for r in dr
    ]
    cnt = pd.Series([x["Conclusion"] for x in rows]).value_counts()
    cols = st.columns(len(cnt))
    for i, (k2, v2) in enumerate(cnt.items()):
        cols[i].metric(k2, int(v2))
    st.caption(
        "DORA Chapter II-V requirements in scope for ACFM, evidence-gated. ManCos/AIFMs are outside the simplified framework of Art. 16(1)."
    )
    ui.table(pd.DataFrame(rows), "dora_rm", select=False, height=420)

with tabs[2]:
    st.warning(NOT_SUBMITTED, icon=":material/outgoing_mail:")
    incs = p.incidents.all()
    rows = [
        {
            "Incident": i["id"],
            "Title": i["title"],
            "Category": i["category"],
            "Aware at": i["aware_at"],
            "Status": i["status"],
            "Major (RTS 2024/1772)": "MAJOR"
            if i.get("major")
            else ("Not major" if i.get("major") is False else "Not classified"),
            "Personal data breach": "Yes" if i.get("personal_data_breach") else "",
            "Source": i["source"],
        }
        for i in incs
    ]
    sel = ui.table(pd.DataFrame(rows), "inc_table")
    if sel:
        inc = next(i for i in incs if i["id"] == sel["Incident"])
        st.subheader(f"{inc['id']} — {inc['title']}")
        a, b = st.columns(2)
        with a:
            st.markdown("**Classification (decision trace)**")
            if inc.get("classification"):
                for e in inc["classification"].explanation:
                    st.text("• " + e)
                ui.table(
                    pd.DataFrame(
                        [
                            {"Criterion": k, "Met": "Yes" if v[0] else "No", "Detail": v[1]}
                            for k, v in inc["classification"].thresholds.items()
                        ]
                    ),
                    "inc_thr",
                    select=False,
                )
            else:
                st.info("Not yet classified.")
        with b:
            st.markdown("**Reporting calendar (illustrative)**")
            dl = p.incidents.deadlines(inc)
            if dl:
                ui.table(pd.DataFrame(dl), "inc_dl", select=False)
            else:
                st.caption("No DORA reporting deadlines (not classified as major) and no personal-data breach.")
            st.caption(
                "Weekend rule of RTS 2025/301 Art. 5(4) applied for Saturdays/Sundays only; Luxembourg bank holidays are not modelled. "
                "Assumes ACFM is not an Art. 5(5) entity."
            )
            st.markdown(f"**Root cause:** {ui.esc(inc.get('root_cause', '—'))}")
            if inc.get("post_incident_review"):
                st.markdown(f"**Post-incident review:** {ui.esc(inc['post_incident_review'])}")
        st.markdown("**Workflow history**")
        ui.table(pd.DataFrame(inc["events"]), "inc_ev", select=False)
        nxt = sorted(INCIDENT_TRANSITIONS.get(inc["status"], set()) - {"Classified"})
        if inc["status"] == "Detected":
            st.markdown("**Classify (RTS 2024/1772 Arts 6, 8, 9)**")
            if ui.role_gate(("Assessor", "Administrator")):
                with st.form("inc_cls"):
                    c1, c2, c3 = st.columns(3)
                    v = dict(
                        critical_services_affected=c1.checkbox("ICT services supporting a CIF affected (Art. 6(a))"),
                        authorised_services_affected=c1.checkbox("Authorised/supervised services affected (Art. 6(b))"),
                        malicious_unauthorised_access=c1.checkbox(
                            "Successful malicious unauthorised access (Art. 6(c), 9(5)(b))"
                        ),
                        reputational_impact=c1.checkbox("Reputational impact (Art. 2)"),
                        relevant_clients_affected=c1.checkbox("Relevant clients/counterparts affected (Art. 9(1)(f))"),
                        data_loss_adverse_impact=c1.checkbox("Adverse impact on data (Art. 9(5)(a))"),
                        clients_affected_pct=c2.number_input("Clients affected (%)", 0.0, 100.0, 0.0),
                        clients_affected_count=int(c2.number_input("Clients affected (number)", 0, 100_000_000, 0)),
                        counterparts_affected_pct=c2.number_input(
                            "Financial counterparts affected (%)", 0.0, 100.0, 0.0
                        ),
                        transactions_affected_pct=c2.number_input(
                            "Transactions affected (% of daily average)", 0.0, 100.0, 0.0
                        ),
                        duration_hours=c3.number_input("Incident duration (h)", 0.0, 10_000.0, 0.0),
                        cif_service_downtime_hours=c3.number_input("CIF service downtime (h)", 0.0, 10_000.0, 0.0),
                        member_states_affected=int(c3.number_input("Member States affected", 0, 30, 1)),
                        economic_impact_eur=c3.number_input("Economic impact (EUR)", 0.0, 1e11, 0.0),
                    )
                    cd = st.date_input("Classification date", value=datetime.fromisoformat(inc["aware_at"]).date())
                    ctime = st.time_input("Classification time", value=time(12, 0))
                    go_ = st.form_submit_button("Classify and record")
                if go_:
                    try:
                        ci = ClassificationInput(**v)
                    except ValidationError as e:
                        st.error("Input rejected: " + "; ".join(x["msg"] for x in e.errors()))
                    else:
                        c = ui.run_action(
                            lambda: p.incidents.classify_and_record(
                                inc["id"], ci, datetime.combine(cd, ctime), ui.actor(), ui.role()
                            ),
                            "Classification recorded and audited.",
                        )
                        if c:
                            st.rerun()
        elif nxt:
            st.markdown("**Advance the workflow**")
            if ui.role_gate(("Assessor", "Administrator", "Risk Committee")):
                with st.form("inc_tr"):
                    ns = st.selectbox("New status", nxt)
                    d = st.date_input(
                        "Date", value=datetime.fromisoformat(inc["events"][-1]["at"]).date() if inc["events"] else None
                    )
                    t = st.time_input("Time", value=time(12, 0))
                    com = st.text_input("Comment", max_chars=1000)
                    rc = st.text_area("Confirmed root cause (required to close)", max_chars=1000)
                    pir = st.text_area(
                        "Post-incident review reference/summary (required to close a major incident)", max_chars=500
                    )
                    go2 = st.form_submit_button("Record transition")
                if go2:
                    if ui.run_action(
                        lambda: p.incidents.transition(
                            inc["id"], ns, datetime.combine(d, t), ui.actor(), com or ns, ui.role(), rc, pir
                        ),
                        f"{inc['id']} → {ns}",
                    ):
                        st.rerun()
    st.markdown("**Record a new synthetic incident**")
    if ui.role_gate(("Assessor", "Administrator")):
        with st.form("inc_new"):
            a, b = st.columns(2)
            title = a.text_input("Title", max_chars=200)
            cat = b.selectbox(
                "Category",
                ["Cyber attack", "Third-party ICT failure", "System failure", "Data breach", "Human error", "Other"],
            )
            ad = a.date_input("Aware date", value=p.svc.assessment_date)
            at = b.time_input("Aware time", value=time(9, 0))
            cifs = a.multiselect(
                "CIFs affected", [c["id"] for c in ds.company["entity"]["critical_or_important_functions"]]
            )
            tps = b.multiselect("Third parties involved", [t["id"] for t in ds.third_parties])
            pdb = st.checkbox("Personal-data breach (GDPR Art. 33 clock applies)")
            go3 = st.form_submit_button("Record incident (Detected)")
        if go3:
            try:
                ii = IncidentInput(
                    title=title,
                    category=cat,
                    aware_at=datetime.combine(ad, at),
                    cif=cifs,
                    third_parties=tps,
                    personal_data_breach=pdb,
                    reported_by=ui.actor(),
                )
            except ValidationError as e:
                st.error("Input rejected: " + "; ".join(x["msg"] for x in e.errors()))
            else:
                if ui.run_action(lambda: p.incidents.create(ii, ui.role()), "Incident recorded."):
                    st.rerun()

with tabs[3]:
    reg, cov = testing_coverage(ds, p.root)
    st.markdown("**Digital operational resilience testing register (synthetic)**")
    ui.table(pd.DataFrame(reg), "tst_reg", select=False)
    st.markdown("**Annual testing coverage of CIF-supporting assets (DORA Art. 24(6))**")
    cdf = pd.DataFrame(cov)
    st.metric(
        "CIF assets without a test in the last 12 months",
        int((cdf["Annual testing (Art. 24(6))"] == "GAP").sum()),
        help="Based on the testing register above.",
    )
    ui.table(cdf, "tst_cov", select=False)
    st.caption("TLPT (Art. 26) applies only to entities identified by the competent authority; not assumed for ACFM.")

with tabs[4]:
    rr = pd.DataFrame(rto_rpo_monitoring(ds, p.root))
    ui.table(rr, "rto", select=False)
    fig = go.Figure()
    fig.add_bar(x=rr["CIF"], y=rr["RTO target (h)"], name="RTO target (h)", marker_color=ui.cat_colors()[0])
    fig.add_bar(
        x=rr["CIF"],
        y=rr["Achieved RTO (h)"].fillna(0),
        name="Achieved RTO in last exercise (h)",
        marker_color=ui.cat_colors()[1],
        text=["no exercise" if pd.isna(v) else "" for v in rr["Achieved RTO (h)"]],
        textposition="outside",
    )
    fig.update_layout(barmode="group", yaxis_title="Hours", title="Recovery time objective vs achieved")
    st.plotly_chart(ui.style_fig(fig, 340), width="stretch", theme="streamlit")
    bc = [
        {"Control": c, "Name": res.controls[c].control.name, "V3 state": control_state(res.controls[c])}
        for c in res.controls
        if c.startswith("CTL-BCM")
    ]
    st.markdown("**Business-continuity controls**")
    ui.table(pd.DataFrame(bc), "bcm", select=False)

with tabs[5]:
    tiers = {t["Third party"]: t for t in res.third_party_tiers}
    rows = [
        {
            "Third party": t["id"],
            "Name": t["name"],
            "Real entity": "Yes" if t.get("real_entity") else "No (fictional)",
            "Service type": t["ict_service_type"],
            "Supports CIF": "Yes" if t["supports_cif"] else "",
            "CIFs": ", ".join(t["cif"]),
            "Tier": tiers[t["id"]]["Tier"],
            "Concern": tiers[t["id"]]["Overall concern"],
            "Data location": t["data_location"],
            "Designated CTPP": "Yes" if t.get("designated_ctpp") else "",
        }
        for t in ds.third_parties
    ]
    ui.table(pd.DataFrame(rows), "tpr", select=False)

with tabs[6]:
    cg = pd.DataFrame(contract_gaps(ds, p.root))
    st.metric(
        "Register says 'Compliant' but clauses missing",
        int(cg["Consistency check"].str.startswith("INCONSISTENT").sum()),
    )
    ui.table(cg, "cg", select=False)
    st.caption(
        "Clause checklist reflects DORA Art. 30(2) (all ICT services) and Art. 30(3) (CIF services). Clause presence is synthetic review data."
    )

with tabs[7]:
    ui.table(pd.DataFrame(exit_strategy_assessment(ds, p.root)), "exit", select=False)

with tabs[8]:
    conc = concentration(ds)
    a, b = st.columns([3, 2])
    with a:
        df = pd.DataFrame(conc["providers"])
        fig = go.Figure(
            go.Bar(
                y=df["Third party"] + " · " + df["Name"],
                x=df["Share of CIFs (%)"],
                orientation="h",
                marker_color=ui.cat_colors()[0],
                text=df["Share of CIFs (%)"],
                textposition="outside",
                hovertemplate="%{y}: %{x}% of CIFs<extra></extra>",
            )
        )
        fig.update_layout(
            xaxis_title="Share of critical or important functions supported (%)",
            yaxis=dict(autorange="reversed"),
            xaxis_range=[0, 115],
        )
        st.plotly_chart(ui.style_fig(fig, 420), width="stretch", theme="streamlit")
    with b:
        st.metric("ICT spend HHI (0–10 000)", conc["spend_hhi"])
        st.caption(conc["hhi_note"])
        ui.table(pd.DataFrame(conc["per_cif"]), "conc_cif", select=False)
    ui.table(df, "conc", select=False)

with tabs[9]:
    st.warning(ROI_NOTICE, icon=":material/assignment:")
    roi = register_of_information(ds)
    for name, rows in roi.items():
        st.markdown(f"**{name}**")
        ui.table(pd.DataFrame(rows), f"roi_{name[:7]}", select=False)
    st.download_button(
        "Download illustrative RoI extract (CSV zip)",
        roi_csv_zip(ds),
        file_name="RegTech_V3_RoI_illustrative.zip",
        mime="application/zip",
    )
ui.footer()
