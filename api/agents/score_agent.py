"""
Protection Score Agent — LangGraph stateful agent.
Input: QuizAnswers  →  Output: scored breakdown + gap list
"""
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
import json

from api.models.quiz import QuizAnswers, LifeStage, LifeInsuranceStatus, MortgageDebt, RetirementStatus, EstatePlanning
from api.observability import trace_agent, get_langgraph_config
from api.settings import llm_available
from api.agents.needs import assess_needs


# ─── Score Tables ─────────────────────────────────────────────────────────────

LIFE_INSURANCE_PTS = {
    LifeInsuranceStatus.none: 0,
    LifeInsuranceStatus.not_sure: 20,
    LifeInsuranceStatus.employer_only: 50,
    LifeInsuranceStatus.personal_only: 140,
    LifeInsuranceStatus.both: 200,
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
    needs: dict                 # needs analysis (api/agents/needs.py)
    gap_analysis: str           # Claude-generated narrative


# ─── Node Functions ───────────────────────────────────────────────────────────

def _retirement_pts(retirement: RetirementStatus, age: str | None) -> int:
    pts = RETIREMENT_PTS[retirement]
    if age == "under_30":
        # Early in a career, a small balance is normal.
        pts = {RetirementStatus.barely_started: 120, RetirementStatus.nothing: 60}.get(retirement, pts)
    elif age in ("55_64", "65_plus"):
        # Close to retirement, being behind is more serious.
        pts = {RetirementStatus.contributing_behind: 80,
               RetirementStatus.barely_started: 30}.get(retirement, pts)
    return pts


def calculate_dimensions(state: ScoreState) -> ScoreState:
    """
    Need-based scoring: life insurance points measure how much of the
    estimated need is covered (see api/agents/needs.py), not just whether a
    policy exists. Someone with no dependents has no income-replacement need.
    """
    a = QuizAnswers(**state["answers"])
    needs = assess_needs(a.model_dump(mode="json"))

    if not needs.has_dependents:
        # Only final expenses matter; any personal or group cover handles that.
        li_pts = 250 if a.life_insurance != LifeInsuranceStatus.none else 225
    else:
        li_pts = round(250 * needs.coverage_ratio)
        if not needs.portable:
            li_pts -= 25          # employer cover ends with the job
    li_pts = max(0, min(250, li_pts))

    # Mortgage / debt: base on the debt load, then credit life cover that would
    # pay it off for the people who live in the home.
    base = MORTGAGE_PTS[a.mortgage_debt]
    if (needs.has_mortgage or needs.has_debt) and needs.has_dependents:
        md_pts = base + round((200 - base) * needs.coverage_ratio)
    else:
        md_pts = base

    state["needs"] = needs.to_dict()
    state["life_insurance_pts"] = li_pts
    state["mortgage_debt_pts"] = min(200, md_pts)
    state["retirement_pts"] = _retirement_pts(a.retirement, needs.age_band)
    state["estate_planning_pts"] = ESTATE_PTS[a.estate_planning]
    state["life_stage_pts"] = LIFE_STAGE_RISK[a.life_stage]
    return state


def label_for(score: int) -> tuple[str, str]:
    for lo, hi, label, color in SCORE_LABELS:
        if lo <= score <= hi:
            return label, color
    return "Partially Protected", "partial"


def compute_total_score(state: ScoreState) -> ScoreState:
    total = (
        state["life_insurance_pts"] +
        state["mortgage_debt_pts"] +
        state["retirement_pts"] +
        state["estate_planning_pts"] +
        state["life_stage_pts"]
    )
    state["score"] = max(0, min(850, total))

    state["label"], state["color"] = label_for(state["score"])
    return state


def identify_gaps(state: ScoreState) -> ScoreState:
    a = QuizAnswers(**state["answers"])
    n = state.get("needs") or assess_needs(a.model_dump(mode="json")).to_dict()
    gaps = []

    if n["has_dependents"]:
        pct = int(n["coverage_ratio"] * 100)
        gap_usd = f"${n['coverage_gap_usd']:,}"
        if n["coverage_ratio"] == 0:
            gaps.append({"type": "life_insurance", "severity": "critical",
                         "label": f"No life insurance — {n['dependents']} dependent(s) rely on your income",
                         "points_lost": 250 - state["life_insurance_pts"]})
        elif n["coverage_ratio"] < 0.5:
            gaps.append({"type": "coverage_amount", "severity": "critical",
                         "label": f"Cover meets about {pct}% of your family's need — gap around {gap_usd}",
                         "points_lost": 250 - state["life_insurance_pts"]})
        elif n["coverage_ratio"] < 1.0:
            gaps.append({"type": "coverage_amount", "severity": "warning",
                         "label": f"Cover meets about {pct}% of your family's need — gap around {gap_usd}",
                         "points_lost": 250 - state["life_insurance_pts"]})
        if not n["portable"]:
            gaps.append({"type": "life_insurance", "severity": "warning",
                         "label": "Employer-only cover — it ends if you change jobs",
                         "points_lost": 25})
        if (n["has_mortgage"] or n["has_debt"]) and n["coverage_ratio"] < 1.0:
            gaps.append({"type": "mortgage", "severity": "critical" if n["coverage_ratio"] < 0.5 else "warning",
                         "label": "Mortgage or debts not fully covered — your family could inherit the payments",
                         "points_lost": 200 - state["mortgage_debt_pts"]})
    elif a.life_insurance == LifeInsuranceStatus.none and n["age_band"] in ("55_64", "65_plus"):
        gaps.append({"type": "final_expense", "severity": "warning",
                     "label": "No cover for end-of-life costs",
                     "points_lost": 25})

    if a.retirement == RetirementStatus.forgotten_401k:
        gaps.append({"type": "401k_rollover", "severity": "warning",
                     "label": "Old 401(k)s from past jobs could be consolidated",
                     "points_lost": 200 - state["retirement_pts"]})
    elif a.retirement == RetirementStatus.nothing:
        gaps.append({"type": "retirement",
                     "severity": "warning" if n["age_band"] == "under_30" else "critical",
                     "label": "No retirement savings yet",
                     "points_lost": 200 - state["retirement_pts"]})

    if a.estate_planning != EstatePlanning.yes_current:
        urgent = n["has_dependents"] or n["has_mortgage"]
        gaps.append({"type": "estate",
                     "severity": "warning" if urgent else "info",
                     "label": ("No current will — no one is named to care for dependents or inherit"
                               if urgent else "No current will"),
                     "points_lost": 150 - state["estate_planning_pts"]})

    severity_order = {"critical": 0, "warning": 1, "info": 2}
    gaps.sort(key=lambda g: (severity_order.get(g["severity"], 3), -g["points_lost"]))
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
        "needs": {},
        "gap_analysis": "",
    }
    config = get_langgraph_config(user_id=user_id)
    result = await score_agent.ainvoke(initial_state, config=config)
    return result
