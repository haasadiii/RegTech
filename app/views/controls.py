from datetime import date

import pandas as pd
import streamlit as st
from pydantic import ValidationError

import records
import ui
from regtech.v3.schemas import ControlTestInput, ReviewDecision
from regtech.v3.service import control_decision_trace, control_state

p = ui.platform()
flt = ui.consume_drill("Controls")
ui.page_header(
    "Control assessment workspace",
    "Design, operating effectiveness, maturity and evidence per control — with the full "
    "decision trace. Enter synthetic test results; approved tests re-run the engine.",
)
preview = st.toggle(
    "Preview with draft (unreviewed) tests",
    key="ctl_preview",
    help="Drafts never change the official result; this preview shows what would change if they were approved.",
)
snap = p.snapshot(include_drafts=preview)
res, ds = snap.result, snap.result.dataset
if preview:
    st.warning("PREVIEW — includes unreviewed draft tests. Not the official assessment.")

STATES = ["Effective", "Partially effective", "Ineffective", "Not tested", "Insufficient evidence"]
c = st.columns([3, 3, 2])
q = c[0].text_input("Search", value=flt.get("control", ""), key="ctl_q", placeholder="ID, name, owner")
stt = c[1].multiselect(
    "V3 state", STATES, default=[flt["state"]] if flt.get("state") in STATES else [], key="ctl_state"
)
dom = c[2].selectbox("Domain", ["All"] + sorted({x.control.domain for x in res.controls.values()}), key="ctl_dom")
with st.container(horizontal=True, gap="large"):
    keyonly = st.toggle("Key controls only", value=bool(flt.get("key_failed")), key="ctl_key")
    failed = st.toggle("Failed key controls only", value=bool(flt.get("key_failed")), key="ctl_failed")
suff = flt.get("sufficiency")

rows = []
for cid, ca in res.controls.items():
    cc = ca.control
    s = control_state(ca)
    if q and q.lower() not in f"{cid} {cc.name} {cc.owner}".lower():
        continue
    if stt and s not in stt:
        continue
    if dom != "All" and cc.domain != dom:
        continue
    if keyonly and not ca.key_control:
        continue
    if failed and not ca.key_control_failed:
        continue
    if suff == "insufficient" and ca.evidence_sufficient:
        continue
    rows.append(
        {
            "Control": cid,
            "Name": cc.name,
            "Domain": cc.domain,
            "Key": "Yes" if ca.key_control else "",
            "Owner": cc.owner,
            "Frequency": cc.frequency,
            "Implementation": cc.implementation_status,
            "Design": cc.design_effectiveness,
            "Operating": cc.operating_effectiveness,
            "Last test": cc.last_test_date.isoformat() if cc.last_test_date else "—",
            "V3 state": s,
            "Maturity": ca.maturity_level,
            "Evidence": ca.evidence_sufficiency,
            "Demonstrated score": round(ca.scores["demonstrated"], 2),
        }
    )
if suff == "insufficient":
    st.info("Filtered from the dashboard: controls whose evidence is insufficient.")
st.caption(f"{len(rows)} of {len(res.controls)} controls. Select a row for the decision trace, history and test entry.")
df = pd.DataFrame(rows)
sel = ui.table(df, "ctl_table", height=360)
if sel is None and len(rows) == 1:
    sel = rows[0]

