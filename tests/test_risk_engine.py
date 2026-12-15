"""Unit and property tests for the ICT risk assessment engine."""

import pytest

from regtech.engine import assess_dataset
from regtech.risk import (
    ABOVE,
    OUTSIDE,
    WITHIN,
    aggregate_impact,
    rating_for,
    residual_component,
)


@pytest.mark.parametrize(
    "score,expected",
    [
        (1, "Low"),
        (4, "Low"),
        (4.1, "Moderate"),
        (9, "Moderate"),
        (9.01, "High"),
        (14, "High"),
        (14.5, "Critical"),
        (25, "Critical"),
    ],
)
def test_rating_band_boundaries(base_ds, score, expected):
    assert rating_for(score, base_ds.methodology) == expected


def test_impact_aggregation_max_and_weighted(ds):
    impact = {"financial": 2, "operational": 5, "regulatory": 3, "data_protection": 1, "reputational": 2}
    assert aggregate_impact(impact, ds.methodology) == (5, ["operational"])
    ds.methodology["impact_aggregation"] = "weighted_mean"
    # 0.2*2 + 0.25*5 + 0.25*3 + 0.15*1 + 0.15*2 = 2.85 -> 3 (half-up)
    assert aggregate_impact(impact, ds.methodology)[0] == 3


def test_residual_component_bounds():
    assert residual_component(5, 0.0, 0.8) == 5  # no controls -> unchanged
    assert residual_component(5, 1.0, 0.8) == pytest.approx(1.8)  # floor = 1 + 4 x 0.2
    assert residual_component(1, 1.0, 0.8) == 1  # cannot go below 1
    for lvl in range(1, 6):
        for ce in (0, 0.25, 0.5, 0.75, 1):
            assert 1 <= residual_component(lvl, ce, 0.8) <= lvl


def test_residual_never_exceeds_inherent(result):
    for ra in result.risks:
        assert 1 <= ra.residual_score <= ra.inherent_score + 1e-9, ra.risk.id
        assert ra.best_case_residual <= ra.residual_score + 1e-9, ra.risk.id


def test_inherent_is_likelihood_times_impact(result):
    for ra in result.risks:
        assert ra.inherent_score == ra.likelihood * ra.impact
        assert ra.impact == max(ra.risk.impact.values())  # default aggregation = max


def test_supporting_only_cap_applies(result, base_ds):
    """R-13's impact is mitigated only by supporting controls -> capped x0.5."""
    r13 = next(r for r in result.risks if r.risk.id == "R-13")
    scores = [result.controls[c].score for c in ("CTL-CLD-02", "CTL-BCM-01", "CTL-TPR-04")]
    expected = round(sum(scores) / 3 * base_ds.methodology["control_effectiveness"]["supporting_only_factor"], 4)
    assert r13.ce_impact == pytest.approx(expected)
    assert "[supporting-only cap]" in r13.calculation_trace


def test_risk_specific_override_is_used_and_traced(result):
    r20 = next(r for r in result.risks if r.risk.id == "R-20")
    assert "CTL-SEC-03:0.00*" in r20.calculation_trace
    assert "Overrides:" in r20.calculation_trace


def test_better_controls_never_increase_residual(ds):
    before = {r.risk.id: r.residual_score for r in assess_dataset(ds).risks}
    for c in ds.controls.values():
        c.implementation_status, c.design_effectiveness, c.operating_effectiveness = (
            "Implemented",
            "Effective",
            "Effective",
        )
        if c.last_test_date is None:
            c.last_test_date = ds.as_of
    after = {r.risk.id: r.residual_score for r in assess_dataset(ds).risks}
    for rid in before:
        assert after[rid] <= before[rid], rid


def test_appetite_status_and_escalation(ds):
    # Tighten the Third-party ICT appetite so R-13 (residual 8.6) breaches tolerance.
    ds.methodology["risk_appetite"]["categories"]["Third-party ICT"].update(appetite=3, tolerance=5)
    res = assess_dataset(ds)
    r13 = next(r for r in res.risks if r.risk.id == "R-13")
    assert r13.appetite_status == OUTSIDE
    assert r13.escalation == "Board / Risk Committee"
    assert (r13.plan_due - ds.as_of).days <= ds.methodology["treatment_policy"]["Critical"]["max_days_to_plan"]


def test_within_appetite_means_accept(result):
    for ra in result.risks:
        if ra.appetite_status == WITHIN:
            assert ra.residual_score <= ra.appetite
            assert ra.treatment_decision == "Accept and monitor" and ra.plan_due is None
        elif ra.appetite_status == ABOVE:
            assert ra.appetite < ra.residual_score <= ra.tolerance
            assert ra.plan_due is not None


def test_heat_maps_place_every_risk_once(result):
    for name, grid in result.heat_maps().items():
        ids = [rid for row in grid for cell in row for rid in cell]
        assert sorted(ids) == sorted(r.risk.id for r in result.risks), name


def test_all_nine_risk_categories_covered(result):
    expected = {
        "Cybersecurity",
        "Operational",
        "Cloud security",
        "Data privacy",
        "AI governance",
        "Third-party ICT",
        "Access management",
        "Business continuity",
        "Information security",
    }
    assert {r.risk.category for r in result.risks} == expected
