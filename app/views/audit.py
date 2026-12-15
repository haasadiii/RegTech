import json
from datetime import timedelta

import pandas as pd
import streamlit as st

import ui
from regtech.v3.demo import seed_demo

p = ui.platform()
ui.consume_drill("Audit trail")
ui.page_header(
    "Audit trail & administration",
    "Append-only, hash-chained event log (SHA-256 over the previous hash and the canonical event). "
    "Tampering with any stored event breaks the chain from that point.",
)
st.info(ui.ROLE_NOTICE)
chk = p.svc.ws.verify_audit_chain()
c = st.columns(3)
c[0].metric("Audit events", chk["events"])
c[1].metric("Chain integrity", "Intact" if chk["ok"] else f"BROKEN at #{chk['first_broken_seq']}")
c[2].metric("Chain head", (chk.get("head") or "—")[:16] + "…")
if not chk["ok"]:
    st.error(f"Audit chain verification failed: {chk['reason']}")
rows = p.svc.ws.rows("audit_log", order="seq DESC")
q = st.text_input("Filter events", key="au_q", placeholder="actor, action, entity")
df = pd.DataFrame(rows)
if not df.empty and q:
    df = df[
        df.apply(
            lambda r: q.lower() in f"{r['actor']} {r['action']} {r['entity_type']} {r['entity_id']}".lower(), axis=1
        )
    ]
ui.table(df, "au_tbl", select=False, height=380)
if rows:
    st.download_button(
        "Export audit log (JSON lines)",
        "\n".join(json.dumps(r, ensure_ascii=False) for r in reversed(rows)).encode("utf-8"),
        file_name="RegTech_V3_audit_log.jsonl",
        mime="application/json",
    )

st.divider()
st.subheader("Administration")
a, b, c2 = st.columns(3)
with a:
    st.markdown("**Assessment date**")
    st.caption(f"Assessment of record: {p.svc.as_of}. Rolling forward ages evidence and tests (no back-dating).")
    nd = st.date_input(
        "New assessment date",
        value=p.svc.assessment_date,
        min_value=p.svc.as_of,
        max_value=p.svc.as_of + timedelta(days=730),
    )
    if ui.role_gate(("Administrator",)) and st.button("Set assessment date"):
        if ui.run_action(lambda: p.svc.set_assessment_date(nd, ui.actor(), ui.role()), f"Assessment date set to {nd}."):
            st.rerun()
with b:
    st.markdown("**Guided demo data**")
    st.caption(
        "Replays a complete, rule-compliant remediation workflow for RA-008 / CTL-IAM-03 through the normal service calls "
        "(all synthetic). Requires an empty workspace."
    )
    if ui.role_gate(("Administrator",)) and st.button("Load demo workflow"):
        try:
            for line in seed_demo(p.svc):
                st.success(line)
        except ValueError as e:
            st.error(str(e))
with c2:
    st.markdown("**Clean reset**")
    st.caption(
        "Deletes the workspace database and stored evidence files, returning to the V2 assessment of record. The reset itself is audited "
        "in the new log."
    )
    confirm = st.text_input("Type RESET to confirm", max_chars=5)
    if ui.role_gate(("Administrator",)) and st.button("Reset workspace", type="primary", disabled=confirm != "RESET"):
        p.svc.reset_workspace(ui.actor())
        st.success("Workspace reset.")
        st.rerun()
st.caption(
    f"Workspace DB: {'per-session (public demo mode)' if p.svc.settings.workspace_mode == 'per_session' else 'shared local file'} · "
    f"upload limit {p.svc.settings.max_upload_bytes // 1024 // 1024} MB · offline mode {'on' if p.svc.settings.offline else 'off'}"
)
ui.footer()
