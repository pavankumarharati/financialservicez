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


def test_single_renter_without_insurance_has_no_life_insurance_gap():
    s = score({**BEST, "life_insurance": "none", "coverage_amount": "unknown",
               "mortgage_debt": "renting", "income_band": "40k_75k"})
    assert s["life_insurance_pts"] == 225          # only final expenses missing
    assert not any(g["type"] in ("life_insurance", "coverage_amount", "mortgage") for g in s["gaps"])


def test_parent_with_mortgage_and_small_employer_cover():
    s = score({**BEST, "life_stage": "has_kids", "life_insurance": "employer_only",
               "coverage_amount": "1_to_5x", "mortgage_debt": "mortgage_only",
               "age_band": "30_44"})
    n = s["needs"]
    assert n["need_multiple"] == 13.0               # 10 years income + 3x for the mortgage
    assert n["coverage_ratio"] < 0.5
    assert s["life_insurance_pts"] == round(250 * n["coverage_ratio"]) - 25
    types = {g["type"]: g["severity"] for g in s["gaps"]}
    assert types["coverage_amount"] == "critical"
    assert types["mortgage"] == "critical"
    assert "life_insurance" in types                # employer-only portability warning


def test_more_cover_means_higher_score_for_parents():
    pts = []
    for cov in ("less_than_1x", "1_to_5x", "5_to_10x", "more_than_10x"):
        pts.append(score({**BEST, "life_stage": "has_kids", "life_insurance": "personal_only",
                          "coverage_amount": cov})["life_insurance_pts"])
    assert pts == sorted(pts) and pts[0] < pts[-1]


def test_older_people_need_less_income_replacement():
    young = score({**BEST, "life_stage": "has_kids", "age_band": "30_44"})["needs"]["need_multiple"]
    older = score({**BEST, "life_stage": "has_kids", "age_band": "55_64"})["needs"]["need_multiple"]
    assert older < young


def test_dependents_count_overrides_life_stage_default():
    s = score({**BEST, "life_stage": "has_kids", "dependents": 4, "life_insurance": "none"})
    assert s["needs"]["need_multiple"] == 12.0      # 10 + 1 per child beyond two


def test_retirement_scored_by_age():
    young = score({**BEST, "retirement": "barely_started", "age_band": "under_30"})["retirement_pts"]
    older = score({**BEST, "retirement": "barely_started", "age_band": "55_64"})["retirement_pts"]
    assert young > older


def test_forgotten_401k_gap():
    s = score({**BEST, "retirement": "forgotten_401k"})
    assert any(g["type"] == "401k_rollover" for g in s["gaps"])


def test_score_always_within_range():
    import itertools
    from api.models import quiz as q
    for li, cov, mort, ret, stage, age in itertools.product(
        q.LifeInsuranceStatus, q.CoverageAmount, q.MortgageDebt,
        q.RetirementStatus, q.LifeStage, [None, *[a.value for a in q.AgeBand]],
    ):
        s = score({**BEST, "life_insurance": li.value, "coverage_amount": cov.value,
                   "mortgage_debt": mort.value, "retirement": ret.value,
                   "life_stage": stage.value, "age_band": age})
        assert 0 <= s["score"] <= 850
        assert s["label"]


def test_run_score_agent_offline_has_disclaimer():
    result = asyncio.run(run_score_agent(WORST))
    assert result["score"] == 20
    assert "For informational and educational purposes only." in result["gap_analysis"]
