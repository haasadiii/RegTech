from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import ValidationError

import records
import ui
from regtech.v3.schemas import EvidenceMetadata, ReviewDecision

p = ui.platform()
flt = ui.consume_drill("Evidence")
ui.page_header(
    "Evidence register & audit trail",
    "Metadata, validity and expiry monitoring, control/requirement mappings, "
    "SHA-256 integrity, versions and independent review. All demonstration evidence is synthetic.",
)
SAMPLES = p.root / "data" / "synthetic" / "v3" / "sample_evidence"

mon = st.date_input(
    "Expiry monitoring date",
    value=p.svc.assessment_date,
    key="ev_mon",
    help="Expiry is recomputed for this date; the official conclusions use the assessment date.",
)
reg = pd.DataFrame(p.svc.evidence_register(monitoring_date=mon))
c = st.columns([2, 1, 1, 1])
q = c[0].text_input("Search", value=flt.get("control", ""), key="ev_q", placeholder="evidence ID, control, title")
src = c[1].multiselect("Source", sorted(reg["Source"].unique()), key="ev_src")
stt = c[2].multiselect("Engine status", sorted(reg["Engine status (as of assessment)"].unique()), key="ev_stt")
exp = c[3].selectbox(
    "Expiry",
    ["All", "Expired", "Expiring ≤ 90 days", "Expired or ≤ 90 days"],
    index=3 if flt.get("expiry") == "expired_or_soon" else 0,
    key="ev_exp",
)
view = reg.copy()
if q:
    m = view.apply(lambda r: q.lower() in f"{r['Evidence ID']} {r['Control ID']} {r['Title']}".lower(), axis=1)
    view = view[m]
if src:
    view = view[view["Source"].isin(src)]
if stt:
    view = view[view["Engine status (as of assessment)"].isin(stt)]
d2e = view["Days to expiry (monitoring date)"]
if exp == "Expired":
    view = view[d2e.notna() & (d2e < 0)]
elif exp == "Expiring ≤ 90 days":
    view = view[d2e.notna() & (d2e >= 0) & (d2e <= 90)]
elif exp == "Expired or ≤ 90 days":
    view = view[d2e.notna() & (d2e <= 90)]

a, b = st.columns([3, 2])
with a:
    st.caption(f"{len(view)} of {len(reg)} evidence records.")
    sel = ui.table(view, "ev_table", height=380)
with b:
    used = reg[reg["Days to expiry (monitoring date)"].notna()]
    bins = pd.cut(
        used["Days to expiry (monitoring date)"],
        [-10_000, -1, 90, 180, 10_000],
        labels=["Expired", "≤ 90 days", "91–180 days", "> 180 days"],
    )
    cnt = bins.value_counts().reindex(["Expired", "≤ 90 days", "91–180 days", "> 180 days"]).fillna(0)
    fig = go.Figure(
        go.Bar(
            x=list(cnt.index),
            y=list(cnt.values),
            marker_color=[ui.STATUS["critical"], ui.STATUS["warning"], ui.STATUS["neutral"], ui.STATUS["good"]],
            text=[int(v) for v in cnt.values],
            textposition="outside",
            hovertemplate="%{x}: %{y}<extra></extra>",
        )
    )
    fig.update_layout(title=f"Validity at {mon}", yaxis_title="Evidence items", showlegend=False)
    st.plotly_chart(ui.style_fig(fig, 340), width="stretch", theme="streamlit")
    st.caption("Validity = control frequency window (V2 methodology). Labels carry the meaning; colour is secondary.")

if sel:
    st.subheader(f"{sel['Evidence ID']} — {sel['Title']}")
    records.summary("evidence", sel["Evidence ID"])
    st.dataframe(pd.DataFrame([sel]).T.rename(columns={0: ""}), width="stretch")
    vers = p.svc.evidence_versions(sel["Evidence ID"])
    if vers:
        st.markdown("**Versions (SHA-256 integrity)**")
        ui.table(
            pd.DataFrame(vers)[
                ["version", "original_filename", "detected_type", "size_bytes", "sha256", "uploaded_by", "uploaded_at"]
            ],
            "ev_vers",
            select=False,
        )
        item = next((e for e in p.svc.workspace_evidence() if e["id"] == sel["Evidence ID"]), None)
        if item:
            st.markdown("**Review**")
            st.text(
                f"Status: {item['review_status']} · reviewer: {item.get('reviewer') or '—'} · comment: {item.get('review_comment') or '—'}"
            )
            latest = max(vers, key=lambda v: v["version"])
            if p.svc.store.verify(latest["stored_name"], latest["sha256"]):
                st.download_button(
                    f"Download v{latest['version']} (hash verified)",
                    p.svc.store.read(latest["stored_name"]),
                    file_name=latest["original_filename"],
                    mime="application/octet-stream",
                )
            else:  # integrity failure is shown, never hidden
                st.error(
                    "Integrity check FAILED: the stored file is missing or its SHA-256 no longer matches the register."
                )
            r1, r2 = st.columns(2)
            with r1:
                if item["review_status"] == "Pending review" and ui.role_gate(("Reviewer", "Administrator")):
                    with st.form("ev_review"):
                        dec = st.radio("Decision", ["Approve", "Reject"], horizontal=True)
                        com = st.text_area("Reviewer comment (required to reject)", max_chars=1000)
                        go_ = st.form_submit_button("Record review")
                    if go_:
                        try:
                            d = ReviewDecision(decision=dec, reviewer=ui.actor(), comment=com)
                        except ValidationError as e:
                            st.error(
                                "Input rejected: "
                                + "; ".join(x["msg"].replace("Value error, ", "") for x in e.errors())
                            )
                        else:
                            if ui.run_action(
                                lambda: p.svc.review_evidence(item["id"], d, ui.role()),
                                "Review recorded; engine re-run.",
                            ):
                                st.rerun()
            with r2:
                if ui.role() in ("Assessor", "Administrator"):
                    up = st.file_uploader(
                        "Upload a new version (resets review to Pending)",
                        key="ev_newver",
                        type=["pdf", "png", "jpg", "jpeg", "txt", "csv", "md", "json", "xlsx", "docx"],
                    )
                    if up is not None and st.button("Add version"):
                        if ui.run_action(
                            lambda: p.svc.add_evidence_version(
                                item["id"], up.name, up.getvalue(), ui.actor(), ui.role()
                            ),
                            "New version stored and audited.",
                        ):
                            st.rerun()

