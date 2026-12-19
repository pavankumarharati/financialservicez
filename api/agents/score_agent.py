"""
Protection Score Agent — LangGraph stateful agent.
Input: QuizAnswers  →  Output: scored breakdown + gap list
"""
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
import json

from api.models.quiz import QuizAnswers, LifeStage, LifeInsuranceStatus, CoverageAmount, MortgageDebt, RetirementStatus, EstatePlanning
from api.observability import trace_agent, get_langgraph_config
from api.settings import llm_available


# ─── Score Tables ─────────────────────────────────────────────────────────────

LIFE_INSURANCE_PTS = {
    LifeInsuranceStatus.none: 0,
    LifeInsuranceStatus.not_sure: 20,
    LifeInsuranceStatus.employer_only: 50,
    LifeInsuranceStatus.personal_only: 140,
    LifeInsuranceStatus.both: 200,
}

COVERAGE_ADJUSTMENT = {
    CoverageAmount.less_than_1x: -80,
    CoverageAmount.one_to_5x: -30,
    CoverageAmount.five_to_10x: 30,
    CoverageAmount.more_than_10x: 50,
    CoverageAmount.unknown: -20,
}

MORTGAGE_PTS = {
    MortgageDebt.no_debt: 200,
    MortgageDebt.renting: 160,
    MortgageDebt.debt_only: 80,
    MortgageDebt.mortgage_only: 60,
    MortgageDebt.both: 20,
}

RETIREMENT_PTS = {
    RetirementStatus.on_track: 200,
    RetirementStatus.contributing_behind: 120,
    RetirementStatus.barely_started: 60,
    RetirementStatus.forgotten_401k: 30,
    RetirementStatus.nothing: 0,
}

ESTATE_PTS = {
    EstatePlanning.yes_current: 150,
    EstatePlanning.yes_outdated: 75,
    EstatePlanning.no_planning_to: 10,
    EstatePlanning.no_not_priority: 0,
    EstatePlanning.what_is_it: 0,
}

LIFE_STAGE_RISK = {
    LifeStage.single_no_deps: 50,
    LifeStage.married_no_kids: 35,
    LifeStage.empty_nester: 30,
    LifeStage.has_kids: 10,
    LifeStage.single_parent: 0,
}

SCORE_LABELS = [
    (0, 300, "Critical Risk", "critical"),
    (301, 500, "Underprotected", "underprotected"),
    (501, 650, "Partially Protected", "partial"),
    (651, 800, "Well Protected", "well"),
    (801, 850, "Fully Optimized", "optimized"),
]


# ─── LangGraph State ──────────────────────────────────────────────────────────

class ScoreState(TypedDict):
    answers: dict
    life_insurance_pts: int
    mortgage_debt_pts: int
    retirement_pts: int
    estate_planning_pts: int
    life_stage_pts: int
    score: int
    label: str
    color: str
    gaps: list[dict]
    gap_analysis: str           # Claude-generated narrative


# ─── Node Functions ───────────────────────────────────────────────────────────

def calculate_dimensions(state: ScoreState) -> ScoreState:
    a = QuizAnswers(**state["answers"])

    li_pts = LIFE_INSURANCE_PTS[a.life_insurance]
    # Only apply coverage adjustment if they have insurance
    if a.life_insurance not in (LifeInsuranceStatus.none, LifeInsuranceStatus.not_sure):
        li_pts = max(0, min(250, li_pts + COVERAGE_ADJUSTMENT[a.coverage_amount]))
    li_pts = min(250, li_pts)

    state["life_insurance_pts"] = li_pts
    state["mortgage_debt_pts"] = MORTGAGE_PTS[a.mortgage_debt]
    state["retirement_pts"] = RETIREMENT_PTS[a.retirement]
    state["estate_planning_pts"] = ESTATE_PTS[a.estate_planning]
    state["life_stage_pts"] = LIFE_STAGE_RISK[a.life_stage]
    return state


def compute_total_score(state: ScoreState) -> ScoreState:
    total = (
        state["life_insurance_pts"] +
        state["mortgage_debt_pts"] +
        state["retirement_pts"] +
        state["estate_planning_pts"] +
        state["life_stage_pts"]
    )
    state["score"] = max(0, min(850, total))

    for lo, hi, label, color in SCORE_LABELS:
        if lo <= state["score"] <= hi:
            state["label"] = label
            state["color"] = color
            break
    return state


