"""
Recommendation Agent — RAG over carrier product catalog + carrier API tools.
Input: score result + user profile  →  Output: top 3 ranked product recommendations
"""
import json
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

from api.tools.ladder import get_ladder_quote
from api.tools.bestow import get_bestow_quote
from api.tools.trust_and_will import get_will_trust_link
from api.tools.capitalize import check_forgotten_401k
from api.db.client import get_product_embeddings
from api.settings import llm_available
from api.agents.needs import assess_needs
from api.agents.suitability import evaluate as evaluate_suitability
from api.observability import trace_agent, get_langgraph_config


class RecommendationState(TypedDict):
    user_id: str
    score: int
    gaps: list[dict]
    life_stage: str
    income_band: str
    state: str
    coverage_amount: str
    retirement_status: str
    answers: dict                # full quiz answers, used by suitability rules
    candidate_products: list[dict]
    excluded_products: list[dict]
    raw_recommendations: list[dict]
    final_recommendations: list[dict]


TOOLS = [get_ladder_quote, get_bestow_quote, get_will_trust_link, check_forgotten_401k]
TOOL_MAP = {t.name: t for t in TOOLS}


def fetch_candidate_products(state: RecommendationState) -> RecommendationState:
    """
    Suitability first: only products that pass the rules in
    api/agents/suitability.py can become candidates. Each keeps its reason
    so the compliance audit log shows why it was shown (or not).
    """
    answers = state.get("answers") or {
        "life_stage": state["life_stage"],
        "income_band": state["income_band"],
        "coverage_amount": state["coverage_amount"],
        "retirement": state["retirement_status"],
    }
    result = evaluate_suitability(answers)
    gaps_by_type = {g["type"]: g for g in state["gaps"]}
    gap_for = {
        "term_life": ("life_insurance", "coverage_amount", "mortgage"),
        "final_expense": ("final_expense", "life_insurance"),
        "iul": ("life_insurance", "coverage_amount"),
        "401k_rollover": ("401k_rollover", "retirement"),
        "will_trust": ("estate",),
    }
    candidates = []
    for e in result["eligible"]:
        gap = next((gaps_by_type[t] for t in gap_for.get(e["product_type"], ()) if t in gaps_by_type), None)
        candidates.append({"product_type": e["product_type"], "gap": gap, "suitability_reason": e["reason"]})

    state["candidate_products"] = candidates[:3]
    state["excluded_products"] = result["excluded"]
    return state


async def call_carrier_tools(state: RecommendationState) -> RecommendationState:
    """Call carrier APIs for real quotes on relevant products."""
    recs = []
    for candidate in state["candidate_products"]:
        pt = candidate["product_type"]
        try:
            if pt == "term_life":
                needs = assess_needs(state.get("answers") or {})
                quote = await get_ladder_quote.ainvoke({
                    "income_band": state["income_band"],
                    "state": state["state"],
                    "life_stage": state["life_stage"],
                    "coverage": needs.coverage_gap_usd or None,
                    "age_band": (state.get("answers") or {}).get("age_band"),
                })
                recs.append({**candidate, "carrier": "Compare carriers", "quote": quote,
                              "cta_url": quote["apply_url"]})
            elif pt == "will_trust":
                link = await get_will_trust_link.ainvoke({"state": state["state"]})
                recs.append({**candidate, "carrier": "Trust & Will", "quote": link,
                              "cta_url": link.get("affiliate_url", "https://trustandwill.com")})
            elif pt == "401k_rollover":
                result = await check_forgotten_401k.ainvoke({"income_band": state["income_band"]})
                recs.append({**candidate, "carrier": "Capitalize", "quote": result,
                              "cta_url": "https://hicapitalize.com"})
            elif pt == "final_expense":
                recs.append({**candidate, "carrier": "Compare carriers", "quote": {},
                              "cta_url": "/quotes?product=final_expense&coverage=15000"})
            else:
                recs.append({**candidate, "carrier": "Multiple Carriers", "quote": {},
                              "cta_url": "#"})
        except Exception:
            recs.append({**candidate, "carrier": "Multiple Carriers", "quote": {}, "cta_url": "#"})

    state["raw_recommendations"] = recs
    return state


