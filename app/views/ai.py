import pandas as pd
import streamlit as st
from pydantic import ValidationError

import ui
from regtech.v3.ai_governance import (
    ANNEX_III_AREAS,
    ART_6_3,
    DATES,
    PROHIBITED_OPTIONS,
    AIAnswers,
    AIAssessmentInput,
    classify_ai,
)

p = ui.platform()
ui.consume_drill("AI governance")
d = p.svc.assessment_date
ui.page_header(
    "AI governance & AI Act screening",
    "Fictional financial-services AI use cases. Classification is a transparent rule-based "
    "screening over the entity's own answers, citing provisions read on the Official Journal — not a legal determination. "
    "Systems are not assumed to be high-risk.",
)
systems = p.ai.systems(d)
exp = p.ai.exposure(d)
m = st.columns(6)
m[0].metric("AI systems", exp["systems"])
m[1].metric("High-risk", exp["high_risk"])
m[2].metric("Transparency obligations", exp["transparency"])
m[3].metric("With governance gaps", exp["with_gaps"])
m[4].metric("AI literacy completion", f"{exp['literacy_pct']}%")
m[5].metric("Open AI incidents", exp["open_ai_incidents"])
tabs = st.tabs(["Inventory & classification", "Re-assess a system", "AI literacy", "AI incidents", "Key dates"])

with tabs[0]:
    rows = [
        {
            "ID": s["id"],
            "System": s["name"],
            "Role": s["role"],
            "Provider": s["provider"],
            "Classification": s["classification"].category,
            "Data": s["data_classification"],
            "DPIA": s["dpia_reference"],
            "Gaps": len(s["gaps"]),
            "Answers source": s["answers_source"],
        }
        for s in systems
    ]
    sel = ui.table(pd.DataFrame(rows), "ai_inv")
    if sel:
        s = next(x for x in systems if x["id"] == sel["ID"])
        st.subheader(f"{s['id']} — {s['name']}")
        a, b = st.columns(2)
        with a:
            for lbl, k in [
                ("Business purpose", "purpose"),
                ("Business owner", "business_owner"),
                ("Provider", "provider"),
                ("Data classification", "data_classification"),
                ("Human oversight", "human_oversight"),
                ("Known limitations", "limitations"),
                ("DPIA linkage", "dpia_reference"),
            ]:
                st.markdown(f"**{lbl}:** {ui.esc(s.get(k, '—'))}")
            st.markdown(
                f"**Role under the AI Act:** {s['role']} · **third parties:** {', '.join(s['third_parties']) or '—'} · "
                f"**linked risks:** {', '.join(s['linked_risks'])} · **controls:** {', '.join(s['linked_controls'])}"
            )
            if s["gaps"]:
                for g in s["gaps"]:
                    st.error(g)
            if s.get("unresolved_interpretations"):
                st.warning("Unresolved interpretations: " + "; ".join(s["unresolved_interpretations"]))
        with b:
            c = s["classification"]
            st.markdown(f"**Classification: {c.category}**")
            for step in c.steps:
                st.text(step)
            for f in c.flags:
                st.warning(f)
        st.markdown("**Obligations and application dates**")
        ui.table(pd.DataFrame(c.obligations), "ai_obl", select=False)
        st.markdown("**Model / system change history**")
        ui.table(pd.DataFrame(s["history"]), "ai_hist", select=False)

