"""Third-party ICT risk: tiering, technology due diligence, RFI bank and RFP scoring (V2).

All provider data is synthetic (except the public CTPP designation of TP-01).
Due-diligence results are DERIVED from the register of information; where the
register holds no data, the result is "Not evidenced — request via RFI" rather
than an invented answer.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml

from .controls import months_between
from .models import Dataset

PASS, FAIL, NOT_EVIDENCED = "Pass", "Fail", "Not evidenced — request via RFI"


def _load(root: Path, name: str) -> dict:
    return yaml.safe_load((Path(root) / "data" / "tprm" / name).read_text(encoding="utf-8"))


def _location_score(loc: str) -> int:
    if "US" in loc:
        return 5
    if "UK" in loc:
        return 3
    return 1


def _is_ai(tp: dict) -> bool:
    return "AI" in tp.get("ict_service_type", "")


def tier_third_parties(ds: Dataset) -> list[dict]:
    cfg = ds.methodology["tprm"]
    w = cfg["inherent_weights"]
    af = cfg["assurance_factors"]
    subst = {"Easy": 1, "Medium": 3, "Complex": 4, "Highly complex": 5}
    rows = []
    for tp in ds.third_parties:
        assets = [a for a in ds.assets if a.get("provider") == tp["id"]]
        kyc = any("KYC documents" in a.get("data", []) for a in assets)
        personal = any(a.get("personal_data") for a in assets)
        factors = {
            "criticality": 5 if tp["supports_cif"] else 2,
            "data_sensitivity": 5 if kyc else 4 if personal else 2,
            "substitutability": subst[tp["substitutability"]],
            "concentration": {0: 1, 1: 2, 2: 3, 3: 3}.get(len(tp["cif"]), 5),
            "data_location": _location_score(tp["data_location"]),
        }
        inherent = round(sum(w[k] * v for k, v in factors.items()), 2)
        tier = (
            "Tier 1"
            if inherent >= cfg["tier_thresholds"]["tier1"]
            else "Tier 2"
            if inherent >= cfg["tier_thresholds"]["tier2"]
            else "Tier 3"
        )

        dd_age = months_between(date.fromisoformat(str(tp["last_due_diligence"])), ds.as_of)
        age_cfg = af["due_diligence_age_months"]
        assurance_parts = {
            "contract": af["contract"].get(tp["art30_contract_status"], af["contract"]["default"]),
            "exit_plan": af["exit_plan"].get(tp["exit_plan"].split(" (")[0], af["exit_plan"]["default"]),
            "due_diligence_currency": 1.0
            if dd_age <= age_cfg["current"]
            else 0.5
            if dd_age <= age_cfg["aging"]
            else 0.0,
            "subcontractors_documented": 1.0 if tp.get("subcontractors_documented") else 0.0,
            "due_diligence_before_contract": 1.0 if tp.get("due_diligence_before_contract") else 0.0,
        }
        assurance = round(sum(assurance_parts.values()) / len(assurance_parts), 2)
        if tier == "Tier 1":
            concern = "High" if assurance < 0.6 else "Medium" if assurance < 0.85 else "Low"
        elif tier == "Tier 2":
            concern = "Medium" if assurance < 0.6 else "Low"
        else:
            concern = "Low"
        gaps = [k.replace("_", " ") for k, v in assurance_parts.items() if v < 1.0]
        notes = []
        if tp.get("designated_ctpp"):
            notes.append(
                "Designated CTPP (ESAs, 18 Nov 2025): ESA oversight does not reduce the entity's own responsibility (DORA Art. 28(1))."
            )
        if "Not required" in tp["exit_plan"]:
            notes.append(
                "Exit-plan exemption for a regulated provider is an UNRESOLVED interpretation (see interpretations register INT-07)."
            )
        rows.append(
            {
                "Third party": tp["id"],
                "Name": tp["name"],
                "Real entity": "Yes" if tp.get("real_entity") else "No (fictional)",
                "Services": "; ".join(tp["services"]),
                "Supports CIF": "Yes" if tp["supports_cif"] else "No",
                **{f"Inherent — {k.replace('_', ' ')}": v for k, v in factors.items()},
                "Inherent score": inherent,
                "Tier": tier,
                **{f"Assurance — {k.replace('_', ' ')}": v for k, v in assurance_parts.items()},
                "Assurance score": assurance,
                "Overall concern": concern,
                "Assurance gaps": "; ".join(gaps),
                "Due diligence age (months)": dd_age,
                "Review frequency": cfg["review_frequency"][tier],
                "Notes": " ".join(notes),
                "Synthetic": "Yes (assessment data)",
            }
        )
    order = {"High": 0, "Medium": 1, "Low": 2}
    rows.sort(key=lambda r: (order[r["Overall concern"]], -r["Inherent score"], r["Third party"]))
    return rows


def due_diligence(ds: Dataset, root: Path) -> list[dict]:
    checks = _load(root, "tech_due_diligence.yaml")["checks"]
    rows = []
    for tp in ds.third_parties:
        if not tp["supports_cif"]:
            continue
        for chk in checks:
            if chk.get("ai_only") and not _is_ai(tp):
                continue
            field = chk.get("field")
            value = tp.get(field) if field else None
            if field is None or value is None:
                result, observed = NOT_EVIDENCED, "No data in register"
            elif chk["pass_if"] == "age<=12":
                age = months_between(date.fromisoformat(str(value)), ds.as_of)
                result, observed = (PASS if age <= 12 else FAIL), f"{age} months"
            elif chk["pass_if"] == "eea_only":
                result, observed = (FAIL if _location_score(str(value)) > 1 else PASS), str(value)
            else:
                result, observed = (PASS if value == chk["pass_if"] else FAIL), str(value)
            rows.append(
                {
                    "Third party": tp["id"],
                    "Name": tp["name"],
                    "Check": chk["id"],
                    "Domain": chk["domain"],
                    "Due-diligence check": chk["check"],
                    "Observed (register)": observed,
                    "Result": result,
                    "Reference": chk["ref"],
                    "Follow-up RFI questions": "; ".join(chk.get("rfi", [])),
                }
            )
    return rows


def rfi_bank(root: Path) -> list[dict]:
    return [
        {
            "ID": q["id"],
            "Domain": q["domain"],
            "Question": q["question"],
            "Evidence requested": q["evidence"],
            "Mapped references (illustrative)": q["refs"],
            "Knock-out": "Yes" if q["knock_out"] else "No",
        }
        for q in _load(root, "rfi_questions.yaml")["questions"]
    ]


def rfp_evaluation(root: Path) -> dict:
    doc = _load(root, "rfp_ai_docproc.yaml")
    criteria = doc["criteria"]
    total_w = round(sum(c["weight"] for c in criteria), 6)
    results = []
    for b in doc["bidders"]:
        weighted = sum(c["weight"] * b["scores"][c["id"]] for c in criteria)
        pct = round(100 * weighted / 5, 1)
        results.append(
            {
                "Bidder": b["id"],
                "Name": b["name"],
                **{c["id"]: b["scores"][c["id"]] for c in criteria},
                "Weighted score (0-5)": round(weighted, 2),
                "Weighted score (%)": pct,
                "Knock-out failures": "; ".join(b["knock_out_failed"]),
                "Qualified": "No" if b["knock_out_failed"] else "Yes",
                "Notes": b["notes"],
            }
        )
    qualified = sorted(
        [r for r in results if r["Qualified"] == "Yes"],
        key=lambda r: (-r["Weighted score (%)"], -r["C2"], -r["C1"], r["Bidder"]),  # documented tie-break
    )
    for i, r in enumerate(qualified, 1):
        r["Rank"] = i
    for r in results:
        r.setdefault("Rank", "Disqualified")
    return {
        "tender": doc["tender"],
        "scale": doc["scale"],
        "criteria": criteria,
        "weights_total": total_w,
        "tie_break": doc.get("tie_break", ""),
        "results": results,
        "recommended": qualified[0]["Bidder"] if qualified else None,
    }
