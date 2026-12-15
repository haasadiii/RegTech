import io
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

import ui
from regtech.v3 import reports as R
from regtech.v3.dora import roi_csv_zip

p = ui.platform()
ui.consume_drill("Reports")
ui.page_header(
    "Reports & downloads",
    "Every document is generated on demand from the current engine state (assessment date "
    f"{p.svc.assessment_date}, workspace revision {p.svc.ws.revision()}), so it always matches the screens.",
)
st.caption(R.NOTICE)


@st.cache_data(show_spinner=False, max_entries=8)
def _build(kind: str, revision: int, ad: str):
    pf = ui.platform()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        if kind == "xlsx":
            path = R.write_workbook(pf, td / "RegTech_V3_Assessment.xlsx")
            return path.read_bytes()
        if kind == "db":
            path = R.write_database(pf, td / "regtech_drci_v3.db")
            checks = R.reconcile_sql(pf, path)
            return path.read_bytes(), checks
        if kind == "pdf":
            return R.write_pdf_reports(pf, td)["executive"].read_bytes()
        if kind == "html":
            return R.interactive_html(pf).encode("utf-8")
        if kind == "pack":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for name, md in R.report_pack(pf).items():
                    z.writestr(f"{name}.md", md)
                    R.markdown_to_pdf(md, td / f"{name}.pdf", name.split("_", 1)[1].replace("_", " "))
                    z.write(td / f"{name}.pdf", f"{name}.pdf")
            return buf.getvalue()
    return None


rev, ad = p.svc.ws.revision(), str(p.svc.assessment_date)
c1, c2, c3 = st.columns(3)
with c1:
    with st.container(border=True):
        st.markdown("**Excel assessment workbook**")
        st.caption(
            "The 29 V2 working-paper sheets (formula-driven, with Reconciliation) plus V3 sheets and a 'V3 Reconciliation' sheet."
        )
        if st.button("Generate workbook", key="g_xlsx"):
            st.session_state["xlsx"] = _build("xlsx", rev, ad)
        if st.session_state.get("xlsx"):
            st.download_button(
                "Download RegTech_V3_Assessment.xlsx",
                st.session_state["xlsx"],
                "RegTech_V3_Assessment.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            if st.button("Recalculate with LibreOffice and reconcile", key="v_xlsx"):
                with tempfile.TemporaryDirectory() as td:
                    f = Path(td) / "wb.xlsx"
                    f.write_bytes(st.session_state["xlsx"])
                    with st.spinner("Recalculating (headless LibreOffice)…"):
                        v = R.verify_workbook(f)
                if v["status"] == "skipped":
                    st.warning(v["reason"])
                else:
                    (st.success if v["status"] == "pass" else st.error)(
                        f"{v['sheets']} sheets · {v['error_count']} formula errors · V2: {v['Reconciliation']['overall']} · V3: {v['V3 Reconciliation']['overall']} "
                        f"({v['engine']})"
                    )
                    ui.table(pd.DataFrame(v["V3 Reconciliation"]["checks"]), "xl_checks", select=False)
with c2:
    with st.container(border=True):
        st.markdown("**Standalone interactive HTML dashboard**")
        st.caption(
            "One self-contained file (no network, strict Content-Security-Policy): KPIs, posture, heat maps, searchable/sortable tables."
        )
        st.download_button(
            "Download RegTech_V3_Interactive_Dashboard.html",
            _build("html", rev, ad),
            "RegTech_V3_Interactive_Dashboard.html",
            "text/html",
        )
    with st.container(border=True):
        st.markdown("**Executive risk report (PDF)**")
        st.download_button(
            "Download RegTech_V3_Executive_Report.pdf",
            _build("pdf", rev, ad),
            "RegTech_V3_Executive_Report.pdf",
            "application/pdf",
        )
with c3:
    with st.container(border=True):
        st.markdown("**Report pack (Markdown + PDF)**")
        st.caption(
            "Board dashboard · regulatory gap assessment · control testing · evidence sufficiency · ICT risk register · vendor risk · "
            "AI governance · remediation · DORA resilience."
        )
        if st.button("Generate report pack", key="g_pack"):
            st.session_state["pack"] = _build("pack", rev, ad)
        if st.session_state.get("pack"):
            st.download_button(
                "Download RegTech_V3_Report_Pack.zip",
                st.session_state["pack"],
                "RegTech_V3_Report_Pack.zip",
                "application/zip",
            )
    with st.container(border=True):
        st.markdown("**SQLite database + SQL reconciliation**")
        if st.button("Build database", key="g_db"):
            st.session_state["db"] = _build("db", rev, ad)
        if st.session_state.get("db"):
            data, checks = st.session_state["db"]
            st.download_button("Download regtech_drci_v3.db", data, "regtech_drci_v3.db", "application/vnd.sqlite3")
            ok = all(c["Pass"] for c in checks)
            (st.success if ok else st.error)(f"SQL vs Python reconciliation: {'all checks pass' if ok else 'FAILURES'}")
            ui.table(pd.DataFrame(checks), "sql_checks", select=False)

st.subheader("Other exports")
a, b = st.columns(2)
a.download_button(
    "Illustrative DORA Register of Information extract (CSV zip)",
    roi_csv_zip(p.snapshot().result.dataset),
    "RegTech_V3_RoI_illustrative.zip",
    "application/zip",
)
b.caption("Vendor assessment reports: Third-party risk → Vendor assessment. Audit log export: Audit trail & admin.")
docs = sorted((p.root / "docs" / "deliverables").glob("*.pdf")) if (p.root / "docs" / "deliverables").exists() else []
if docs:
    st.subheader("Portfolio documents")
    for f in docs:
        st.download_button(f"Download {f.name}", f.read_bytes(), f.name, "application/pdf", key=f"doc_{f.name}")
ui.footer()
