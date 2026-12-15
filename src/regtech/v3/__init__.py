"""RegTech V3 Professional: application layers around the V2 assessment engine.

The V2 engine (regtech.controls, mapping, risk, remediation, tprm) remains the
single source of assessment logic. V3 adds persistence (workspace), an audit
trail, an evidence store, a service layer, domain workspaces (DORA, TPRM, AI
governance, scenarios), an API and a Streamlit UI.
"""

V3_VERSION = "3.0.0"
