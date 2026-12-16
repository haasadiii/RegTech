import pandas as pd
import streamlit as st
import yaml

import records
import ui
from regtech.verification import level2_register, load_verification, source_documents
from regtech.v3.platform import SOURCE_CATEGORY
from regtech.v3.service import control_state

p = ui.platform()
res = p.snapshot().result
ds = res.dataset
flt = ui.consume_drill("Regulatory")
ui.page_header(
    "Regulatory intelligence",
    "Article-level register, applicability, requirement→control→evidence traceability, "
    "verification against official texts, interpretations and regulatory change.",
)
STATUS_LABEL = {
    "met": "Met",
    "partial": "Partially met",
    "not_met": "Not met",
    "unable": "Unable to conclude",
    "na": "Not applicable",
}
ver_by = {r["Requirement ID"]: r for r in res.reference_register}

tab_names = [
    "Requirement register",
    "Requirement → control matrix",
    "Cross-framework overlap",
    "Verification register",
    "Source register",
    "Legal interpretations",
    "Regulatory change",
]
if flt.get("tab") == "sources":
    st.info("Opened from the dashboard: see the **Verification register** and **Source register** tabs.")
tabs = st.tabs(tab_names)

with tabs[0]:
    c = st.columns([2, 1, 1, 1, 1])
    q = c[0].text_input("Search (ID, article, title, summary)", key="reg_q")
    fw = c[1].multiselect("Framework", sorted({r.req.framework for r in res.requirements}), key="reg_fw")
    default_status = [STATUS_LABEL[flt["status_class"]]] if flt.get("status_class") else []
    stt = c[2].multiselect("Conclusion", list(STATUS_LABEL.values()), default=default_status, key="reg_st")
    src_default = (
        ["Legal requirement (EU law)", "Supervisory requirement (CSSF)"] if flt.get("category") == "legal" else []
    )
    src = c[3].multiselect("Source type", sorted(set(SOURCE_CATEGORY.values())), default=src_default, key="reg_src")
    gated = c[4].toggle("Gate-limited only", value=bool(flt.get("gated")), key="reg_gated")
    reqs = ui.filters_requirements(res.requirements)
    rows = []
    for r in reqs:
        if fw and r.req.framework not in fw:
            continue
        if stt and STATUS_LABEL[r.status_class] not in stt:
            continue
        if src and SOURCE_CATEGORY.get(r.category, r.category) not in src:
            continue
        if gated and not r.gates:
            continue
        hay = " ".join([r.req.id, r.req.ref, r.req.title, r.req.summary]).lower()
        if q and q.lower() not in hay:
            continue
        v = ver_by.get(r.req.id, {})
        rows.append(
            {
                "ID": r.req.id,
                "Framework": r.req.framework,
                "Reference": r.req.ref,
                "Title": r.req.title,
                "Source type": SOURCE_CATEGORY.get(r.category, r.category),
                "Applicability": r.req.applicability_status,
                "Conclusion": STATUS_LABEL[r.status_class],
                "Gates": ", ".join(r.gates),
                "Evidence": r.evidence_sufficiency,
                "Verification": v.get("Verification status", ""),
            }
        )
    st.caption(f"{len(rows)} of {len(res.requirements)} requirements. Select a row for full traceability.")
    sel = ui.table(pd.DataFrame(rows), "reg_table", height=380)
    if sel:
        r = next(x for x in res.requirements if x.req.id == sel["ID"])
        v = ver_by.get(r.req.id, {})
        st.subheader(f"{r.req.id} — {r.req.ref}")
        records.summary("requirement", r.req.id)
        st.markdown(f"**{ui.esc(r.req.title)}** · {ui.esc(r.framework_title)}")
        a, b, c3 = st.columns(3)
        a.metric("Conclusion (after gates)", r.compliance_status)
        b.metric("Demonstrated score", "—" if r.compliance_score is None else f"{r.compliance_score:.2f}")
        c3.metric("Evidence sufficiency", r.evidence_sufficiency)
        st.markdown("**Summary (paraphrased, not legal text):** " + ui.esc(r.req.summary))
        fwraw = ds.frameworks[r.req.framework].raw
        st.markdown(
            f"**Applicability:** {ui.esc(r.req.applicability_status)} — {ui.esc(r.req.applicability_rationale)}"
        )
        if r.req.applicability_condition:
            st.caption("Condition: " + r.req.applicability_condition)
        st.caption(
            "Dates — published: {} · entry into force: {} · application: {}".format(
                fwraw.get("published", "—"),
                fwraw.get("entry_into_force", "—"),
                fwraw.get("application_date", "see status note"),
            )
        )
        if r.gates:
            st.error(
                "Gates triggered: "
                + ", ".join(r.gates)
                + f" — score-only status would have been '{r.baseline_status}'."
            )
        st.markdown("**Decision rationale:** " + ui.esc(r.rationale))
        st.markdown("**Mapped controls and evidence**")
        crow = []
        for cd in r.control_details:
            ca = res.controls[cd["id"]]
            crow.append(
                {
                    "Control": cd["id"],
                    "Name": cd["name"],
                    "Key": "Yes" if cd["key"] else "",
                    "V3 state": control_state(ca),
                    "Demonstrated score": cd["score"],
                    "Evidence": cd["evidence"],
                    "Evidence items": "; ".join(f"{e.evidence.id} ({e.status})" for e in ca.evidence),
                }
            )
        ui.table(pd.DataFrame(crow), "reg_ctl", select=False)
        if st.button("Open first mapped control in the control workspace"):
            ui.drill("Controls", {"control": r.control_details[0]["id"]})
        st.markdown("**Verification record**")
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        k: v.get(k, "")
                        for k in [
                            "Verification status",
                            "CELEX",
                            "OJ reference",
                            "Provision checked",
                            "Verbatim quote (official text)",
                            "Verified on (V3)",
                            "Source checked",
                            "Note",
                        ]
                    }
                ]
            ).T.rename(columns={0: ""}),
            width="stretch",
        )
        ints = [i for i in res.interpretations if r.req.id in i["Affects"]]
        if ints:
            st.warning("Interpretations relied on: " + "; ".join(f"{i['ID']} ({i['Status']})" for i in ints))

