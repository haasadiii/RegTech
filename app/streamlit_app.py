"""RegTech DRCI V3 — Streamlit entry point.  Run:  streamlit run app/streamlit_app.py"""

from __future__ import annotations

import sys
from pathlib import Path

# Make the `regtech` package importable when the app is started directly, for example by
# `streamlit run app/streamlit_app.py` on Streamlit Community Cloud, without PYTHONPATH=src.
_SRC = Path(__file__).resolve().parents[1] / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import streamlit as st  # noqa: E402

st.set_page_config(
    page_title="RegTech DRCI V3 — Digital Risk & Compliance Intelligence",
    page_icon=":material/verified_user:",
    layout="wide",
    initial_sidebar_state="auto",  # open on desktop, collapsed on phones
)

import ui  # noqa: E402  (after set_page_config)

st.session_state.setdefault("role", "Assessor")
st.session_state.setdefault("actor", "Demo Assessor")

nav = st.navigation(
    {
        "Start": [
            st.Page(ui.PAGES["Overview"], title="Overview & guided demo", icon=":material/explore:", default=True),
            st.Page(ui.PAGES["Dashboard"], title="Executive dashboard", icon=":material/monitoring:"),
        ],
        "Assess": [
            st.Page(ui.PAGES["Regulatory"], title="Regulatory intelligence", icon=":material/gavel:"),
            st.Page(ui.PAGES["Controls"], title="Control assessment", icon=":material/fact_check:"),
            st.Page(ui.PAGES["Evidence"], title="Evidence register", icon=":material/folder_open:"),
            st.Page(ui.PAGES["Risk"], title="ICT risk & scenarios", icon=":material/crisis_alert:"),
        ],
        "Domains": [
            st.Page(ui.PAGES["DORA"], title="DORA resilience", icon=":material/shield:"),
            st.Page(ui.PAGES["Third parties"], title="Third-party risk", icon=":material/handshake:"),
            st.Page(ui.PAGES["AI governance"], title="AI governance", icon=":material/smart_toy:"),
        ],
        "Act & report": [
            st.Page(ui.PAGES["Remediation"], title="Remediation", icon=":material/build:"),
            st.Page(ui.PAGES["Reports"], title="Reports & downloads", icon=":material/description:"),
            st.Page(ui.PAGES["Audit trail"], title="Audit trail & admin", icon=":material/history:"),
            st.Page(ui.PAGES["Search"], title="Search results", icon=":material/search:"),
        ],
    },
    expanded=True,  # show every page; do not hide the last ones behind "View more"
)
p = ui.platform()
ui.sidebar(p)
nav.run()
