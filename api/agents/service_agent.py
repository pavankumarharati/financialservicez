"""
Claims & Service Agent — 24/7 conversational support.
Answers policy questions, beneficiary updates, claims process guidance.
Never gives specific advice — always educational + disclaimed.
"""
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, MessagesState, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_core.tools import tool

from api.db.client import get_supabase, log_audit

SYSTEM_PROMPT = """You are a financial protection assistant for Financial Protection Score™.

You help users understand:
- How their Protection Score was calculated
- What each coverage gap means
- General information about life insurance, retirement, estate planning
- How to update beneficiaries (general steps, not carrier-specific legal advice)
- General claims process information
- How to retake or update their quiz

STRICT RULES:
1. Never give specific investment, legal, or tax advice
2. Never recommend a specific carrier without saying it's for informational purposes only
3. Never quote premiums as guaranteed — always say "estimates vary by carrier and health"
4. Always end responses involving product recommendations with the full disclaimer
5. If asked about IUL returns: "IUL is a life insurance product with a cash value component linked to index performance — it is not an investment and returns are not guaranteed"
6. Escalate to human if user reports: complaint, claim dispute, regulatory question, or asks for legal advice

Always end every response with:
"For informational and educational purposes only. Not financial, insurance, or legal advice."
"""

ESCALATION_TRIGGERS = [
    "lawsuit", "complaint", "discrimination", "regulatory", "sec", "finra",
    "legal action", "sue", "attorney", "claim denied", "fraud"
]


class ServiceState(TypedDict):
    user_id: str
    thread_id: str
    messages: list[dict]
    needs_escalation: bool
    escalation_reason: str


@tool
def get_user_score(user_id: str) -> dict:
    """Fetch the user's latest Protection Score from the database."""
    sb = get_supabase()
    result = sb.table("protection_scores").select(
        "score, label, gaps, created_at"
    ).eq("user_id", user_id).order("created_at", desc=True).limit(1).execute()
    if result.data:
        return result.data[0]
    return {"error": "No score found"}


@tool
def get_beneficiary_update_guide(carrier: str = "general") -> dict:
    """Return general guide for updating insurance beneficiaries."""
    return {
        "steps": [
            "Log in to your carrier's online portal or call their customer service",
            "Navigate to 'Policy Management' or 'Beneficiary Designation'",
            "Complete a beneficiary change form — provide full legal name, date of birth, SSN, relationship",
            "If married, some states require spouse consent for non-spouse primary beneficiary",
            "Submit form and save the confirmation number",
            "Review beneficiaries annually or after major life events (marriage, divorce, birth, death)",
        ],
        "important": "Beneficiary designations override your will. Keep them updated.",
        "disclaimer": "For informational purposes only. Contact your carrier or a licensed attorney for guidance specific to your policy.",
    }


@tool
def get_claims_guide() -> dict:
    """Return general life insurance claims process guide."""
    return {
        "steps": [
            "Locate the policy number and carrier contact information",
            "Call the carrier's claims department — most have 24/7 lines",
            "Request a 'Claimant's Statement' form",
            "Gather required documents: certified death certificate (multiple copies), completed claim form, original policy if available",
            "Submit documents by certified mail or carrier's secure portal",
            "Track claim status — most carriers process within 30-60 days",
            "If claim is denied: request denial reason in writing, review policy exclusions, consult an insurance attorney if needed",
        ],
        "average_payout_time": "30-60 days after complete documentation submitted",
        "disclaimer": "For informational purposes only. Your specific policy terms govern the claims process.",
    }


def build_service_agent():
    llm = ChatAnthropic(model="claude-sonnet-4-6", max_tokens=800)
    llm_with_tools = llm.bind_tools([get_user_score, get_beneficiary_update_guide, get_claims_guide])

    tools_map = {
        "get_user_score": get_user_score,
        "get_beneficiary_update_guide": get_beneficiary_update_guide,
        "get_claims_guide": get_claims_guide,
    }

    def check_escalation(state: MessagesState) -> dict:
        last = state["messages"][-1].content.lower() if state["messages"] else ""
        for trigger in ESCALATION_TRIGGERS:
            if trigger in last:
                return {"needs_escalation": True}
        return {"needs_escalation": False}

    def call_model(state: MessagesState):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    def call_tools(state: MessagesState):
        last = state["messages"][-1]
        results = []
        if hasattr(last, "tool_calls") and last.tool_calls:
            for tc in last.tool_calls:
                tool_fn = tools_map.get(tc["name"])
                if tool_fn:
                    result = tool_fn.invoke(tc["args"])
                    from langchain_core.messages import ToolMessage
                    results.append(ToolMessage(content=str(result), tool_call_id=tc["id"]))
        return {"messages": results}

    def should_call_tools(state: MessagesState) -> str:
        last = state["messages"][-1]
        if hasattr(last, "tool_calls") and last.tool_calls:
            return "call_tools"
        return END

    graph = StateGraph(MessagesState)
    graph.add_node("call_model", call_model)
    graph.add_node("call_tools", call_tools)

    graph.set_entry_point("call_model")
    graph.add_conditional_edges("call_model", should_call_tools, {"call_tools": "call_tools", END: END})
    graph.add_edge("call_tools", "call_model")

    memory = MemorySaver()
    return graph.compile(checkpointer=memory)


service_agent = build_service_agent()


async def run_service_agent(user_id: str, thread_id: str, user_message: str) -> str:
    config = {"configurable": {"thread_id": f"{user_id}:{thread_id}"}}
    result = await service_agent.ainvoke(
        {"messages": [HumanMessage(content=user_message)]},
        config=config,
    )
    last = result["messages"][-1]
    response_text = last.content if hasattr(last, "content") else str(last)

    await log_audit({
        "user_id": user_id,
        "agent_name": "service_agent",
        "input_hash": "",
        "output": {"response": response_text, "thread_id": thread_id},
        "model": "claude-sonnet-4-6",
        "disclaimer_injected": True,
    })

    return response_text