with tabs[1]:
    st.caption(
        "Number of requirements per framework served by each control; effectiveness is the engine's assessed rating."
    )
    ui.table(pd.DataFrame(res.coverage), "cov", select=False, height=500)

with tabs[2]:
    st.caption("Illustrative overlap: requirements sharing a theme and a control (Jaccard). Not an official crosswalk.")
    ov = pd.DataFrame(res.overlaps)
    fsel = st.multiselect("Frameworks", sorted(set(ov["Framework A"]) | set(ov["Framework B"])), key="ov_fw")
    if fsel:
        ov = ov[ov["Framework A"].isin(fsel) | ov["Framework B"].isin(fsel)]
    ui.table(ov, "ov", select=False, height=450)

with tabs[3]:
    rr = pd.DataFrame(res.reference_register)
    cnt = rr["Verification status"].value_counts()
    cols = st.columns(len(cnt))
    for i, (k2, v2) in enumerate(cnt.items()):
        cols[i].metric(k2, int(v2))
    st.caption(
        "V3 re-read every DORA, GDPR and AI Act provision on the Official Journal text (Publications Office Cellar) and anchored a quote. "
        "ISO/IEC 27001 remains 'licensed_text': no licensed copy was accessed, so no verification is claimed."
    )
    vs = st.multiselect("Status", list(cnt.index), key="vr_st")
    if vs:
        rr = rr[rr["Verification status"].isin(vs)]
    ui.table(rr, "vr", select=False, height=450)

with tabs[4]:
    ver = load_verification(p.root)
    st.markdown("**Official documents retrieved (hash-pinned)**")
    ui.table(pd.DataFrame(source_documents(ver)), "src", select=False)
    st.markdown("**Level 2 acts, amending acts and supplementary provisions checked**")
    ui.table(pd.DataFrame(level2_register(ver)), "l2", select=False)

with tabs[5]:
    st.caption(
        "Positions taken where the text leaves room for judgement. 'Unresolved' items are open for legal review — never presented as settled."
    )
    ui.table(pd.DataFrame(res.interpretations), "int", select=False)

with tabs[6]:
    ch = yaml.safe_load((p.root / "data" / "regulatory" / "regulatory_changes_v3.yaml").read_text(encoding="utf-8"))[
        "changes"
    ]
    st.caption(
        "Changes read on the official source (each row cites its verification record). 'applies_future' = enacted law with a later application date; "
        "no proposals are listed as law."
    )
    ui.table(pd.DataFrame(ch), "chg", select=False)
    st.markdown("**V2 → V3 verification status change**")
    rr = pd.DataFrame(res.reference_register)
    ui.table(
        rr.groupby(["V2 status", "Verification status"]).size().reset_index(name="References"), "v2v3", select=False
    )
ui.footer()