with tabs[1]:
    st.caption(
        "Change the screening answers (e.g. after legal review). The classification is recomputed and the re-assessment is audited."
    )
    sid = st.selectbox(
        "System",
        [s["id"] for s in systems],
        format_func=lambda x: f"{x} · {next(s['name'] for s in systems if s['id'] == x)}",
    )
    s = next(x for x in systems if x["id"] == sid)
    a0 = s["answers"]
    c1, c2 = st.columns(2)
    ans = dict(
        prohibited_practice=c1.selectbox(
            "Art. 5 practice",
            list(PROHIBITED_OPTIONS),
            index=list(PROHIBITED_OPTIONS).index(a0["prohibited_practice"]),
            format_func=PROHIBITED_OPTIONS.get,
            key=f"ai_p_{sid}",
        ),
        annex_iii_area=c1.selectbox(
            "Annex III use case",
            list(ANNEX_III_AREAS),
            index=list(ANNEX_III_AREAS).index(a0["annex_iii_area"]),
            format_func=ANNEX_III_AREAS.get,
            key=f"ai_a_{sid}",
        ),
        art6_3_condition=c1.selectbox(
            "Art. 6(3) derogation condition",
            list(ART_6_3),
            index=list(ART_6_3).index(a0["art6_3_condition"]),
            format_func=ART_6_3.get,
            key=f"ai_c_{sid}",
        ),
        annex_i_safety_component=c1.checkbox(
            "Safety component of an Annex I product", a0["annex_i_safety_component"], key=f"ai_s_{sid}"
        ),
        profiling_of_natural_persons=c2.checkbox(
            "Performs profiling of natural persons", a0["profiling_of_natural_persons"], key=f"ai_pr_{sid}"
        ),
        interacts_with_natural_persons=c2.checkbox(
            "Interacts directly with natural persons", a0["interacts_with_natural_persons"], key=f"ai_i_{sid}"
        ),
        generates_synthetic_content=c2.checkbox(
            "Generates synthetic text/image/audio/video", a0["generates_synthetic_content"], key=f"ai_g_{sid}"
        ),
        emotion_or_biometric_categorisation=c2.checkbox(
            "Emotion recognition / biometric categorisation",
            a0["emotion_or_biometric_categorisation"],
            key=f"ai_e_{sid}",
        ),
        deep_fake_or_public_interest_text=c2.checkbox(
            "Deep fake / text published to inform the public",
            a0["deep_fake_or_public_interest_text"],
            key=f"ai_d_{sid}",
        ),
        solely_automated_decision_with_legal_effect=c2.checkbox(
            "Solely automated decision with legal/similar effect",
            a0["solely_automated_decision_with_legal_effect"],
            key=f"ai_l_{sid}",
        ),
    )
    try:
        aa = AIAnswers(**ans)
        prev = classify_ai(aa, s["role"], d)
        st.info(f"Preview: **{prev.category}** (currently: {s['classification'].category})")
        for step in prev.steps:
            st.text(step)
    except ValidationError as e:
        st.error(str(e))
        aa = None
    if aa and ui.role_gate(("Assessor", "Administrator")) and st.button("Record re-assessment"):
        if ui.run_action(
            lambda: p.ai.reassess(AIAssessmentInput(system_id=sid, answers=aa, assessor=ui.actor()), d, ui.role()),
            "Re-assessment recorded and audited.",
        ):
            st.rerun()

with tabs[2]:
    st.caption(
        "Art. 4 (as replaced by Reg. (EU) 2026/1744): take measures to support AI literacy. Completion is a synthetic monitoring indicator."
    )
    ui.table(pd.DataFrame(p.ai.literacy()), "ai_lit", select=False)

with tabs[3]:
    ui.table(pd.DataFrame(p.ai.incidents()), "ai_inc", select=False)
    st.caption("AI-INC-01 is linked to ICT incident INC-2026-016 in the DORA workspace.")

with tabs[4]:
    ui.table(
        pd.DataFrame(
            [
                {"Milestone": k, "Date": v.isoformat(), "Status at assessment date": "Applies" if d >= v else "Future"}
                for k, v in DATES.items()
            ]
        ),
        "ai_dates",
        select=False,
    )
    st.caption(
        "Dates as amended by Regulation (EU) 2026/1744 (verification records AIA-113-AMENDED, AIA-26, SUPP-AIA-111-4)."
    )
ui.footer()
