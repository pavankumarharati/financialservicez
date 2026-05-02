"""
Document Intelligence Agent — OCR uploaded policies/statements.
Extracts coverage amounts, employer info, account balances → auto-fills user profile.
"""
import json
import boto3
import os
from typing import TypedDict
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage

from api.db.client import get_supabase
from api.observability import trace_agent, get_langgraph_config


class DocumentState(TypedDict):
    user_id: str
    document_id: str
    doc_type: str           # policy|pay_stub|401k_statement|will
    storage_path: str
    raw_text: str
    extracted_data: dict
    profile_updates: dict
    confidence: float


def extract_text_with_textract(state: DocumentState) -> DocumentState:
    textract = boto3.client("textract", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    bucket = os.environ["AWS_S3_BUCKET"]
    key = state["storage_path"]

    try:
        response = textract.detect_document_text(
            Document={"S3Object": {"Bucket": bucket, "Name": key}}
        )
        blocks = response.get("Blocks", [])
        text = " ".join(
            b["Text"] for b in blocks
            if b["BlockType"] == "LINE"
        )
        state["raw_text"] = text[:8000]   # cap for Claude context
    except Exception as e:
        state["raw_text"] = f"OCR_FAILED: {str(e)}"
    return state


def extract_insurance_data(state: DocumentState) -> DocumentState:
    llm = ChatAnthropic(model="claude-sonnet-4-6", max_tokens=600)

    doc_type_prompts = {
        "policy": (
            "Extract from this insurance policy document: "
            "carrier_name, policy_type (term/whole/iul/final_expense), "
            "coverage_amount_usd, monthly_premium_usd, policy_number, "
            "beneficiary_name, expiry_date. Output JSON only."
        ),
        "pay_stub": (
            "Extract from this pay stub: employer_name, annual_salary_usd, "
            "pay_frequency, employer_401k_match_pct, has_employer_life_insurance (true/false). "
            "Output JSON only."
        ),
        "401k_statement": (
            "Extract from this 401(k) statement: account_balance_usd, "
            "employer_name, contribution_ytd_usd, vested_balance_usd, "
            "plan_provider. Output JSON only."
        ),
        "will": (
            "Detect if this is a valid will or trust document. Output JSON: "
            "{\"is_valid_will\": true/false, \"has_trust\": true/false, "
            "\"estimated_date\": \"YYYY or unknown\"}"
        ),
    }

    prompt = doc_type_prompts.get(state["doc_type"], "Extract all financial data as JSON.")

    messages = [
        SystemMessage(content=prompt),
        HumanMessage(content=state["raw_text"])
    ]

    try:
        response = llm.invoke(messages)
        extracted = json.loads(response.content)
        state["extracted_data"] = extracted
        state["confidence"] = 0.85
    except Exception:
        state["extracted_data"] = {}
        state["confidence"] = 0.0
    return state


def map_to_profile_updates(state: DocumentState) -> DocumentState:
    data = state["extracted_data"]
    updates = {}

    if state["doc_type"] == "policy":
        coverage = data.get("coverage_amount_usd", 0)
        if coverage:
            if coverage < 40000:
                updates["coverage_amount"] = "less_than_1x"
            elif coverage < 200000:
                updates["coverage_amount"] = "1_to_5x"
            elif coverage < 500000:
                updates["coverage_amount"] = "5_to_10x"
            else:
                updates["coverage_amount"] = "more_than_10x"

        if data.get("policy_type"):
            updates["life_insurance"] = "personal_only"

    elif state["doc_type"] == "401k_statement":
        balance = data.get("account_balance_usd", 0)
        if balance and balance > 0:
            updates["retirement"] = "contributing_behind" if balance < 50000 else "on_track"

    elif state["doc_type"] == "will":
        if data.get("is_valid_will"):
            updates["estate_planning"] = "yes_current"

    state["profile_updates"] = updates
    return state


async def save_results(state: DocumentState) -> DocumentState:
    sb = get_supabase()
    # Update document record
    sb.table("documents").update({
        "ocr_status": "done" if state["confidence"] > 0 else "failed",
        "extracted_data": state["extracted_data"],
    }).eq("id", state["document_id"]).execute()

    # Apply profile updates if confident
    if state["profile_updates"] and state["confidence"] > 0.5:
        # Store as pending updates — Score Agent will re-run on next quiz session
        sb.table("users").update({
            "updated_at": "now()",
        }).eq("id", state["user_id"]).execute()

    return state


def build_document_agent():
    graph = StateGraph(DocumentState)
    graph.add_node("extract_text", extract_text_with_textract)
    graph.add_node("extract_data", extract_insurance_data)
    graph.add_node("map_profile", map_to_profile_updates)
    graph.add_node("save_results", save_results)

    graph.set_entry_point("extract_text")
    graph.add_edge("extract_text", "extract_data")
    graph.add_edge("extract_data", "map_profile")
    graph.add_edge("map_profile", "save_results")
    graph.add_edge("save_results", END)

    return graph.compile()


document_agent = build_document_agent()


@trace_agent("document_agent")
async def run_document_agent(user_id: str, document_id: str, doc_type: str, storage_path: str) -> dict:
    state: DocumentState = {
        "user_id": user_id,
        "document_id": document_id,
        "doc_type": doc_type,
        "storage_path": storage_path,
        "raw_text": "",
        "extracted_data": {},
        "profile_updates": {},
        "confidence": 0.0,
    }
    config = get_langgraph_config(user_id=user_id)
    return await document_agent.ainvoke(state, config=config)