PRODUCT_COPY = {
    "term_life": ("Protect your family's income", "Term life replaces your income for a set number of years if you pass away.", "See term life options"),
    "iul": ("Life insurance with cash value", "Life insurance with cash value linked to an index. Not an investment.", "Learn about IUL"),
    "final_expense": ("Cover final expenses", "A small whole life policy that covers funeral and end-of-life costs.", "See final expense options"),
    "401k_rollover": ("Consolidate old retirement accounts", "Old 401(k)s from past jobs can be rolled into one IRA you control.", "Check for old 401(k)s"),
    "will_trust": ("Get a will in about 15 minutes", "An online will or trust names who gets what and who cares for your kids.", "Start your will"),
}


def _rule_based_recs(raw: list[dict]) -> list[dict]:
    recs = []
    for i, r in enumerate(raw[:3]):
        headline, body, cta = PRODUCT_COPY.get(r["product_type"], ("Close this gap", "", "Learn more"))
        recs.append({
            "id": f"rec_{i+1}", "rank": i + 1,
            "product_type": r["product_type"], "carrier": r.get("carrier"),
            "headline": headline, "body": body,
            "cta_label": cta, "cta_url": r.get("cta_url", "#"),
            "quote": r.get("quote", {}),
            "suitability_reason": r.get("suitability_reason"),
        })
    return recs


async def rank_and_format(state: RecommendationState) -> RecommendationState:
    if not llm_available():
        state["final_recommendations"] = _rule_based_recs(state["raw_recommendations"])
        return state
    llm = ChatAnthropic(model="claude-sonnet-4-6", max_tokens=1500)

    context = {
        "score": state["score"],
        "gaps": state["gaps"],
        "life_stage": state["life_stage"],
        "income_band": state["income_band"],
        "candidates": state["raw_recommendations"],
    }

    messages = [
        SystemMessage(content=(
            "You are a licensed financial protection advisor AI. "
            "Given the user's gaps and candidate products, generate top 3 ranked recommendations. "
            "For each recommendation output JSON with fields: "
            "product_type, carrier, headline (max 12 words), body (max 40 words), "
            "cta_label, cta_url, approval_odds (High/Medium/Low), estimated_savings_label. "
            "Be specific and personal. No financial guarantees. "
            "Use ONLY the candidate products given, in any order; never add other products. "
            "Never call IUL an investment. Output JSON array only."
        )),
        HumanMessage(content=json.dumps(context))
    ]

    try:
        response = llm.invoke(messages)
        recs = json.loads(response.content)
        allowed = {c["product_type"]: c for c in state["raw_recommendations"]}
        recs = [r for r in recs if r.get("product_type") in allowed]     # suitability is final
        if not recs:
            raise ValueError("ranker returned no suitable products")
        for i, rec in enumerate(recs[:3]):
            rec["suitability_reason"] = allowed[rec["product_type"]].get("suitability_reason")
            rec["rank"] = i + 1
            rec["id"] = f"rec_{i+1}"
        state["final_recommendations"] = recs[:3]
    except Exception:
        state["final_recommendations"] = _rule_based_recs(state["raw_recommendations"])
    return state


def build_recommendation_agent():
    graph = StateGraph(RecommendationState)
    graph.add_node("fetch_candidates", fetch_candidate_products)
    graph.add_node("call_carrier_tools", call_carrier_tools)
    graph.add_node("rank_and_format", rank_and_format)

    graph.set_entry_point("fetch_candidates")
    graph.add_edge("fetch_candidates", "call_carrier_tools")
    graph.add_edge("call_carrier_tools", "rank_and_format")
    graph.add_edge("rank_and_format", END)

    return graph.compile()


recommendation_agent = build_recommendation_agent()


@trace_agent("recommendation_agent")
async def run_recommendation_agent(
    user_id: str,
    score: int,
    gaps: list[dict],
    life_stage: str,
    income_band: str,
    state: str,
    coverage_amount: str,
    retirement_status: str,
    answers: dict | None = None,
) -> dict:
    initial: RecommendationState = {
        "user_id": user_id,
        "score": score,
        "gaps": gaps,
        "life_stage": life_stage,
        "income_band": income_band,
        "state": state,
        "coverage_amount": coverage_amount,
        "retirement_status": retirement_status,
        "answers": answers or {},
        "candidate_products": [],
        "excluded_products": [],
        "raw_recommendations": [],
        "final_recommendations": [],
    }
    config = get_langgraph_config(user_id=user_id)
    return await recommendation_agent.ainvoke(initial, config=config)
