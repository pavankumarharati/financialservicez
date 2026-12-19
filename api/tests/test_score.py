import asyncio
import pytest

from api.agents.score_agent import (
    calculate_dimensions, compute_total_score, identify_gaps, run_score_agent,
)

BEST = dict(life_stage="single_no_deps", income_band="75k_150k", life_insurance="both",
            coverage_amount="more_than_10x", mortgage_debt="no_debt", retirement="on_track",
            estate_planning="yes_current", email="a@example.com", state="CA")
WORST = dict(life_stage="single_parent", income_band="under_40k", life_insurance="none",
             coverage_amount="unknown", mortgage_debt="both", retirement="nothing",
             estate_planning="what_is_it", email="b@example.com", state="CA")


def score(answers):
    state = {"answers": answers}
    for step in (calculate_dimensions, compute_total_score, identify_gaps):
        state = step(state)
    return state


def test_best_answers_score_850():
    s = score(BEST)
    assert s["score"] == 850
    assert s["label"] == "Fully Optimized"
    assert s["gaps"] == []


def test_worst_answers_score_low_with_critical_gaps():
    s = score(WORST)
    assert s["score"] == 20
    assert s["label"] == "Critical Risk"
    types = [g["type"] for g in s["gaps"]]
    assert {"life_insurance", "mortgage", "retirement", "estate"} <= set(types)
    assert s["gaps"][0]["severity"] == "critical"


def test_dimension_caps_match_blueprint():
    s = score(BEST)
    assert s["life_insurance_pts"] == 250
    assert s["mortgage_debt_pts"] == 200
    assert s["retirement_pts"] == 200
    assert s["estate_planning_pts"] == 150
    assert s["life_stage_pts"] == 50


@pytest.mark.parametrize("coverage,expected", [
    ("less_than_1x", 0), ("1_to_5x", 20), ("5_to_10x", 80), ("more_than_10x", 100), ("unknown", 30),
])
def test_coverage_adjusts_employer_only(coverage, expected):
    s = score({**BEST, "life_insurance": "employer_only", "coverage_amount": coverage})
    assert s["life_insurance_pts"] == expected


def test_coverage_ignored_without_insurance():
    s = score({**BEST, "life_insurance": "none", "coverage_amount": "more_than_10x"})
    assert s["life_insurance_pts"] == 0


def test_forgotten_401k_gap():
    s = score({**BEST, "retirement": "forgotten_401k"})
    assert any(g["type"] == "401k_rollover" for g in s["gaps"])


def test_score_always_within_range():
    import itertools
    from api.models import quiz as q
    for li, cov, mort, ret, est, stage in itertools.product(
        q.LifeInsuranceStatus, q.CoverageAmount, q.MortgageDebt,
        q.RetirementStatus, q.EstatePlanning, q.LifeStage,
    ):
        s = score({**BEST, "life_insurance": li.value, "coverage_amount": cov.value,
                   "mortgage_debt": mort.value, "retirement": ret.value,
                   "estate_planning": est.value, "life_stage": stage.value})
        assert 0 <= s["score"] <= 850
        assert s["label"]


def test_run_score_agent_offline_has_disclaimer():
    result = asyncio.run(run_score_agent(WORST))
    assert result["score"] == 20
    assert "For informational and educational purposes only." in result["gap_analysis"]
