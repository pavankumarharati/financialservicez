import asyncio
import itertools

from api.agents.suitability import evaluate, eligible_types
from api.agents.recommendation_agent import run_recommendation_agent
from api.models import quiz as q

BASE = dict(life_stage="has_kids", income_band="150k_300k", life_insurance="personal_only",
            coverage_amount="5_to_10x", mortgage_debt="mortgage_only", retirement="on_track",
            estate_planning="yes_current", email="a@example.com", state="CA", age_band="30_44")

SINGLE_RENTER = dict(life_stage="single_no_deps", income_band="40k_75k", life_insurance="none",
                     coverage_amount="unknown", mortgage_debt="renting", retirement="contributing_behind",
                     estate_planning="no_not_priority", email="b@example.com", state="TX", age_band="under_30")


def test_single_renter_gets_no_life_insurance_pitch():
    types = eligible_types(SINGLE_RENTER)
    assert "iul" not in types
    assert "term_life" not in types
    assert types == {"will_trust"}


def test_high_earner_parent_maxing_401k_may_see_iul_after_term():
    result = evaluate(BASE)
    order = [e["product_type"] for e in result["eligible"]]
    assert "iul" in order and "term_life" in order
    assert order.index("term_life") < order.index("iul")


def test_iul_blocked_until_retirement_is_maxed():
    result = evaluate({**BASE, "retirement": "contributing_behind"})
    iul = next(e for e in result["excluded"] if e["product_type"] == "iul")
    assert "401(k)" in iul["reason"]


def test_iul_never_suggested_under_150k_or_without_dependents_or_age():
    for income, stage, age, ret in itertools.product(
        [i.value for i in q.IncomeBand], [s.value for s in q.LifeStage],
        [None, *[a.value for a in q.AgeBand]], [r.value for r in q.RetirementStatus],
    ):
        types = eligible_types({**BASE, "income_band": income, "life_stage": stage,
                                "age_band": age, "retirement": ret})
        if "iul" in types:
            assert income in ("150k_300k", "over_300k")
            assert stage not in ("single_no_deps", "empty_nester")
            assert age in ("30_44", "45_54")
            assert ret == "on_track"


def test_fully_covered_parent_not_sold_more_term():
    types = eligible_types({**BASE, "coverage_amount": "more_than_10x", "mortgage_debt": "no_debt"})
    assert "term_life" not in types


def test_senior_without_policy_gets_final_expense_not_term():
    types = eligible_types({**SINGLE_RENTER, "life_stage": "empty_nester", "age_band": "65_plus",
                            "income_band": "under_40k"})
    assert "final_expense" in types
    assert "term_life" not in types


def test_will_not_pushed_when_estate_plan_current():
    assert "will_trust" not in eligible_types(BASE)


def test_every_decision_has_a_reason():
    result = evaluate(SINGLE_RENTER)
    for item in result["eligible"] + result["excluded"]:
        assert item["reason"]


def test_recommendation_agent_only_returns_suitable_products():
    for answers in (BASE, SINGLE_RENTER, {**BASE, "retirement": "forgotten_401k"}):
        result = asyncio.run(run_recommendation_agent(
            user_id="u", score=500, gaps=[], life_stage=answers["life_stage"],
            income_band=answers["income_band"], state=answers["state"],
            coverage_amount=answers["coverage_amount"], retirement_status=answers["retirement"],
            answers=answers,
        ))
        allowed = eligible_types(answers)
        recs = result["final_recommendations"]
        assert recs, answers
        assert {r["product_type"] for r in recs} <= allowed
        assert all(r.get("suitability_reason") for r in recs)
