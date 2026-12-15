"""AI governance workspace (V3): inventory, rule-based AI Act classification, obligations.

The classification is a transparent decision procedure over the entity's own
(synthetic) answers. Each step cites the provision that was read on the
Official Journal text (see data/regulatory/verification_v3_checks.yaml:
AIA-04, AIA-05, AIA-06, AIA-26, AIA-50, AIA-113-AMENDED and SUPP-AIA-*).

It is a screening aid, not a legal determination. Systems are NOT assumed to
be high-risk: high-risk status is reached only through Art. 6(1) (Annex I
safety component) or Art. 6(2) (Annex III use case), and the Art. 6(3)
derogation is considered unless the system profiles natural persons.
Not modelled: GPAI-model obligations (Chapter V), Art. 27 fundamental-rights
impact assessment scope beyond the entity type, Art. 86, national rules.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator

from .dora import load_v3
from .schemas import clean_name
from .workspace import Workspace, utcnow

PROHIBITED, HIGH_RISK, NOT_HIGH_RISK_63, TRANSPARENCY, MINIMAL = (
    "Prohibited practice",
    "High-risk",
    "Annex III area — not high-risk (Art. 6(3) derogation, documented)",
    "Limited risk — transparency obligations",
    "Minimal risk",
)

ANNEX_III_AREAS = {
    "none": "None of the Annex III areas",
    "1": "1 Biometrics",
    "2": "2 Critical infrastructure",
    "3": "3 Education and vocational training",
    "4(a)": "4(a) Employment — recruitment or selection",
    "4(b)": "4(b) Employment — decisions on work relationships",
    "5(a)": "5(a) Access to essential public services",
    "5(b)": "5(b) Creditworthiness / credit score of natural persons",
    "5(c)": "5(c) Risk assessment and pricing for life and health insurance",
    "5(d)": "5(d) Emergency calls / dispatch",
    "6": "6 Law enforcement",
    "7": "7 Migration, asylum and border control",
    "8": "8 Administration of justice and democratic processes",
}
ART_6_3 = {
    None: "None claimed",
    "a": "(a) narrow procedural task",
    "b": "(b) improves the result of a previously completed human activity",
    "c": "(c) detects decision-making patterns without replacing human assessment",
    "d": "(d) preparatory task to an Annex III assessment",
}
PROHIBITED_OPTIONS = {
    "none": "None",
    "5(1)(f)": "Emotion recognition in the workplace or education (Art. 5(1)(f))",
    "5(1)(c)": "Social scoring (Art. 5(1)(c))",
    "5(1)(a)": "Manipulative or deceptive techniques (Art. 5(1)(a))",
    "other": "Other Art. 5 practice (describe in legal review)",
}

DATES = {
    "Art. 4 AI literacy": date(2025, 2, 2),
    "Art. 5 prohibitions": date(2025, 2, 2),
    "Art. 50 transparency": date(2026, 8, 2),
    "Art. 50(2) transitional (systems placed before 2 Aug 2026)": date(2026, 12, 2),
    "High-risk via Annex III (Art. 6(2))": date(2027, 12, 2),
    "High-risk via Annex I (Art. 6(1))": date(2028, 8, 2),
}


class AIAnswers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prohibited_practice: str = "none"
    annex_iii_area: str = "none"
    annex_i_safety_component: bool = False
    profiling_of_natural_persons: bool = False
    art6_3_condition: Optional[str] = None
    interacts_with_natural_persons: bool = False
    generates_synthetic_content: bool = False
    emotion_or_biometric_categorisation: bool = False
    deep_fake_or_public_interest_text: bool = False
    solely_automated_decision_with_legal_effect: bool = False

    @field_validator("prohibited_practice")
    @classmethod
    def _p(cls, v):
        if v not in PROHIBITED_OPTIONS:
            raise ValueError("unknown prohibited-practice option")
        return v

    @field_validator("annex_iii_area")
    @classmethod
    def _a(cls, v):
        if v not in ANNEX_III_AREAS:
            raise ValueError("unknown Annex III area")
        return v

    @field_validator("art6_3_condition")
    @classmethod
    def _c(cls, v):
        if v not in ART_6_3:
            raise ValueError("unknown Art. 6(3) condition")
        return v


@dataclass
class AIClassification:
    category: str
    high_risk: bool
    steps: list[str]
    obligations: list[dict]
    flags: list[str] = field(default_factory=list)


def classify_ai(answers: AIAnswers, role: str, as_of: date) -> AIClassification:
    a, steps, obl, flags = answers, [], [], []

    def ob(text, ref, applies_from, who):
        status = "Applicable now" if as_of >= applies_from else f"Applies from {applies_from.isoformat()}"
        obl.append(
            {
                "Obligation": text,
                "Reference": ref,
                "Applies from": applies_from.isoformat(),
                "Status": status,
                "Addressee": who,
            }
        )

    ob(
        "Take measures to support AI literacy of staff and persons using the system",
        "AI Act Art. 4 (as replaced by Reg. (EU) 2026/1744)",
        DATES["Art. 4 AI literacy"],
        "Provider and deployer",
    )
    steps.append("Step 1 — Art. 5 prohibited practices: " + PROHIBITED_OPTIONS[a.prohibited_practice] + ".")
    if a.prohibited_practice != "none":
        steps.append(
            "=> PROHIBITED: the practice may not be placed on the market, put into service or used (from 2 Feb 2025)."
        )
        ob("Cease use / do not deploy", "AI Act Art. 5", DATES["Art. 5 prohibitions"], "Provider and deployer")
        return AIClassification(
            PROHIBITED, False, steps, obl, ["Prohibited practice declared — escalate to Legal immediately"]
        )
    high, cat = False, None
    if a.annex_i_safety_component:
        high, cat = True, HIGH_RISK
        steps.append(
            "Step 2 — Art. 6(1): safety component of an Annex I product requiring third-party conformity assessment => HIGH-RISK "
            "(Sections 1-3 of Chapter III apply from 2 Aug 2028 per Art. 113 as amended)."
        )
    else:
        steps.append("Step 2 — Art. 6(1): not a safety component of an Annex I product.")
    if not high:
        if a.annex_iii_area == "none":
            steps.append("Step 3 — Art. 6(2)/Annex III: no Annex III use case declared => not high-risk.")
        else:
            steps.append(f"Step 3 — Art. 6(2)/Annex III: use case in area {ANNEX_III_AREAS[a.annex_iii_area]}.")
            if a.profiling_of_natural_persons:
                high, cat = True, HIGH_RISK
                steps.append(
                    "Step 4 — Art. 6(3) last subparagraph: the system performs profiling of natural persons => ALWAYS high-risk; "
                    "the derogation is unavailable."
                )
            elif a.art6_3_condition:
                cat = NOT_HIGH_RISK_63
                steps.append(
                    f"Step 4 — Art. 6(3) derogation claimed: condition {ART_6_3[a.art6_3_condition]}; no profiling => not high-risk, "
                    "PROVIDED the provider documents the assessment (Art. 6(4)) and registers the system (Art. 49(2))."
                )
                flags.append("Art. 6(3) derogation relies on the provider's documented assessment — obtain it")
            else:
                high, cat = True, HIGH_RISK
                steps.append("Step 4 — Art. 6(3): no derogation condition documented => HIGH-RISK under Art. 6(2).")
    if high:
        when = (
            DATES["High-risk via Annex I (Art. 6(1))"]
            if a.annex_i_safety_component
            else DATES["High-risk via Annex III (Art. 6(2))"]
        )
        if role == "deployer":
            ob(
                "Use in accordance with instructions; assign competent human oversight; monitor; keep logs >= 6 months; inform workers' "
                "representatives where used at the workplace",
                "AI Act Art. 26(1),(2),(5),(6),(7)",
                when,
                "Deployer",
            )
            ob(
                "Use the provider's Art. 13 information to carry out the GDPR Art. 35 DPIA",
                "AI Act Art. 26(9); GDPR Art. 35",
                when,
                "Deployer",
            )
        else:
            ob(
                "Provider obligations: risk management, data governance, technical documentation, logging, transparency, human oversight, "
                "accuracy/robustness, QMS, conformity assessment, registration",
                "AI Act Arts. 9-17, 43, 49",
                when,
                "Provider",
            )
    # transparency (independent of high-risk status)
    trans = False
    if role == "provider" and a.interacts_with_natural_persons:
        trans = True
        ob(
            "Inform natural persons that they are interacting with an AI system (unless obvious)",
            "AI Act Art. 50(1)",
            DATES["Art. 50 transparency"],
            "Provider",
        )
    if role == "provider" and a.generates_synthetic_content:
        trans = True
        ob(
            "Mark synthetic outputs in a machine-readable, detectable format",
            "AI Act Art. 50(2); Art. 111(4) transitional",
            DATES["Art. 50 transparency"],
            "Provider",
        )
    if role == "deployer" and a.emotion_or_biometric_categorisation:
        trans = True
        ob(
            "Inform exposed persons of the operation of an emotion-recognition or biometric-categorisation system",
            "AI Act Art. 50(3)",
            DATES["Art. 50 transparency"],
            "Deployer",
        )
    if role == "deployer" and a.deep_fake_or_public_interest_text:
        trans = True
        ob(
            "Disclose deep fakes / AI-generated text published to inform the public",
            "AI Act Art. 50(4)",
            DATES["Art. 50 transparency"],
            "Deployer",
        )
    if role == "deployer" and (a.interacts_with_natural_persons or a.generates_synthetic_content):
        steps.append(
            "Step 5 — Art. 50(1)/(2) are PROVIDER obligations; as deployer, ACFM should obtain the provider's confirmation (contractual)."
        )
    else:
        steps.append(
            "Step 5 — Art. 50 transparency: "
            + ("obligations triggered (see list)." if trans else "no Art. 50 trigger.")
        )
    if cat is None:
        cat = TRANSPARENCY if trans else MINIMAL
    elif trans and cat != HIGH_RISK:
        cat = cat + " + transparency obligations"
    if a.solely_automated_decision_with_legal_effect:
        flags.append(
            "Solely automated decision with legal or similarly significant effect — GDPR Art. 22 safeguards required (GDPR-22)"
        )
        ob(
            "Right to human intervention, to express a view and to contest the decision",
            "GDPR Art. 22(3)",
            date(2018, 5, 25),
            "Controller",
        )
    steps.append(f"Result: {cat}.")
    return AIClassification(cat, high, steps, obl, flags)


class AIAssessmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system_id: str
    answers: AIAnswers
    assessor: str

    @field_validator("assessor")
    @classmethod
    def _n(cls, v):
        return clean_name(v)


class AIGovernanceService:
    def __init__(self, root: Path, ws: Workspace):
        self.root, self.ws = Path(root), ws

    def data(self) -> dict:
        return load_v3(self.root, "ai_systems.yaml")

    def systems(self, as_of: date) -> list[dict]:
        latest = {}
        for r in self.ws.rows("ai_assessments", order="id"):
            latest[r["system_id"]] = r
        out = []
        for s in self.data()["systems"]:
            s = dict(s)
            history = [dict(c, source="Synthetic inventory") for c in s.get("changes", [])]
            if s["id"] in latest:
                s["answers"] = json.loads(latest[s["id"]]["answers"])
                s["answers_source"] = (
                    f"V3 workspace re-assessment by {latest[s['id']]['assessor']} ({latest[s['id']]['created_at'][:10]})"
                )
            else:
                s["answers_source"] = "Synthetic inventory"
            for r in self.ws.rows("ai_assessments", "system_id = ?", (s["id"],), order="id"):
                history.append(
                    {
                        "date": r["created_at"][:10],
                        "change": f"Re-assessed by {r['assessor']}: {json.loads(r['result'])['category']}",
                        "source": "V3 workspace",
                    }
                )
            s["history"] = history
            s["classification"] = classify_ai(AIAnswers(**s["answers"]), s["role"], as_of)
            gaps = []
            if s["personal_data"] and str(s.get("dpia_reference", "")).lower().startswith(("not performed", "pending")):
                gaps.append("DPIA not completed for a system processing personal data (GDPR Art. 35)")
            if any("without AI inventory registration" in c["change"] for c in s.get("changes", [])):
                gaps.append("System was switched on before inventory registration (governance gap)")
            if s["classification"].high_risk and "rejected CVs not reviewed" in s.get("human_oversight", ""):
                gaps.append("Human oversight does not cover negative outcomes (rejections)")
            s["gaps"] = gaps
            out.append(s)
        return out

    def reassess(self, inp: AIAssessmentInput, as_of: date, role: str = "Assessor") -> AIClassification:
        sys = next((s for s in self.data()["systems"] if s["id"] == inp.system_id), None)
        if sys is None:
            raise ValueError("unknown AI system")
        c = classify_ai(inp.answers, sys["role"], as_of)
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO ai_assessments (system_id, answers, result, assessor, created_at) VALUES (?,?,?,?,?)",
                (
                    inp.system_id,
                    json.dumps(inp.answers.model_dump()),
                    json.dumps({"category": c.category, "high_risk": c.high_risk}),
                    inp.assessor,
                    utcnow(),
                ),
            )
            self.ws.audit(
                con,
                inp.assessor,
                role,
                "ai:reassessed",
                "ai_system",
                inp.system_id,
                {"answers": inp.answers.model_dump(), "category": c.category},
            )
        return c

    def literacy(self) -> list[dict]:
        rows = []
        for g in self.data()["literacy"]:
            pct = round(100 * g["completed"] / g["headcount"], 1) if g["headcount"] else 0
            rows.append(
                {
                    "Group": g["group"],
                    "Headcount": g["headcount"],
                    "Completed": g["completed"],
                    "Completion (%)": pct,
                    "Last session": g["last_session"] or "—",
                    "Status": "OK" if pct >= 90 else "Gap" if pct < 50 else "In progress",
                }
            )
        return rows

    def incidents(self) -> list[dict]:
        return self.data()["ai_incidents"]

    def exposure(self, as_of: date) -> dict:
        sy = self.systems(as_of)
        lit = self.literacy()
        tot = sum(r["Headcount"] for r in lit)
        return {
            "systems": len(sy),
            "high_risk": sum(s["classification"].high_risk for s in sy),
            "transparency": sum("transparency" in s["classification"].category.lower() for s in sy),
            "with_gaps": sum(bool(s["gaps"]) for s in sy),
            "unresolved_interpretations": sum(len(s.get("unresolved_interpretations", [])) for s in sy),
            "open_ai_incidents": sum(i["status"] != "Closed" for i in self.incidents()),
            "literacy_pct": round(100 * sum(r["Completed"] for r in lit) / tot, 1) if tot else 0.0,
        }
