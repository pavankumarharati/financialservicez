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
    candidate_products: list[dict]
    raw_recommendations: list[dict]
    final_recommendations: list[dict]


TOOLS = [get_ladder_quote, get_bestow_quote, get_will_trust_link, check_forgotten_401k]
TOOL_MAP = {t.name: t for t in TOOLS}


def fetch_candidate_products(state: RecommendationState) -> RecommendationState:
    """RAG: embed the user's gap profile and retrieve matching products."""
    gap_types = [g["type"] for g in state["gaps"]]
    query = (
        f"User in {state['state']} with {state['life_stage']} life stage, "
        f"income {state['income_band']}, gaps: {', '.join(gap_types)}"
    )

    # In production: embed query → pgvector similarity search
    # For MVP: rule-based product selection based on gap types
    candidates = []
    priority_map = {
        "life_insurance": ["term_life", "iul"],
        "coverage_amount": ["term_life"],
        "mortgage": ["term_life", "final_expense"],
        "401k_rollover": ["401k_rollover"],
        "retirement": ["401k_rollover"],
        "estate": ["will_trust"],
    }

    seen_types = set()
    for gap in state["gaps"]:
        for product_type in priority_map.get(gap["type"], []):
            if product_type not in seen_types:
                seen_types.add(product_type)
                candidates.append({"product_type": product_type, "gap": gap})

    # Always include will/trust — zero license, instant commission
    if "will_trust" not in seen_types:
        candidates.append({"product_type": "will_trust", "gap": {"type": "estate", "severity": "warning"}})

    state["candidate_products"] = candidates[:5]
    return state


async def call_carrier_tools(state: RecommendationState) -> RecommendationState:
    """Call carrier APIs for real quotes on relevant products."""
    recs = []
    for candidate in state["candidate_products"]:
        pt = candidate["product_type"]
        try:
            if pt == "term_life":
                quote = await get_ladder_quote.ainvoke({
                    "income_band": state["income_band"],
                    "state": state["state"],
                    "life_stage": state["life_stage"],
                })
                recs.append({**candidate, "carrier": "Ladder Life", "quote": quote,
                              "cta_url": quote.get("apply_url", "https://ladderlife.com")})
            elif pt == "will_trust":
                link = await get_will_trust_link.ainvoke({"state": state["state"]})
                recs.append({**candidate, "carrier": "Trust & Will", "quote": link,
                              "cta_url": link.get("affiliate_url", "https://trustandwill.com")})
            elif pt == "401k_rollover":
                result = await check_forgotten_401k.ainvoke({"income_band": state["income_band"]})
                recs.append({**candidate, "carrier": "Capitalize", "quote": result,
                              "cta_url": "https://hicapitalize.com"})
            else:
                recs.append({**candidate, "carrier": "Multiple Carriers", "quote": {},
                              "cta_url": "#"})
        except Exception:
            recs.append({**candidate, "carrier": "Multiple Carriers", "quote": {}, "cta_url": "#"})

    state["raw_recommendations"] = recs
    return state


async def rank_and_format(state: RecommendationState) -> RecommendationState:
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
            "Be specific and personal. No financial guarantees. Output JSON array only."
        )),
        HumanMessage(content=json.dumps(context))
    ]

    response = llm.invoke(messages)
    try:
        recs = json.loads(response.content)
        for i, rec in enumerate(recs[:3]):
            rec["rank"] = i + 1
            rec["id"] = f"rec_{i+1}"
        state["final_recommendations"] = recs[:3]
    except Exception:
        state["final_recommendations"] = state["raw_recommendations"][:3]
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
        "candidate_products": [],
        "raw_recommendations": [],
        "final_recommendations": [],
    }
    config = get_langgraph_config(user_id=user_id)
    return await recommendation_agent.ainvoke(initial, config=config)
