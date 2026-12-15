"""Third-party risk workspace (V3): vendor profiles, multi-bidder comparison and reports.

Builds on V2 ``tprm`` (tiering, due diligence, RFI bank, RFP). Disqualification
rules are applied BEFORE ranking, so a high weighted score can never conceal a
critical deficiency:

  1. Knock-out (V2 rule): any knock-out RFI question answered unsatisfactorily.
  2. Critical floor (V3 rule, documented in KNOWN_LIMITATIONS / methodology):
     a score of 0 ("not met / no evidence") on any weighted criterion.

User-entered bidders are synthetic, are stored in the workspace and are audited.
"""

from __future__ import annotations

import html
import json
from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .. import tprm
from .dora import concentration, contract_gaps, exit_strategy_assessment
from .schemas import clean_name, clean_text
from .workspace import Workspace, utcnow

CRITICAL_FLOOR = 0  # a criterion score <= this disqualifies


class BidderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=3, max_length=80)
    scores: dict[str, int]
    knock_out_failed: list[str] = Field(default_factory=list)
    notes: str = Field("", max_length=500)
    synthetic_confirmation: bool

    @field_validator("name")
    @classmethod
    def _n(cls, v):
        v = clean_text(v, 80)
        if "fictional" not in v.lower():
            v = f"{v} (FICTIONAL)"
        return v

    @field_validator("notes")
    @classmethod
    def _t(cls, v):
        return clean_text(v, 500)

    @field_validator("scores")
    @classmethod
    def _s(cls, v):
        if any((not isinstance(x, int)) or x < 0 or x > 5 for x in v.values()):
            raise ValueError("criterion scores must be integers 0..5")
        return v

    @field_validator("synthetic_confirmation")
    @classmethod
    def _c(cls, v):
        if v is not True:
            raise ValueError("confirm that the bidder and its answers are fictional")
        return v


class VendorService:
    def __init__(self, root: Path, ws: Workspace):
        self.root, self.ws = Path(root), ws

    def rfp_doc(self) -> dict:
        return tprm._load(self.root, "rfp_ai_docproc.yaml")

    def knock_out_questions(self) -> list[dict]:
        ko = set(self.rfp_doc()["knock_out_questions"])
        return [q for q in tprm.rfi_bank(self.root) if q["ID"] in ko]

    def submitted_bidders(self) -> list[dict]:
        out = []
        for r in self.ws.rows("vendor_submissions", order="id"):
            b = json.loads(r["payload"])
            b["id"], b["source"] = r["bidder_id"], f"V3 workspace ({r['created_by']})"
            out.append(b)
        return out

    def add_bidder(self, inp: BidderInput, actor: str, role: str = "Assessor") -> str:
        actor = clean_name(actor)
        doc = self.rfp_doc()
        crit = [c["id"] for c in doc["criteria"]]
        if set(inp.scores) != set(crit):
            raise ValueError(f"scores required for exactly {crit}")
        bad = set(inp.knock_out_failed) - set(doc["knock_out_questions"])
        if bad:
            raise ValueError(f"not knock-out questions: {sorted(bad)}")
        existing = [b["id"] for b in doc["bidders"]] + [b["id"] for b in self.submitted_bidders()]
        n = 1 + max(int(x[1:]) for x in existing if x[1:].isdigit())
        bid = f"B{n}"
        payload = {
            "name": inp.name,
            "scores": inp.scores,
            "knock_out_failed": sorted(inp.knock_out_failed),
            "notes": inp.notes,
            "synthetic": True,
        }
        with self.ws.transaction() as con:
            con.execute(
                "INSERT INTO vendor_submissions (bidder_id, payload, created_by, created_at) VALUES (?,?,?,?)",
                (bid, json.dumps(payload), actor, utcnow()),
            )
            self.ws.audit(con, actor, role, "vendor:bidder_added", "bidder", bid, payload)
        return bid

    def compare(self, weights: Optional[dict[str, float]] = None, include_workspace: bool = True) -> dict:
        doc = self.rfp_doc()
        criteria = doc["criteria"]
        w = {c["id"]: c["weight"] for c in criteria}
        if weights:
            if set(weights) != set(w):
                raise ValueError("weights must cover every criterion")
            if any(x < 0 for x in weights.values()) or abs(sum(weights.values()) - 1) > 1e-6:
                raise ValueError("weights must be non-negative and sum to 1.00")
            w = dict(weights)
        bidders = [dict(b, source="Synthetic RFP file") for b in doc["bidders"]]
        if include_workspace:
            bidders += self.submitted_bidders()
        rows = []
        for b in bidders:
            weighted = sum(w[c] * b["scores"][c] for c in w)
            floor = [c for c in w if b["scores"][c] <= CRITICAL_FLOOR and w[c] > 0]
            reasons = []
            if b["knock_out_failed"]:
                reasons.append("knock-out: " + ", ".join(b["knock_out_failed"]))
            if floor:
                reasons.append("critical floor (score 0): " + ", ".join(floor))
            rows.append(
                {
                    "Bidder": b["id"],
                    "Name": b["name"],
                    **{c: b["scores"][c] for c in w},
                    "Weighted score (0-5)": round(weighted, 2),
                    "Weighted score (%)": round(100 * weighted / 5, 1),
                    "Disqualification": "; ".join(reasons) or "—",
                    "Qualified": "No" if reasons else "Yes",
                    "Notes": b.get("notes", ""),
                    "Source": b["source"],
                }
            )
        q = sorted(
            [r for r in rows if r["Qualified"] == "Yes"],
            key=lambda r: (-r["Weighted score (%)"], -r["C2"], -r["C1"], r["Bidder"]),
        )
        for i, r in enumerate(q, 1):
            r["Rank"] = i
        for r in rows:
            r.setdefault("Rank", "Disqualified")
        top_overall = max(rows, key=lambda r: r["Weighted score (%)"]) if rows else None
        concealed = top_overall and top_overall["Qualified"] == "No"
        return {
            "tender": doc["tender"],
            "criteria": criteria,
            "weights": w,
            "rows": rows,
            "recommended": q[0]["Bidder"] if q else None,
            "tie_break": doc.get("tie_break", ""),
            "highest_scorer_disqualified": bool(concealed),
            "note": (
                "The highest weighted score belongs to a disqualified bidder: disqualification rules are applied "
                "before ranking, so the aggregate score cannot override a critical deficiency."
            )
            if concealed
            else "",
        }

    # ------------------------------------------------------------------ vendor profile and report
    def profile(self, ds, result, tp_id: str) -> dict:
        tp = next((t for t in ds.third_parties if t["id"] == tp_id), None)
        if tp is None:
            raise ValueError("unknown third party")
        tier = next(r for r in result.third_party_tiers if r["Third party"] == tp_id)
        dd = [r for r in result.due_diligence if r["Third party"] == tp_id]
        conc = next(r for r in concentration(ds)["providers"] if r["Third party"] == tp_id)
        cg = next((r for r in contract_gaps(ds, self.root) if r["Third party"] == tp_id), None)
        ex = next((r for r in exit_strategy_assessment(ds, self.root) if r["Third party"] == tp_id), None)
        risks = [ra for ra in result.risks if tp_id in ra.risk.third_parties]
        ctl_ids = {l.control_id for ra in risks for l in ra.risk.controls}
        actions = [a for a in result.actions if a.control_id in ctl_ids and a.control_id.startswith("CTL-TPR")]
        last_dd = date.fromisoformat(str(tp["last_due_diligence"]))
        return {
            "tp": tp,
            "tier": tier,
            "due_diligence": dd,
            "concentration": conc,
            "contract": cg,
            "exit": ex,
            "risks": risks,
            "actions": actions,
            "last_dd": last_dd,
            "review_frequency": tier["Review frequency"],
        }

    def report_html(self, ds, result, tp_id: str) -> str:
        p = self.profile(ds, result, tp_id)
        e = html.escape
        tp, t = p["tp"], p["tier"]

        def table(rows, cols):
            if not rows:
                return "<p><em>None.</em></p>"
            h = "".join(f"<th>{e(c)}</th>" for c in cols)
            b = "".join("<tr>" + "".join(f"<td>{e(str(r.get(c, '')))}</td>" for c in cols) + "</tr>" for r in rows)
            return f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"

        dd_fail = [r for r in p["due_diligence"] if r["Result"] != "Pass"]
        risks = [
            {"Risk": ra.risk.id, "Title": ra.risk.title, "Residual": ra.residual_score, "Status": ra.appetite_status}
            for ra in p["risks"]
        ]
        acts = [
            {
                "Action": a.id,
                "Control": a.control_id,
                "Priority": a.priority,
                "Status": a.status,
                "Due": a.due.isoformat(),
            }
            for a in p["actions"]
        ]
        return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Vendor assessment {e(tp_id)}</title>
