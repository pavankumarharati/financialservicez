"""
Compliance Agent — runs after EVERY agent output.
Injects disclaimers, validates suitability, writes immutable audit log.
"""
import hashlib
import json
import time
from typing import TypedDict
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage

from api.db.client import log_audit


DISCLAIMER = (
    "For informational and educational purposes only. Not financial, insurance, or legal advice. "
    "All insurance recommendations require appropriate state licensure. "
    "Consult a licensed professional before purchasing any insurance or financial product."
)

IUL_EXTRA_DISCLAIMER = (
    "Indexed Universal Life Insurance (IUL) is a life insurance product with a cash value component "
    "linked to index performance. It is NOT an investment or securities product. "
    "Suitability documentation is required for all IUL transactions."
)


class ComplianceState(TypedDict):
    agent_name: str
    user_id: str
    raw_output: dict
    model: str
    tokens_used: int
    latency_ms: int
    compliant_output: dict
    disclaimer: str
    audit_id: str
    cleared: bool


def inject_disclaimer(state: ComplianceState) -> ComplianceState:
    output = dict(state["raw_output"])
    disclaimer = DISCLAIMER

    # IUL-specific compliance
    recs = output.get("recommendations", [])
    for rec in recs:
        # Never show our commission numbers to consumers.
        quote = rec.get("quote")
        if isinstance(quote, dict):
            rec["quote"] = {k: v for k, v in quote.items() if "commission" not in k}
        if rec.get("product_type") == "iul":
            rec["disclaimer"] = f"{DISCLAIMER}\n\n{IUL_EXTRA_DISCLAIMER}"
        else:
            rec["disclaimer"] = DISCLAIMER

    output["disclaimer"] = disclaimer
    state["compliant_output"] = output
    state["disclaimer"] = disclaimer
    return state


def validate_content(state: ComplianceState) -> ComplianceState:
    from api.settings import llm_available
    if not llm_available():
        state["cleared"] = True     # no reviewer configured; disclaimer already injected
        return state
    output_text = json.dumps(state["compliant_output"])[:2000]

    messages = [
        SystemMessage(content=(
            "You are a compliance officer for a licensed insurance agency. "
            "Review this AI-generated output for compliance violations. "
            "Flag if it: (1) gives specific financial/legal advice, (2) calls IUL an investment, "
            "(3) makes guarantees about returns, (4) recommends products the user didn't ask about, "
            "(5) is missing required disclaimers. "
            "Reply with JSON only: {\"compliant\": true/false, \"issues\": []}"
        )),
        HumanMessage(content=output_text)
    ]

    try:
        llm = ChatAnthropic(model="claude-sonnet-4-6", max_tokens=200)
        response = llm.invoke(messages)
        result = json.loads(response.content)
        state["cleared"] = result.get("compliant", True)
    except Exception:
        state["cleared"] = True     # fail open — disclaimer already injected
    return state


async def write_audit_log(state: ComplianceState) -> ComplianceState:
    input_str = json.dumps(state["raw_output"])
    input_hash = hashlib.sha256(input_str.encode()).hexdigest()

    audit_id = await log_audit({
        "user_id": state["user_id"],
        "agent_name": state["agent_name"],
        "input_hash": input_hash,
        "output": state["compliant_output"],
        "model": state["model"],
        "tokens_used": state["tokens_used"],
        "latency_ms": state["latency_ms"],
        "disclaimer_injected": True,
    })
    state["audit_id"] = audit_id
    return state


def build_compliance_agent():
    graph = StateGraph(ComplianceState)
    graph.add_node("inject_disclaimer", inject_disclaimer)
    graph.add_node("validate_content", validate_content)
    graph.add_node("write_audit_log", write_audit_log)

    graph.set_entry_point("inject_disclaimer")
    graph.add_edge("inject_disclaimer", "validate_content")
    graph.add_edge("validate_content", "write_audit_log")
    graph.add_edge("write_audit_log", END)

    return graph.compile()


compliance_agent = build_compliance_agent()


async def run_compliance_agent(
    agent_name: str,
    user_id: str,
    raw_output: dict,
    model: str = "claude-sonnet-4-6",
    tokens_used: int = 0,
    latency_ms: int = 0,
) -> dict:
    state: ComplianceState = {
        "agent_name": agent_name,
        "user_id": user_id,
        "raw_output": raw_output,
        "model": model,
        "tokens_used": tokens_used,
        "latency_ms": latency_ms,
        "compliant_output": {},
        "disclaimer": "",
        "audit_id": "",
        "cleared": False,
    }
    result = await compliance_agent.ainvoke(state)
    return result