st.divider()
st.subheader("Register new synthetic evidence")
st.caption(
    f"Allowed: PDF (no active content), PNG, JPEG, TXT, CSV, MD, JSON, XLSX/DOCX (no macros). Limit {p.svc.settings.max_upload_bytes // 1024 // 1024} MB. "
    "Content is sniffed (magic bytes), dangerous names and path tricks are rejected and every rejection is audited. "
    "**Do not upload real or confidential organisational information.**"
)
if ui.role_gate(("Assessor", "Administrator")):
    res = p.snapshot().result
    with st.form("ev_new"):
        a, b, c3 = st.columns(3)
        cid = a.selectbox(
            "Control",
            sorted(res.controls),
            index=sorted(res.controls).index(flt["control"]) if flt.get("control") in res.controls else 0,
        )
        etype = b.selectbox(
            "Evidence type",
            [
                "Review records",
                "Test workpaper",
                "System report",
                "System export",
                "Configuration export",
                "Report",
                "Policy",
                "Procedure",
                "Board minutes",
                "Contract",
                "Register extract",
                "Other",
            ],
        )
        cls = c3.selectbox(
            "Classification", ["Internal", "Confidential (synthetic)", "Restricted (synthetic)", "Public"]
        )
        title = a.text_input("Title", max_chars=200)
        owner = b.text_input("Evidence owner", value=res.controls[cid].control.owner[:60] if cid else "", max_chars=60)
        edate = c3.date_input(
            "Evidence date", value=p.svc.assessment_date, min_value=date(2020, 1, 1), max_value=p.svc.assessment_date
        )
        reqs = st.multiselect(
            "Requirements evidenced", sorted(r.req.id for r in res.requirements if cid in r.req.controls)
        )
        ctl_ev = [e.evidence.id for e in res.controls[cid].evidence]
        sup = st.selectbox("Supersedes (same control)", ["—"] + ctl_ev)
        desc = st.text_area("Description", max_chars=1000)
        sample = st.selectbox("File source", ["Upload a file"] + sorted(x.name for x in SAMPLES.glob("SYNTHETIC_*")))
        up = st.file_uploader(
            "File (if uploading)", type=["pdf", "png", "jpg", "jpeg", "txt", "csv", "md", "json", "xlsx", "docx"]
        )
        conf = st.checkbox(
            "I confirm this evidence is synthetic demonstration material and contains no real confidential information."
        )
        sub = st.form_submit_button("Register evidence (Pending review)")
    if sub:
        if sample != "Upload a file":
            fname, data = sample, (SAMPLES / sample).read_bytes()
        elif up is not None:
            fname, data = up.name, up.getvalue()
        else:
            fname, data = None, None
        if not data:
            st.error("Choose a bundled sample or upload a file.")
        else:
            try:
                meta = EvidenceMetadata(
                    control_id=cid,
                    title=title,
                    evidence_type=etype,
                    classification=cls,
                    owner=owner,
                    evidence_date=edate,
                    requirement_ids=reqs,
                    supersedes=None if sup == "—" else sup,
                    description=desc,
                    synthetic_confirmation=conf,
                )
            except ValidationError as e:
                st.error(
                    "Input rejected: " + "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
                )
            else:
                eid = ui.run_action(
                    lambda: p.svc.register_evidence(meta, fname, data, ui.actor(), ui.role()),
                    "Evidence registered (Pending review).",
                )
                if eid:
                    st.info(
                        f"Registered as {eid}. An independent reviewer must accept it before it counts in any conclusion."
                    )

st.divider()
if st.button("Verify integrity of all stored evidence files"):
    rows = p.svc.verify_evidence_integrity()
    bad = [r for r in rows if r["Integrity"] != "OK"]
    (st.error if bad else st.success)(
        f"{len(rows) - len(bad)} of {len(rows)} stored versions match their recorded SHA-256."
    )
    if rows:
        ui.table(pd.DataFrame(rows), "ev_int", select=False)
ui.footer()
