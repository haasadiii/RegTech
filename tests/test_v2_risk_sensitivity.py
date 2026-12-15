"""V2 residual-risk bases and sensitivity analysis."""

from regtech.engine import assess_dataset


def test_basis_ordering(result):
    for ra in result.risks:
        d, p, a = (ra.residual_by_basis[b] for b in ("demonstrated", "prudent", "asserted"))
        assert d >= p >= a, ra.risk.id


def test_fully_tested_risk_has_no_assurance_gap(result):
    r01 = next(r for r in result.risks if r.risk.id == "R-01")
    assert not r01.untested_controls and r01.assurance_gap == 0


def test_breach_due_to_untested_flag(result):
    for ra in result.risks:
        expected = ra.appetite_status != "Within appetite" and ra.status_by_basis["asserted"] == "Within appetite"
        assert ra.breach_due_to_untested == expected
    assert {r.risk.id for r in result.risks if r.breach_due_to_untested} == {"R-06", "R-07", "R-17"}


def test_credit_sweep_is_monotonic(result):
    avgs = [row["Average residual"] for row in result.sensitivity]
    breaches = [row["Risks above appetite"] for row in result.sensitivity]
    assert avgs == sorted(avgs, reverse=True)
    assert breaches == sorted(breaches, reverse=True)
    assert result.sensitivity[0]["Average residual"] == result.kpis()["avg_residual"]


def test_testing_priorities_only_untested_controls(result):
    assert result.testing_priorities
    for row in result.testing_priorities:
        assert not result.controls[row["Control ID"]].tested
        assert row["Residual reduction if proven (sum)"] >= 0
    assert [r["Testing priority"] for r in result.testing_priorities] == list(
        range(1, len(result.testing_priorities) + 1)
    )


def test_headline_basis_is_configurable(ds):
    ds.methodology["residual_basis"] = "asserted"
    res = assess_dataset(ds)
    assert all(ra.residual_score == ra.residual_by_basis["asserted"] for ra in res.risks)
    assert res.kpis()["risks_above_appetite"] == 7


def test_prudent_basis_reproduces_v1_residuals(result):
    import json
    from pathlib import Path

    v1 = json.loads((Path(__file__).parent / "fixtures" / "v1_reference.json").read_text())["risks"]
    for ra in result.risks:
        assert ra.residual_by_basis["prudent"] == v1[ra.risk.id]["residual"], ra.risk.id