<style>body{{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:960px;margin:2rem auto;color:#1b2a3a;line-height:1.45}}
h1{{color:#0b3a5b}}table{{border-collapse:collapse;width:100%;font-size:.85rem;margin:.5rem 0 1.2rem}}th,td{{border:1px solid #c9d3dd;padding:4px 6px;text-align:left;vertical-align:top}}
th{{background:#eef3f7}}.banner{{background:#fff4e5;border:1px solid #e0a040;padding:.6rem;font-size:.85rem}}</style></head><body>
<div class="banner">SYNTHETIC portfolio demonstration (RegTech DRCI V3, independent project by Hamid Asadi). Fictional entity and providers
except where marked 'Real entity'. Not an audit opinion, not legal advice, not a vendor certification.</div>
<h1>Vendor risk assessment — {e(tp["name"])} ({e(tp_id)})</h1>
<p>Assessment date: {e(ds.as_of.isoformat())} · Services: {e("; ".join(tp["services"]))} · Supports CIF: {e("Yes" if tp["supports_cif"] else "No")}
· Data location: {e(tp["data_location"])}</p>
<h2>1. Tiering and overall concern</h2>
{table([t], ["Tier", "Inherent score", "Assurance score", "Overall concern", "Assurance gaps", "Review frequency", "Due diligence age (months)", "Notes"])}
<h2>2. Technology due diligence — exceptions</h2>
{table(dd_fail, ["Check", "Domain", "Due-diligence check", "Observed (register)", "Result", "Reference", "Follow-up RFI questions"])}
<h2>3. Concentration and substitutability</h2>
{table([p["concentration"]], ["CIFs supported", "Share of CIFs (%)", "Substitutability", "Annual spend (EUR k)", "Designated CTPP"])}
<h2>4. Contractual requirements (DORA Art. 30)</h2>
{table([p["contract"]] if p["contract"] else [], ["Register status (Art. 30)", "Clauses present", "Clauses reviewed", "Missing clauses", "Consistency check"])}
<h2>5. Exit strategy (DORA Art. 28(8))</h2>
{table([p["exit"]] if p["exit"] else [], ["Exit plan (register)", "Alternative identified", "Transition period (months)", "Last review", "Assessment"])}
<h2>6. Linked ICT risks</h2>{table(risks, ["Risk", "Title", "Residual", "Status"])}
<h2>7. Third-party remediation actions</h2>{table(acts, ["Action", "Control", "Priority", "Status", "Due"])}
<p style="font-size:.8rem;color:#555">Generated by RegTech DRCI V3 from the synthetic dataset. Scores are ordinal judgements per the documented methodology.</p>
</body></html>"""
