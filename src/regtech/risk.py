"""ICT risk assessment engine (V2).

Method (all parameters in config/methodology.yaml):

  inherent score      = likelihood x impact                     (1..25)
  impact              = max(dimension levels)  or  weighted mean
  CE_lik / CE_imp     = relevance-weighted mean score of the controls acting on
                        likelihood (preventive, directive) or impact (detective,
                        corrective); 0 if none; capped when supporting-only
  residual likelihood = 1 + (L - 1) x (1 - CE_lik x max_reduction)
  residual impact     = 1 + (I - 1) x (1 - CE_imp x max_reduction)
  residual score      = residual likelihood x residual impact

V2: control scores exist on three bases. An untested control earns
  0   on the *demonstrated* basis (headline - no credit without a test),
  0.5 on the *prudent* basis (V1 behaviour),
  1.0 on the *asserted* basis (management assertion),
times its implementation and design factors. The appetite decision uses the
headline basis; the other bases and a credit sweep form the sensitivity analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from .controls import DEMONSTRATED, ControlAssessment
from .models import Dataset, Risk

WITHIN, ABOVE, OUTSIDE = "Within appetite", "Above appetite (within tolerance)", "Outside tolerance"


def half_up(x: float, places: int = 0) -> float:
    q = Decimal(1).scaleb(-places)
    return float(Decimal(str(x)).quantize(q, rounding=ROUND_HALF_UP))


def rating_for(score: float, methodology: dict) -> str:
    for band in methodology["rating_bands"]:
        if score <= band["max_score"] + 1e-9:
            return band["rating"]
    return methodology["rating_bands"][-1]["rating"]


def aggregate_impact(impact: dict[str, int], methodology: dict) -> tuple[int, list[str]]:
    dims = methodology["impact_dimensions"]
    if methodology["impact_aggregation"] == "weighted_mean":
        value = int(half_up(sum(dims[d]["weight"] * v for d, v in impact.items())))
    elif methodology["impact_aggregation"] == "max":
        value = max(impact.values())
    else:
        raise ValueError(f"Unknown impact_aggregation {methodology['impact_aggregation']}")
    drivers = sorted(d for d, v in impact.items() if v == max(impact.values()))
    return value, drivers


def residual_component(level: int, ce: float, max_reduction: float) -> float:
    return round(1 + (level - 1) * (1 - ce * max_reduction), 2)


def appetite_status(residual: float, appetite: float, tolerance: float) -> str:
    if residual <= appetite:
        return WITHIN
    if residual <= tolerance:
        return ABOVE
    return OUTSIDE


@dataclass
class _Link:
    ca: ControlAssessment
    relevance: str
    component: str  # likelihood | impact
    override: Optional[float]
    note: str = ""

    def score(self, credit: float, asserted_basis: bool = False) -> float:
        if self.override is not None:
            return max(0.0, min(1.0, self.override))
        ca = self.ca
        if ca.operating_basis == DEMONSTRATED:
            return ca.scores["demonstrated"]
        if asserted_basis:
            return ca.scores["asserted"]
        return round(ca.implementation_factor * ca.design_factor * credit, 4)


def _weighted(links: list[_Link], methodology: dict, credit: float, asserted: bool, cap: bool = True) -> float:
    if not links:
        return 0.0
    cfg = methodology["control_effectiveness"]
    w = cfg["relevance_weight"]
    num = sum(l.score(credit, asserted) * w[l.relevance] for l in links)
    den = sum(w[l.relevance] for l in links)
    value = num / den
    if cap and all(l.relevance == "supporting" for l in links):
        value *= cfg["supporting_only_factor"]
    return round(value, 4)


def _links(risk: Risk, ds: Dataset, cas: dict[str, ControlAssessment]) -> list[_Link]:
    effect = ds.methodology["control_type_effect"]
    return [
        _Link(cas[l.control_id], l.relevance, effect[cas[l.control_id].control.type], l.score_override, l.context_note)
        for l in risk.controls
        if l.control_id in cas
    ]


def residual_for(risk: Risk, ds: Dataset, links: list[_Link], credit: float, asserted: bool = False) -> dict:
    m = ds.methodology
    max_red = m["control_effectiveness"]["max_reduction"]
    L = risk.likelihood
    I, _ = aggregate_impact(risk.impact, m)
    lik = [l for l in links if l.component == "likelihood"]
    imp = [l for l in links if l.component == "impact"]
    ce_l = _weighted(lik, m, credit, asserted)
    ce_i = _weighted(imp, m, credit, asserted)
    rL = residual_component(L, ce_l, max_red)
    rI = residual_component(I, ce_i, max_red)
    return {"ce_l": ce_l, "ce_i": ce_i, "rL": rL, "rI": rI, "residual": round(rL * rI, 1)}


def _basis_credit(m: dict, basis: str) -> tuple[float, bool]:
    return m["control_effectiveness"]["untested_credit"][basis], basis == "asserted"


@dataclass
class RiskAssessment:
    risk: Risk
    likelihood: int
    likelihood_label: str
    impact: int
    impact_label_drivers: list[str]
    inherent_score: int
    inherent_rating: str
    basis: str
    ce_likelihood: float
    ce_impact: float
    ce_overall: float
    ce_rating: str
    residual_likelihood: float
    residual_impact: float
    residual_score: float
    residual_rating: str
    residual_by_basis: dict
    status_by_basis: dict
    best_case_residual: float
    appetite: int
    tolerance: int
    appetite_level: str
    appetite_status: str
    breach_due_to_untested: bool
    untested_controls: list[str]
    treatment_decision: str
    escalation: str
    plan_due: Optional[date]
    regulatory_drivers: list[str] = field(default_factory=list)
    weakest_controls: list[str] = field(default_factory=list)
    calculation_trace: str = ""

    @property
    def assurance_gap(self) -> float:
        return round(self.residual_by_basis["demonstrated"] - self.residual_by_basis["asserted"], 1)

    def as_row(self) -> dict:
        r = self.risk
        return {
            "Risk ID": r.id,
            "Risk title": r.title,
            "Category": r.category,
            "Risk owner": r.owner,
            "Cause": r.cause,
            "Event": r.event,
            "Consequence": r.consequence,
            "Assets": "; ".join(r.assets),
            "Third parties": "; ".join(r.third_parties),
            "Likelihood": self.likelihood,
            "Likelihood label": self.likelihood_label,
            "Likelihood rationale": r.likelihood_rationale,
            **{f"Impact — {d.replace('_', ' ')}": v for d, v in r.impact.items()},
            "Impact": self.impact,
            "Impact driver(s)": "; ".join(d.replace("_", " ") for d in self.impact_label_drivers),
            "Inherent score": self.inherent_score,
            "Inherent rating": self.inherent_rating,
            "Mapped controls": "; ".join(f"{l.control_id} ({l.relevance})" for l in r.controls),
            "Untested controls relied on": "; ".join(self.untested_controls),
            "Residual basis (headline)": self.basis,
            "Control effectiveness — likelihood": self.ce_likelihood,
            "Control effectiveness — impact": self.ce_impact,
            "Control effectiveness — overall": self.ce_overall,
            "Control effectiveness rating": self.ce_rating,
            "Residual likelihood": self.residual_likelihood,
            "Residual impact": self.residual_impact,
            "Residual score": self.residual_score,
            "Residual rating": self.residual_rating,
            "Residual — demonstrated": self.residual_by_basis["demonstrated"],
            "Residual — prudent (V1)": self.residual_by_basis["prudent"],
            "Residual — asserted": self.residual_by_basis["asserted"],
            "Assurance gap (demonstrated - asserted)": self.assurance_gap,
            "Status if assertions were proven": self.status_by_basis["asserted"],
            "Breach attributable to untested controls": "Yes" if self.breach_due_to_untested else "No",
            "Best-case residual (all controls effective)": self.best_case_residual,
            "Risk appetite (max residual)": self.appetite,
            "Risk tolerance (max residual)": self.tolerance,
            "Appetite level": self.appetite_level,
            "Appetite status": self.appetite_status,
            "Treatment decision": self.treatment_decision,
            "Escalation": self.escalation,
            "Treatment plan due": self.plan_due.isoformat() if self.plan_due else "",
            "Regulatory drivers": "; ".join(self.regulatory_drivers),
            "Weakest controls": "; ".join(self.weakest_controls),
            "Calculation trace": self.calculation_trace,
        }


def _ids(links: list[_Link], credit: float, asserted: bool) -> str:
    if not links:
        return "no controls"
    capped = " [supporting-only cap]" if all(l.relevance == "supporting" for l in links) else ""
    parts = []
    for l in links:
        flag = "*" if l.override is not None else ("^" if not l.ca.tested else "")
        parts.append(f"{l.ca.control.id}:{l.score(credit, asserted):.2f}{flag}({l.relevance[0]})")
    return ", ".join(parts) + capped


def _ce_rating(score: float, m: dict) -> str:
    for t in m["control_effectiveness"]["rating_thresholds"]:
        if score >= t["min_score"]:
            return t["rating"]
    return "Ineffective"


def assess_risk(risk: Risk, ds: Dataset, cas: dict[str, ControlAssessment]) -> RiskAssessment:
    m = ds.methodology
    max_red = m["control_effectiveness"]["max_reduction"]
    basis = m["residual_basis"]
    L = risk.likelihood
    I, drivers = aggregate_impact(risk.impact, m)
    inherent = L * I
    links = _links(risk, ds, cas)
    app = m["risk_appetite"]["categories"][risk.category]

    by_basis, status_by_basis = {}, {}
    for b in ("demonstrated", "prudent", "asserted"):
        credit, asserted = _basis_credit(m, b)
        by_basis[b] = residual_for(risk, ds, links, credit, asserted)
        status_by_basis[b] = appetite_status(by_basis[b]["residual"], app["appetite"], app["tolerance"])
    head = by_basis[basis]
    credit, asserted = _basis_credit(m, basis)
    residual = head["residual"]
    status = status_by_basis[basis]

    lik = [l for l in links if l.component == "likelihood"]
    imp = [l for l in links if l.component == "impact"]

    def _best(component_links):
        if not component_links:
            return 0.0
        if all(l.relevance == "supporting" for l in component_links):
            return m["control_effectiveness"]["supporting_only_factor"]
        return 1.0

    best = round(residual_component(L, _best(lik), max_red) * residual_component(I, _best(imp), max_red), 1)

    res_rating = rating_for(residual, m)
    if status == WITHIN:
        decision, escalation, days = "Accept and monitor", "Risk owner", None
    else:
        pol = m["treatment_policy"][res_rating]
        decision, escalation, days = pol["decision"], pol["escalation"], pol["max_days_to_plan"]
        if status == OUTSIDE:
            escalation = "Board / Risk Committee"
            days = min(days, m["treatment_policy"]["Critical"]["max_days_to_plan"])
    plan_due = ds.as_of + timedelta(days=days) if days else None

    untested = sorted({l.ca.control.id for l in links if not l.ca.tested and l.override is None})
    drivers_req = sorted(r.id for r in ds.requirements if risk.id in r.risks)
    weakest = [
        f"{l.ca.control.id} ({'risk-specific ' if l.override is not None else ''}{l.score(credit, asserted):.2f})"
        for l in sorted(links, key=lambda x: (x.score(credit, asserted), x.ca.control.id))
        if l.score(credit, asserted) < 0.75
    ][:3]
    overrides = [
        f"{l.ca.control.id} set to {l.override:.2f} for this risk: {l.note}" for l in links if l.override is not None
    ]

    trace = (
        f"Basis={basis} (untested credit {credit}). L={L} ({m['likelihood_scale'][L]['label']}); impact dims "
        + ", ".join(f"{k}={v}" for k, v in risk.impact.items())
        + f" -> I={I} via {m['impact_aggregation']}; inherent={L}x{I}={inherent} ({rating_for(inherent, m)}). "
        f"CE_likelihood={head['ce_l']:.2f} from {_ids(lik, credit, asserted)}; "
        f"CE_impact={head['ce_i']:.2f} from {_ids(imp, credit, asserted)}. "
        f"rL=1+({L}-1)x(1-{head['ce_l']:.2f}x{max_red})={head['rL']}; rI=1+({I}-1)x(1-{head['ce_i']:.2f}x{max_red})={head['rI']}; "
        f"residual={head['rL']}x{head['rI']}={residual} ({res_rating}). Appetite {app['appetite']}/tolerance {app['tolerance']} -> {status}. "
        f"Sensitivity: prudent {by_basis['prudent']['residual']}, asserted {by_basis['asserted']['residual']}."
        + (" Overrides: " + " | ".join(overrides) if overrides else "")
        + (" (^ = not demonstrated)" if untested else "")
    )

    ce_all = _weighted(links, m, credit, asserted, cap=False)
    return RiskAssessment(
        risk=risk,
        likelihood=L,
        likelihood_label=m["likelihood_scale"][L]["label"],
        impact=I,
        impact_label_drivers=drivers,
        inherent_score=inherent,
        inherent_rating=rating_for(inherent, m),
        basis=basis,
        ce_likelihood=head["ce_l"],
        ce_impact=head["ce_i"],
        ce_overall=ce_all,
        ce_rating=_ce_rating(ce_all, m),
        residual_likelihood=head["rL"],
        residual_impact=head["rI"],
        residual_score=residual,
        residual_rating=res_rating,
        residual_by_basis={b: v["residual"] for b, v in by_basis.items()},
        status_by_basis=status_by_basis,
        best_case_residual=best,
        appetite=app["appetite"],
        tolerance=app["tolerance"],
        appetite_level=app["level"],
        appetite_status=status,
        breach_due_to_untested=status != WITHIN and status_by_basis["asserted"] == WITHIN,
        untested_controls=untested,
        treatment_decision=decision,
        escalation=escalation,
        plan_due=plan_due,
        regulatory_drivers=drivers_req,
        weakest_controls=weakest,
        calculation_trace=trace,
    )


def assess_risks(ds: Dataset, cas: dict[str, ControlAssessment]) -> list[RiskAssessment]:
    out = [assess_risk(r, ds, cas) for r in ds.risks]
    out.sort(key=lambda a: (-a.residual_score, -a.inherent_score, a.risk.id))
    return out


# --------------------------------------------------------------------------- sensitivity


def credit_sweep(ds: Dataset, cas: dict[str, ControlAssessment]) -> list[dict]:
    """Portfolio view of residual risk as credit for untested controls varies."""
    m = ds.methodology
    rows = []
    for credit in m["sensitivity_untested_credit_steps"]:
        results = []
        for risk in ds.risks:
            app = m["risk_appetite"]["categories"][risk.category]
            res = residual_for(risk, ds, _links(risk, ds, cas), credit)["residual"]
            results.append((res, appetite_status(res, app["appetite"], app["tolerance"])))
        rows.append(
            {
                "Untested-control credit": credit,
                "Average residual": round(sum(r for r, _ in results) / len(results), 2),
                "Total residual": round(sum(r for r, _ in results), 1),
                "Risks above appetite": sum(1 for _, s in results if s != WITHIN),
                "Risks outside tolerance": sum(1 for _, s in results if s == OUTSIDE),
                "Interpretation": {0.0: "Demonstrated (headline)", 0.5: "Prudent (V1)", 1.0: "Asserted"}.get(
                    credit, ""
                ),
            }
        )
    return rows


def testing_priorities(ds: Dataset, cas: dict[str, ControlAssessment]) -> list[dict]:
    """For each untested control: what changes if a test proves it effective
    (asserted credit) instead of the headline (no credit)."""
    m = ds.methodology
    basis_credit, _ = _basis_credit(m, m["residual_basis"])
    rows = []
    for cid, ca in cas.items():
        if ca.tested or ca.scores["asserted"] == 0:  # nothing to prove for a non-implemented control
            continue
        affected = [rk for rk in ds.risks if any(l.control_id == cid and l.score_override is None for l in rk.controls)]
        if not affected:
            continue
        delta, moved, risk_ids = 0.0, [], []
        for rk in affected:
            app = m["risk_appetite"]["categories"][rk.category]
            links = _links(rk, ds, cas)
            base = residual_for(rk, ds, links, basis_credit)["residual"]
            for l in links:
                if l.ca.control.id == cid:
                    l.override = ca.scores["asserted"]  # this control proven at its asserted level
            up = residual_for(rk, ds, links, basis_credit)["residual"]
            delta += base - up
            risk_ids.append(rk.id)
            if (
                appetite_status(base, app["appetite"], app["tolerance"]) != WITHIN
                and appetite_status(up, app["appetite"], app["tolerance"]) == WITHIN
            ):
                moved.append(rk.id)
        rows.append(
            {
                "Control ID": cid,
                "Control": ca.control.name,
                "Key control": "Yes" if ca.key_control else "No",
                "Assessed effectiveness": ca.assessed_effectiveness,
                "Asserted score if proven": ca.scores["asserted"],
                "Risks relying on it": "; ".join(risk_ids),
                "Residual reduction if proven (sum)": round(delta, 2),
                "Risks brought within appetite": "; ".join(moved),
                "Downside if test fails": "None vs headline (headline already gives no credit)",
            }
        )
    rows.sort(
        key=lambda r: (
            -len([x for x in r["Risks brought within appetite"].split("; ") if x]),
            -r["Residual reduction if proven (sum)"],
            r["Control ID"],
        )
    )
    for i, r in enumerate(rows, 1):
        r["Testing priority"] = i
    return rows


def heat_map(ras: list[RiskAssessment], residual: bool) -> list[list[list[str]]]:
    """5x5 grid [impact-1][likelihood-1] -> risk IDs. Residual positions are
    rounded half-up to the nearest whole level for plotting only."""
    grid = [[[] for _ in range(5)] for _ in range(5)]
    for ra in ras:
        if residual:
            li = int(half_up(ra.residual_likelihood))
            im = int(half_up(ra.residual_impact))
        else:
            li, im = ra.likelihood, ra.impact
        grid[im - 1][li - 1].append(ra.risk.id)
    return grid
