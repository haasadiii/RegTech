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
    initial_sidebar_state="collapsed",  # navigation is at the top; on phones it opens from the menu
)

import records  # noqa: E402
import ui  # noqa: E402  (after set_page_config)

st.session_state.setdefault("role", "Assessor")
st.session_state.setdefault("actor", "Demo Assessor")

# Top navigation (concept B, decision D-01). "Today" is the default landing page (decision D-04).
nav = st.navigation(
    {
        "": [
            st.Page(ui.PAGES["Today"], title="Today", icon=":material/today:", default=True),
            st.Page(ui.PAGES["Dashboard"], title="Dashboard", icon=":material/monitoring:"),
        ],
        "Assurance": [
            st.Page(ui.PAGES["Regulatory"], title="Requirements", icon=":material/gavel:"),
            st.Page(ui.PAGES["Controls"], title="Controls", icon=":material/fact_check:"),
            st.Page(ui.PAGES["Evidence"], title="Evidence", icon=":material/folder_open:"),
            st.Page(ui.PAGES["Risk"], title="Risks & scenarios", icon=":material/crisis_alert:"),
        ],
        "Domains": [
            st.Page(ui.PAGES["DORA"], title="DORA resilience", icon=":material/shield:"),
            st.Page(ui.PAGES["Third parties"], title="Third parties", icon=":material/handshake:"),
            st.Page(ui.PAGES["AI governance"], title="AI governance", icon=":material/smart_toy:"),
        ],
        "Act": [
            st.Page(ui.PAGES["Remediation"], title="Remediation", icon=":material/build:"),
            st.Page(ui.PAGES["Reports"], title="Reports", icon=":material/description:"),
            st.Page(ui.PAGES["Audit trail"], title="Audit trail", icon=":material/history:"),
        ],
        "More": [
            st.Page(ui.PAGES["Overview"], title="About this project", icon=":material/info:"),
            st.Page(ui.PAGES["Search"], title="Search results", icon=":material/search:"),
        ],
    },
    position="top",
)
p = ui.platform()
ui.chrome(p)
records.handle_deeplink()
nav.run()