def identify_gaps(state: ScoreState) -> ScoreState:
    a = QuizAnswers(**state["answers"])
    gaps = []

    if a.life_insurance == LifeInsuranceStatus.none:
        gaps.append({"type": "life_insurance", "severity": "critical",
                     "label": "No life insurance — family unprotected",
                     "points_lost": 250})
    elif a.life_insurance == LifeInsuranceStatus.employer_only:
        gaps.append({"type": "life_insurance", "severity": "warning",
                     "label": "Employer-only coverage — lost if job changes",
                     "points_lost": 150})

    if a.coverage_amount == CoverageAmount.less_than_1x:
        gaps.append({"type": "coverage_amount", "severity": "critical",
                     "label": "Coverage below 1× income — industry standard is 10×",
                     "points_lost": 80})

    if a.mortgage_debt in (MortgageDebt.mortgage_only, MortgageDebt.both):
        gaps.append({"type": "mortgage", "severity": "critical",
                     "label": "Mortgage unprotected — family could lose home",
                     "points_lost": 140})

    if a.retirement == RetirementStatus.forgotten_401k:
        gaps.append({"type": "401k_rollover", "severity": "critical",
                     "label": "Forgotten 401(k) detected — avg $55K stranded",
                     "points_lost": 170})
    elif a.retirement == RetirementStatus.nothing:
        gaps.append({"type": "retirement", "severity": "critical",
                     "label": "No retirement savings — critical long-term risk",
                     "points_lost": 200})

    if a.estate_planning in (EstatePlanning.no_not_priority, EstatePlanning.what_is_it):
        gaps.append({"type": "estate", "severity": "warning",
                     "label": "No will or estate plan — assets unprotected",
                     "points_lost": 150})

    # Sort by severity then points lost
    severity_order = {"critical": 0, "warning": 1}
    gaps.sort(key=lambda g: (severity_order.get(g["severity"], 2), -g["points_lost"]))
    state["gaps"] = gaps
    return state


def _template_narrative(state: ScoreState) -> str:
    gaps = state["gaps"]
    if not gaps:
        lead = "No major protection gaps showed up in your answers."
    else:
        top = ", ".join(g["label"].split(" — ")[0].lower() for g in gaps[:2])
        lead = f"Your biggest gaps right now: {top}."
    return (
        f"Your Protection Score is {state['score']}/850 ({state['label']}). {lead} "
        "Closing the top gap first usually moves your score the most. "
        "For informational and educational purposes only."
    )


def generate_gap_narrative(state: ScoreState) -> ScoreState:
    if not llm_available():
        state["gap_analysis"] = _template_narrative(state)
        return state
    llm = ChatAnthropic(model="claude-sonnet-4-6", max_tokens=400)
    gaps_text = "\n".join(f"- {g['label']} ({g['severity']})" for g in state["gaps"])
    score = state["score"]
    label = state["label"]

    messages = [
        SystemMessage(content=(
            "You are a financial protection advisor. Write a 2-3 sentence personalized "
            "gap analysis for this user's Protection Score result. Be direct, empathetic, "
            "and action-oriented. Never give specific product advice — educational only. "
            "Always end with: 'For informational and educational purposes only.'"
        )),
        HumanMessage(content=f"Score: {score}/850 ({label})\nGaps:\n{gaps_text}")
    ]

    try:
        response = llm.invoke(messages)
        state["gap_analysis"] = response.content
    except Exception:
        state["gap_analysis"] = _template_narrative(state)
    return state


# ─── Build Graph ──────────────────────────────────────────────────────────────

def build_score_agent():
    graph = StateGraph(ScoreState)
    graph.add_node("calculate_dimensions", calculate_dimensions)
    graph.add_node("compute_total_score", compute_total_score)
    graph.add_node("identify_gaps", identify_gaps)
    graph.add_node("generate_gap_narrative", generate_gap_narrative)

    graph.set_entry_point("calculate_dimensions")
    graph.add_edge("calculate_dimensions", "compute_total_score")
    graph.add_edge("compute_total_score", "identify_gaps")
    graph.add_edge("identify_gaps", "generate_gap_narrative")
    graph.add_edge("generate_gap_narrative", END)

    return graph.compile()


score_agent = build_score_agent()


@trace_agent("score_agent")
async def run_score_agent(answers: dict, user_id: str = "") -> dict:
    initial_state: ScoreState = {
        "answers": answers,
        "life_insurance_pts": 0,
        "mortgage_debt_pts": 0,
        "retirement_pts": 0,
        "estate_planning_pts": 0,
        "life_stage_pts": 0,
        "score": 0,
        "label": "",
        "color": "",
        "gaps": [],
        "gap_analysis": "",
    }
    config = get_langgraph_config(user_id=user_id)
    result = await score_agent.ainvoke(initial_state, config=config)
    return result
