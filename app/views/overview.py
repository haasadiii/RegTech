import streamlit as st

import ui

p = ui.platform()
res = p.snapshot().result
k = res.kpis()

ui.page_header(
    "Digital Risk & Compliance Intelligence",
    "Evidence-gated GRC assessment for a fictional Luxembourg fund management company. Every conclusion is traced "
    "to a requirement, a control test and the evidence behind it.",
)
st.html(
    '<div class="tag-row">'
    + "".join(f"<span>{t}</span>" for t in ["DORA", "GDPR", "EU AI Act", "CSSF", "NIST CSF 2.0", "ISO/IEC 27001"])
    + "</div>"
)
with st.container(border=True, key="disclaimer"):
    st.markdown(
        "Independent, AI-assisted portfolio project by **Hamid Asadi** (University of Luxembourg). All organisational data, "
        "evidence, incidents and vendors are **synthetic**. Not affiliated with any consulting firm or authority; not a "
        "certified product, audit or legal advice."
    )

c1, c2 = st.columns([3, 2])
with c1:
    st.subheader("The business problem")
    st.markdown(
        "A Luxembourg management company must show the CSSF that its ICT risk framework **works** — not only that policies exist. "
        "Typical spreadsheets average control scores, so a missing test, stale evidence or a failed key control disappears in the mean. "
        "This platform keeps the conclusion honest:\n"
        "- **Evidence gates**: no test → no credit; stale or missing evidence caps the conclusion; a failed key control means *not met*.\n"
        "- **Three residual-risk bases** (demonstrated / prudent / asserted) expose how much of the risk picture rests on untested assertions.\n"
        "- **Article-level traceability** to provisions re-read on the Official Journal text, with the source, quote and date recorded.\n"
        "- **Workflows with segregation of duties**: control tests, evidence review, remediation closure and risk acceptance are audited in a hash-chained log."
    )
with c2:
    st.subheader("Live headline (computed now)")
    a, b = st.columns(2)
    a.metric("Applicable requirements", k["requirements_applicable"])
    b.metric("Unable to conclude", k["requirements_unable"])
    a.metric("Key controls failed", k["controls_key_failed"])
    b.metric("Risks above appetite", f"{k['risks_above_appetite']} / {k['risks_total']}")
    a.metric(
        "Open P1 actions",
        sum(1 for x in res.actions if x.priority == "P1" and x.status not in ("Closed", "Risk accepted")),
    )
    b.metric("References verified (official text)", k["references_verified_official"])

st.subheader("Guided demonstration (≈ 5 minutes)")
steps = [
    (
        "1 · Executive dashboard",
        "See posture by framework, risks above appetite and drill into any indicator.",
        "Dashboard",
        {},
        "Open the dashboard",
    ),
    (
        "2 · A control failure",
        "CTL-IAM-03 (privileged access) is a key control that failed: watch the CRITICAL_CONTROL gate override averages.",
        "Controls",
        {"control": "CTL-IAM-03"},
        "Open CTL-IAM-03",
    ),
    (
        "3 · A risk scenario",
        "Run the ransomware template: inherent vs demonstrated / prudent / asserted vs hypothetical post-remediation.",
        "Risk",
        {"tab": "simulator", "template": "Ransomware"},
        "Open the simulator",
    ),
    (
        "4 · Remediation with approvals",
        "Follow RA-008: closure is blocked until accepted evidence, an independent retest and an approver exist.",
        "Remediation",
        {"action": "RA-008"},
        "Open RA-008",
    ),
    (
        "5 · Reports",
        "Download the Excel workbook, the interactive HTML report and PDF summaries generated from the same engine.",
        "Reports",
        {},
        "Open reports",
    ),
]
with st.container(key="guide_grid"):
    for i, (t, d, page, f, cta) in enumerate(steps):
        with st.container(border=True, key=f"guide_{i}"):
            st.markdown(f"**{t}**")
            st.caption(d)
            if st.button(cta, key=f"guide{i}", type="tertiary"):
                ui.drill(page, f)

st.subheader("Architecture")
# Diagram colours follow the active light / dark theme so the chart never shows as a white box in dark mode.
_ink, _line = ("#d9e3ed", "#6f8aa6") if ui.mode() == "dark" else ("#17212b", "#8193a6")
_graph_style = (
    f'bgcolor="transparent"; node [shape=box, style="rounded", color="{_line}", fontcolor="{_ink}", '
    f'fontname="IBM Plex Sans, Helvetica, sans-serif", fontsize=11, margin="0.18,0.08"]; '
    f'edge [color="{_line}", arrowsize=0.7];'
)
st.graphviz_chart(
    """
digraph G { rankdir=LR; GRAPH_STYLE
 data [label="YAML datasets\\n(regulatory, controls,\\nevidence, risks, TPRM,\\nV3 registers)"];
 cfg [label="config/methodology.yaml\\n(all scoring parameters)"];
 engine [label="V2 assessment engine\\n(gates, risk, remediation,\\nTPRM) — unchanged logic", style="rounded,bold"];
 ws [label="V3 workspace (SQLite)\\nmigrations · hash-chained\\naudit log · evidence store"];
 svc [label="V3 service layer\\n(pydantic validation,\\nworkflow rules, SoD)"];
 dom [label="Domain modules\\nDORA · scenarios ·\\nvendors · AI Act · KPIs"];
 ui [label="Streamlit UI"]; api [label="FastAPI (OpenAPI)"];
 out [label="Outputs: SQLite DB, 11 SQL,\\nExcel (recalc-checked),\\nHTML, PDF, CSV"];
 data -> svc; cfg -> engine; ws -> svc; svc -> engine; engine -> dom; svc -> dom; dom -> ui; dom -> api; engine -> out; }
""".replace("GRAPH_STYLE", _graph_style)
)

st.subheader("Transparent limitations")
st.markdown(
    "- Synthetic organisation and data; scores are **ordinal expert judgements**, not calibrated probabilities or loss estimates.\n"
    "- ISO/IEC 27001 references are **not verified** (licensed text not accessed); CSSF circular PDFs were identified on cssf.lu but not re-read paragraph by paragraph.\n"
    "- DORA incident reports and the Register of Information export are **illustrative** — not validated against the ESA taxonomy and never submitted.\n"
    "- Role switching is a **demonstration feature**, not authentication. AI Act classification is a rule-based screening aid, not a legal determination.\n"
    "- Full list: `KNOWN_LIMITATIONS.md`."
)
ui.footer()
