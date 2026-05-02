"""
Life Event Agent — Paperclip heartbeat agent.
Wakes daily, checks Plaid webhooks for life events, re-scores affected users.
"""
from typing import TypedDict
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage
import json

from api.db.client import get_supabase
from api.agents.score_agent import run_score_agent
from api.agents.compliance_agent import run_compliance_agent
from api.observability import trace_agent, get_langgraph_config


LIFE_EVENT_TRIGGERS = {
    "AUTH": None,                           # ignore auth events
    "TRANSACTIONS": "spending_change",
    "ITEM": "account_change",              # job change indicator
    "ASSETS": "asset_change",
    "LIABILITIES": "new_mortgage",         # new mortgage
    "INVESTMENTS": "retirement_change",
    "INCOME": "income_change",
}

CRITICAL_PATTERNS = {
    "new_mortgage": {"keyword": "mortgage", "product_push": "term_life"},
    "job_change": {"keyword": "direct deposit", "product_push": "term_life"},
    "large_deposit": {"keyword": "large_deposit", "product_push": "401k_rollover"},
    "retirement_activity": {"keyword": "401k", "product_push": "401k_rollover"},
}


class LifeEventState(TypedDict):
    webhook_payload: dict
    user_id: str
    event_type: str
    event_detected: bool
    event_severity: str
    rescore_needed: bool
    new_score: dict
    notification_message: str


def classify_event(state: LifeEventState) -> LifeEventState:
    llm = ChatAnthropic(model="claude-haiku-4-5-20251001", max_tokens=200)
    payload_text = json.dumps(state["webhook_payload"])[:1500]

    messages = [
        SystemMessage(content=(
            "Classify this Plaid webhook payload as a life event. "
            "Output JSON: {\"event_type\": \"new_mortgage|job_change|new_baby|large_deposit|retirement_activity|none\", "
            "\"severity\": \"critical|warning|none\", \"rescore\": true/false}"
        )),
        HumanMessage(content=payload_text)
    ]

    try:
        response = llm.invoke(messages)
        result = json.loads(response.content)
        state["event_type"] = result.get("event_type", "none")
        state["event_severity"] = result.get("severity", "none")
        state["rescore_needed"] = result.get("rescore", False)
        state["event_detected"] = state["event_type"] != "none"
    except Exception:
        state["event_detected"] = False
        state["rescore_needed"] = False
    return state


async def save_and_rescore(state: LifeEventState) -> LifeEventState:
    if not state["rescore_needed"]:
        return state

    sb = get_supabase()

    # Save life event
    sb.table("life_events").insert({
        "user_id": state["user_id"],
        "event_type": state["event_type"],
        "source": "plaid",
        "raw_data": state["webhook_payload"],
        "processed": True,
    }).execute()

    # Get user's last quiz answers and re-run score
    last_score = sb.table("protection_scores").select("quiz_answers").eq(
        "user_id", state["user_id"]
    ).order("created_at", desc=True).limit(1).execute()

    if last_score.data:
        answers = last_score.data[0]["quiz_answers"]
        new_score = await run_score_agent(answers)
        state["new_score"] = new_score
    return state


def generate_notification(state: LifeEventState) -> LifeEventState:
    if not state["event_detected"]:
        state["notification_message"] = ""
        return state

    event_messages = {
        "new_mortgage": "New mortgage detected. Your Protection Score may need updating — your family needs mortgage protection coverage.",
        "job_change": "Income change detected. Your employer-provided life insurance may no longer cover you. Check your Protection Score.",
        "large_deposit": "Large deposit detected. You may have a forgotten 401(k) — we found an opportunity to recover retirement savings.",
        "retirement_activity": "Retirement account activity detected. Your Protection Score has been updated.",
    }

    state["notification_message"] = event_messages.get(
        state["event_type"],
        "A life event was detected. Your Protection Score has been updated."
    )
    return state


def build_life_event_agent():
    graph = StateGraph(LifeEventState)
    graph.add_node("classify_event", classify_event)
    graph.add_node("save_and_rescore", save_and_rescore)
    graph.add_node("generate_notification", generate_notification)

    graph.set_entry_point("classify_event")
    graph.add_edge("classify_event", "save_and_rescore")
    graph.add_edge("save_and_rescore", "generate_notification")
    graph.add_edge("generate_notification", END)

    return graph.compile()


life_event_agent = build_life_event_agent()


@trace_agent("life_event_agent")
async def run_life_event_agent(user_id: str, webhook_payload: dict) -> dict:
    state: LifeEventState = {
        "webhook_payload": webhook_payload,
        "user_id": user_id,
        "event_type": "",
        "event_detected": False,
        "event_severity": "none",
        "rescore_needed": False,
        "new_score": {},
        "notification_message": "",
    }
    config = get_langgraph_config(user_id=user_id)
    return await life_event_agent.ainvoke(state, config=config)
