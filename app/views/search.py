import pandas as pd
import streamlit as st

import ui

p = ui.platform()
res = p.snapshot().result
q = (st.session_state.get("global_search") or "").strip()
ui.page_header("Search results", f"Query: “{q}”" if q else "Type in the search box at the top of any page.")
if q:
    ql = q.lower()
    hits = []
    for r in res.requirements:
        if ql in f"{r.req.id} {r.req.ref} {r.req.title} {r.req.summary}".lower():
            hits.append(
                {"Type": "Requirement", "ID": r.req.id, "Title": f"{r.req.ref} — {r.req.title}", "Page": "Regulatory"}
            )
    for cid, ca in res.controls.items():
        if ql in f"{cid} {ca.control.name} {ca.control.owner} {ca.control.description}".lower():
            hits.append({"Type": "Control", "ID": cid, "Title": ca.control.name, "Page": "Controls"})
    for ra in res.risks:
        if ql in f"{ra.risk.id} {ra.risk.title} {ra.risk.cause} {ra.risk.event}".lower():
            hits.append({"Type": "Risk", "ID": ra.risk.id, "Title": ra.risk.title, "Page": "Risk"})
    for e in p.svc.evidence_register():
        if ql in f"{e['Evidence ID']} {e['Title']} {e['Control ID']}".lower():
            hits.append({"Type": "Evidence", "ID": e["Evidence ID"], "Title": e["Title"], "Page": "Evidence"})
    for a in res.actions:
        if ql in f"{a.id} {a.title} {a.control_id} {a.owner}".lower():
            hits.append({"Type": "Remediation action", "ID": a.id, "Title": a.title, "Page": "Remediation"})
    for t in res.dataset.third_parties:
        if ql in f"{t['id']} {t['name']} {' '.join(t['services'])}".lower():
            hits.append({"Type": "Third party", "ID": t["id"], "Title": t["name"], "Page": "Third parties"})
    for s in p.ai.data()["systems"]:
        if ql in f"{s['id']} {s['name']} {s['purpose']}".lower():
            hits.append({"Type": "AI system", "ID": s["id"], "Title": s["name"], "Page": "AI governance"})
    for i in p.incidents.all():
        if ql in f"{i['id']} {i['title']}".lower():
            hits.append({"Type": "ICT incident", "ID": i["id"], "Title": i["title"], "Page": "DORA"})
    st.caption(f"{len(hits)} result(s). Select a row and open it.")
    sel = ui.table(pd.DataFrame(hits), "search_tbl", height=420)
    if sel and st.button(f"Open {sel['ID']} in {sel['Page']}"):
        key = {"Controls": "control", "Remediation": "action", "Evidence": "control"}.get(sel["Page"])
        flt = {key: sel["ID"]} if key else {}
        if sel["Page"] == "Regulatory":
            st.session_state["reg_q"] = sel["ID"]
        if sel["Page"] == "Risk":
            st.session_state["rk_q"] = sel["ID"]
        ui.drill(sel["Page"], flt)
ui.footer()