if sel:
    cid = sel["Control"]
    ca = res.controls[cid]
    cc = ca.control
    st.subheader(f"{cid} — {cc.name}")
    records.summary("control", cid)
    m = st.columns(5)
    m[0].metric("V3 state", control_state(ca))
    m[1].metric("Key control", "Yes" if ca.key_control else "No")
    m[2].metric("Maturity", f"{ca.maturity_level} {ca.maturity_label}")
    m[3].metric("Evidence", ca.evidence_sufficiency)
    m[4].metric("Score (dem./asserted)", f"{ca.scores['demonstrated']:.2f} / {ca.scores['asserted']:.2f}")
    if ca.key_control_failed:
        st.error(
            "Key control FAILED → CRITICAL_CONTROL gate: every mapped requirement is concluded 'Not met', regardless of other scores."
        )
    t1, t2, t3, t4 = st.tabs(
        ["Decision trace", "Test procedure & history", "Evidence & mappings", "Enter / review a test"]
    )
    with t1:
        for i, step in enumerate(control_decision_trace(ca, ds.methodology), 1):
            st.text(f"{i:>2}. {step}")
    with t2:
        st.markdown("**Description:** " + ui.esc(cc.description))
        st.markdown("**Test procedure (baseline):** " + ui.esc(cc.test_procedure))
        st.markdown("**Baseline test note:** " + ui.esc(cc.test_result_note))
        hist = [
            {
                "Source": "V2 synthetic baseline",
                "Test date": cc.last_test_date.isoformat() if cc.last_test_date else "—",
                "Operating": p.svc.base_dataset.controls[cid].operating_effectiveness,
                "Sample": "",
                "Exceptions": "",
                "Tester": "",
                "Status": "Baseline",
                "Reviewer": "",
            }
        ]
        for t in p.svc.control_tests(cid):
            hist.append(
                {
                    "Source": f"V3 test #{t['id']}",
                    "Test date": t["test_date"],
                    "Operating": t["operating_effectiveness"],
                    "Sample": f"{t['sample_size']} of {t['population']} ({t['sampling_method']})",
                    "Exceptions": t["exceptions"],
                    "Tester": t["tester"],
                    "Status": t["status"],
                    "Reviewer": t.get("reviewer") or "",
                }
            )
        st.markdown("**Assessment history**")
        ui.table(pd.DataFrame(hist), "ctl_hist", select=False)
        applied = [a for a in snap.applied.get("control_tests", []) if a["control_id"] == cid]
        if applied:
            st.caption(f"Engine currently uses V3 test #{applied[0]['test_id']} ({applied[0]['status']}).")
    with t3:
        ev = [
            {
                "Evidence": e.evidence.id,
                "Title": e.evidence.title,
                "Type": e.evidence.evidence_type,
                "Date": e.evidence.date.isoformat() if e.evidence.date else "",
                "Status": e.status,
                "Age (months)": e.age_months,
                "Validity (months)": e.validity_months,
            }
            for e in ca.evidence
        ]
        ui.table(pd.DataFrame(ev), "ctl_ev", select=False)
        reqs = [
            {
                "Requirement": r.req.id,
                "Reference": r.req.ref,
                "Conclusion": r.compliance_status,
                "Gates": ", ".join(r.gates),
            }
            for r in res.requirements
            if cid in r.req.controls
        ]
        st.markdown(f"**Requirements served ({len(reqs)})**")
        ui.table(pd.DataFrame(reqs), "ctl_req", select=False)
        risks = [
            {"Risk": ra.risk.id, "Title": ra.risk.title, "Residual": ra.residual_score, "Status": ra.appetite_status}
            for ra in res.risks
            if any(l.control_id == cid for l in ra.risk.controls)
        ]
        st.markdown(f"**Risks mitigated ({len(risks)})**")
        ui.table(pd.DataFrame(risks), "ctl_risk", select=False)
        if st.button("Open this control's evidence in the evidence register"):
            ui.drill("Evidence", {"control": cid})
    with t4:
        st.caption(
            "All entries must be synthetic. A test stays 'Draft' until an independent reviewer approves it; only approved tests "
            "change the official result. Inquiry alone can never conclude effective operation."
        )
        if ui.role_gate(("Assessor", "Administrator")):
            with st.form("ctl_test_form", clear_on_submit=False):
                a, b, c2 = st.columns(3)
                td = a.date_input(
                    "Test date",
                    value=p.svc.assessment_date,
                    min_value=date(2020, 1, 1),
                    max_value=p.svc.assessment_date,
                )
                impl = b.selectbox(
                    "Implementation", ["Implemented", "Partially implemented", "Planned", "Not implemented"]
                )
                des = c2.selectbox("Design effectiveness", ["Effective", "Partially effective", "Ineffective"])
                op = a.selectbox(
                    "Operating effectiveness", ["Effective", "Effective with exceptions", "Ineffective", "Not tested"]
                )
                meth = b.selectbox(
                    "Sampling method",
                    [
                        "Random",
                        "Haphazard",
                        "Judgemental / risk-based",
                        "Full population",
                        "Inquiry and inspection only",
                        "Not applicable (no sample)",
                    ],
                )
                key = c2.selectbox("Key control designation", ["Unchanged", "Key control", "Not key"])
                pop = a.number_input("Population", min_value=0, max_value=10_000_000, value=25)
                smp = b.number_input("Sample size", min_value=0, max_value=100_000, value=10)
                exc = c2.number_input("Exceptions found", min_value=0, max_value=100_000, value=0)
                proc = st.text_area("Test procedure performed", value=cc.test_procedure[:600], max_chars=2000)
                exd = st.text_area("Exception detail", max_chars=2000)
                note = st.text_area("Conclusion note", max_chars=2000)
                submitted = st.form_submit_button("Submit test as Draft")
            if submitted:
                try:
                    inp = ControlTestInput(
                        control_id=cid,
                        test_date=td,
                        implementation_status=impl,
                        design_effectiveness=des,
                        operating_effectiveness=op,
                        procedure=proc,
                        population=int(pop),
                        sample_size=int(smp),
                        sampling_method=meth,
                        exceptions=int(exc),
                        exception_detail=exd,
                        conclusion_note=note,
                        tester=ui.actor(),
                        key_control=None if key == "Unchanged" else key == "Key control",
                    )
                except ValidationError as e:
                    st.error("Input rejected: " + "; ".join(x["msg"].replace("Value error, ", "") for x in e.errors()))
                else:
                    if ui.run_action(
                        lambda: p.svc.submit_control_test(inp, ui.role()), "Draft test recorded and audited."
                    ):
                        st.rerun()
        drafts = [t for t in p.svc.control_tests(cid) if t["status"] == "Draft"]
        if drafts:
            st.markdown("**Review queue for this control**")
            ui.table(
                pd.DataFrame(drafts)[
                    ["id", "test_date", "operating_effectiveness", "sample_size", "exceptions", "tester"]
                ],
                "ctl_q_t",
                select=False,
            )
            if ui.role_gate(("Reviewer", "Administrator")):
                with st.form("ctl_review"):
                    tid = st.selectbox("Test", [t["id"] for t in drafts])
                    dec = st.radio("Decision", ["Approve", "Reject"], horizontal=True)
                    com = st.text_area("Reviewer comment (required to reject)", max_chars=1000)
                    go = st.form_submit_button("Record review decision")
                if go:
                    try:
                        d = ReviewDecision(decision=dec, reviewer=ui.actor(), comment=com)
                    except ValidationError as e:
                        st.error(
                            "Input rejected: " + "; ".join(x["msg"].replace("Value error, ", "") for x in e.errors())
                        )
                    else:
                        if ui.run_action(
                            lambda: p.svc.review_control_test(int(tid), d, ui.role()),
                            f"Test #{tid}: {dec}d. Engine re-run.",
                        ):
                            st.rerun()

st.divider()
st.subheader("All draft tests awaiting review")
alld = [t for t in p.svc.control_tests() if t["status"] == "Draft"]
ui.table(
    pd.DataFrame(alld)[["id", "control_id", "test_date", "operating_effectiveness", "tester", "created_at"]]
    if alld
    else pd.DataFrame(),
    "ctl_all_drafts",
    select=False,
)
ui.footer()
