"""ICT risk scenario simulator (V3).

Re-uses the V2 risk engine functions (``_links``, ``residual_for``,
``aggregate_impact``, ``rating_for``, ``appetite_status``) so the simulator can
never drift from the observed assessment. Every result is labelled
HYPOTHETICAL: it is never written back to the assessment, the risk register
or the remediation tracker.

Scores are ordinal 1-5 expert judgements on the scales in
config/methodology.yaml. They are not calibrated probabilities or loss
estimates and must not be read as such.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..risk import _links, aggregate_impact, appetite_status, rating_for, residual_for

HYPOTHETICAL = "HYPOTHETICAL scenario — not an observed assessment result"

# Template -> the V2 risk-register scenario it starts from (synthetic register).
TEMPLATES = {
    "Ransomware": "R-01",
    "Cloud service outage": "R-06",
    "Critical third-party failure": "R-12",
    "Personal data breach": "R-07",
    "Privileged access compromise": "R-15",
    "AI-related information leakage": "R-10",
    "Disaster recovery failure": "R-17",
    "Legacy technology exposure": "R-20",
}

TREATMENTS = {
    "Mitigate": "Strengthen controls: the selected controls are treated as implemented, well designed and tested effective.",
    "Transfer": "Transfer part of the financial consequence (e.g. cyber insurance, contractual indemnity): the financial impact dimension "
    "is reduced by the selected number of levels. Regulatory, data-protection and reputational impacts are NOT transferable.",
    "Avoid": "Stop or redesign the activity: likelihood is set to 1 (Rare). Only valid if the activity is genuinely discontinued.",
    "Accept": "Accept the residual risk: no change to the score. Requires a documented rationale and approval at the level required by "
    "the treatment policy; above tolerance it must be escalated to the Board / Risk Committee.",
}


class ScenarioInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template: str
    likelihood: Optional[int] = Field(None, ge=1, le=5)
    impact: Optional[dict[str, int]] = None
    control_scores: dict[str, float] = Field(default_factory=dict)  # control id -> 0..1 assumed effectiveness
    untested_credit: Optional[float] = Field(None, ge=0, le=1)  # evidence assumption for untested controls
    appetite: Optional[float] = Field(None, ge=1, le=25)
    tolerance: Optional[float] = Field(None, ge=1, le=25)
    treatment: str = "Mitigate"
    remediate_controls: list[str] = Field(default_factory=list)
    transfer_levels: int = Field(0, ge=0, le=4)

    @field_validator("template")
    @classmethod
    def _tpl(cls, v):
        if v not in TEMPLATES and v not in TEMPLATES.values():
            raise ValueError("unknown scenario template")
        return v

    @field_validator("treatment")
    @classmethod
    def _tr(cls, v):
        if v not in TREATMENTS:
            raise ValueError("unknown treatment")
        return v

    @field_validator("impact")
    @classmethod
    def _imp(cls, v):
        if v is not None and any((not isinstance(x, int)) or x < 1 or x > 5 for x in v.values()):
            raise ValueError("impact levels must be integers 1..5")
        return v

    @field_validator("control_scores")
    @classmethod
    def _cs(cls, v):
        if any(x < 0 or x > 1 for x in v.values()):
            raise ValueError("control effectiveness must be between 0 and 1")
        return v


@dataclass
class ScenarioResult:
    risk_id: str
    title: str
    category: str
    rows: list[dict]  # comparison table
    controls: list[dict]  # control-level assumptions
    appetite: float
    tolerance: float
    explanation: list[str]
    warnings: list[str] = field(default_factory=list)
    label: str = HYPOTHETICAL


def _risk_by_template(ds, template: str):
    rid = TEMPLATES.get(template, template)
    for r in ds.risks:
        if r.id == rid:
            return r
    raise ValueError(f"risk {rid} not in dataset")


def simulate(result, inp: ScenarioInput) -> ScenarioResult:
    """Run one hypothetical scenario against an AssessmentResult (observed engine output)."""
    ds = result.dataset
    m = ds.methodology
    base = _risk_by_template(ds, inp.template)
    risk = copy.deepcopy(base)
    warnings = []
    if inp.likelihood is not None:
        risk.likelihood = inp.likelihood
    if inp.impact:
        unknown = set(inp.impact) - set(risk.impact)
        if unknown:
            raise ValueError(f"unknown impact dimension(s): {sorted(unknown)}")
        risk.impact = {**risk.impact, **inp.impact}
    linked_ids = {l.control_id for l in risk.controls}
    bad = (set(inp.control_scores) | set(inp.remediate_controls)) - linked_ids
    if bad:
        raise ValueError(f"control(s) not linked to {risk.id}: {sorted(bad)}")

    app = m["risk_appetite"]["categories"][risk.category]
    appetite = inp.appetite if inp.appetite is not None else app["appetite"]
    tolerance = inp.tolerance if inp.tolerance is not None else app["tolerance"]
    if appetite > tolerance:
        raise ValueError("appetite cannot exceed tolerance")

    cas = result.controls
    links = _links(risk, ds, cas)
    max_red = m["control_effectiveness"]["max_reduction"]
    credits = m["control_effectiveness"]["untested_credit"]

    def run(lnks, credit, asserted, r=risk):
        out = residual_for(r, ds, lnks, credit, asserted)
        I, _ = aggregate_impact(r.impact, m)
        out["L"], out["I"] = r.likelihood, I
        return out

    def row(name, kind, res, note):
        return {
            "Measure": name,
            "Type": kind,
            "Likelihood": round(res["rL"], 2),
            "Impact": round(res["rI"], 2),
            "Score": res["residual"],
            "Rating": rating_for(res["residual"], m),
            "Appetite status": appetite_status(res["residual"], appetite, tolerance),
            "CE likelihood": res["ce_l"],
            "CE impact": res["ce_i"],
            "Note": note,
        }

    I, drivers = aggregate_impact(risk.impact, m)
    inherent = {"rL": risk.likelihood, "rI": I, "residual": risk.likelihood * I, "ce_l": 0.0, "ce_i": 0.0}
    changed_inputs = (
        risk.likelihood != base.likelihood or risk.impact != base.impact
    )  # unchanged slider values are still observed
    rows = [
        row(
            "Inherent",
            "Hypothetical inputs" if changed_inputs else "Observed inputs",
            inherent,
            "likelihood x impact before controls",
        )
    ]
    obs = "Recomputed with hypothetical inputs" if changed_inputs else "Observed engine output"
    rows.append(
        row(
            "Residual — demonstrated",
            obs,
            run(links, credits["demonstrated"], False),
            "untested controls earn 0 credit (headline basis)",
        )
    )
    rows.append(
        row("Residual — prudent", obs, run(links, credits["prudent"], False), "untested controls earn 0.5 credit")
    )
    rows.append(
        row(
            "Residual — asserted",
            obs,
            run(links, credits["asserted"], True),
            "management assertion, untested controls earn full credit",
        )
    )

    # ---- hypothetical: evidence assumption + control score assumptions + treatment
    hyp_links = [copy.copy(l) for l in links]
    ctl_rows = []
    remediated = set(inp.remediate_controls) if inp.treatment == "Mitigate" else set()
    for l in hyp_links:
        cid = l.ca.control.id
        observed = l.score(credits["demonstrated"], False)
        if cid in remediated:
            l.override = 1.0
            how = "assumed remediated and tested effective (1.00)"
        elif cid in inp.control_scores:
            l.override = float(inp.control_scores[cid])
            how = f"user assumption {l.override:.2f}"
        else:
            how = (
                "as observed"
                if inp.untested_credit is None or l.ca.tested
                else f"untested: credit {inp.untested_credit:.2f} assumed"
            )
        ctl_rows.append(
            {
                "Control": cid,
                "Name": l.ca.control.name,
                "Acts on": l.component,
                "Relevance": l.relevance,
                "Tested": "Yes" if l.ca.tested else "No",
                "Observed score (demonstrated)": round(observed, 2),
                "Scenario score": round(
                    l.score(inp.untested_credit if inp.untested_credit is not None else credits["demonstrated"], False),
                    2,
                ),
                "Assumption": how,
            }
        )
    hyp_risk = copy.deepcopy(risk)
    expl_t = TREATMENTS[inp.treatment]
    if inp.treatment == "Avoid":
        hyp_risk.likelihood = 1
    elif inp.treatment == "Transfer":
        if "financial" in hyp_risk.impact:
            hyp_risk.impact["financial"] = max(1, hyp_risk.impact["financial"] - inp.transfer_levels)
        if (
            inp.transfer_levels
            and max(hyp_risk.impact.values()) == max(risk.impact.values())
            and m["impact_aggregation"] == "max"
        ):
            warnings.append(
                "Transfer does not change the score: aggregate impact is the MAXIMUM dimension and the driver is not financial."
            )
    elif inp.treatment == "Accept":
        warnings.append(
            "Acceptance changes no score; it is a governance decision that must be documented and approved."
        )
    if inp.treatment == "Mitigate" and not remediated and not inp.control_scores and inp.untested_credit is None:
        warnings.append(
            "No controls selected for remediation: the post-remediation result equals the demonstrated residual."
        )
    hyp_credit = inp.untested_credit if inp.untested_credit is not None else credits["demonstrated"]
    hyp = run(hyp_links, hyp_credit, False, hyp_risk)
    rows.append(row("Hypothetical post-treatment", "HYPOTHETICAL", hyp, f"{inp.treatment}: {expl_t.split(':')[0]}"))

    best = run([_with_override(l, 1.0) for l in links], 1.0, False)
    rows.append(
        row(
            "Best case (all linked controls effective)",
            "HYPOTHETICAL",
            best,
            f"ceiling of what these controls can achieve (max reduction {int(max_red * 100)}%)",
        )
    )

    h = rows[4]
    explanation = [
        f"Template '{inp.template}' starts from {base.id} '{base.title}' in the synthetic risk register.",
        f"Inherent: L={risk.likelihood} x I={I} (impact = {m['impact_aggregation']} of dimensions; driver(s): {', '.join(drivers)}) = {risk.likelihood * I}.",
        f"Residual components: rL = 1 + (L-1) x (1 - CE_l x {max_red}); rI = 1 + (I-1) x (1 - CE_i x {max_red}); residual = rL x rI.",
        f"Appetite {appetite} / tolerance {tolerance} for category '{risk.category}'"
        + (
            " (scenario override)"
            if (appetite, tolerance) != (app["appetite"], app["tolerance"])
            else " (Board-approved synthetic values)"
        )
        + ".",
        f"Treatment '{inp.treatment}': {expl_t}",
        f"Hypothetical post-treatment residual = {h['Likelihood']} x {h['Impact']} = {h['Score']} ({h['Rating']}, {h['Appetite status']}).",
        "Scores are ordinal expert judgements; they are not calibrated probabilities or monetary loss estimates.",
        HYPOTHETICAL + ": nothing here changes the assessment, the risk register or the remediation status.",
    ]
    return ScenarioResult(
        risk.id, risk.title, risk.category, rows, ctl_rows, appetite, tolerance, explanation, warnings
    )


def _with_override(l, v):
    c = copy.copy(l)
    c.override = v
    return c


def heat_positions(result, basis: str = "demonstrated") -> list[dict]:
    """Inherent and residual (rounded) positions for every risk, for 5x5 heat maps."""
    out = []
    for ra in result.risks:
        out.append(
            {
                "Risk": ra.risk.id,
                "Title": ra.risk.title,
                "Category": ra.risk.category,
                "Inherent L": ra.likelihood,
                "Inherent I": ra.impact,
                "Inherent": ra.inherent_score,
                "Residual L": ra.residual_likelihood,
                "Residual I": ra.residual_impact,
                "Residual": ra.residual_score,
                "Residual rating": ra.residual_rating,
                "Appetite status": ra.appetite_status,
                "Prudent": ra.residual_by_basis["prudent"],
                "Asserted": ra.residual_by_basis["asserted"],
            }
        )
    return out
