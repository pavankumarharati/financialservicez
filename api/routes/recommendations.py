"""
GET /recommendations — rebuild a user's recommendations from a saved score.
The web app calls this when the quiz result isn't cached in the browser.
"""
from fastapi import APIRouter, HTTPException
from api.agents.recommendation_agent import run_recommendation_agent
from api.agents.compliance_agent import run_compliance_agent
from api.db.client import get_supabase

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("")
async def get_recommendations(score_id: str, user_id: str):
    sb = get_supabase()
    rows = (
        sb.table("protection_scores")
        .select("score, gaps, quiz_answers")
        .eq("id", score_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not rows.data:
        raise HTTPException(status_code=404, detail="Score not found")

    row = rows.data[0]
    answers = row.get("quiz_answers") or {}
    rec_result = await run_recommendation_agent(
        user_id=user_id,
        score=row["score"],
        gaps=row.get("gaps") or [],
        life_stage=answers.get("life_stage", "single_no_deps"),
        income_band=answers.get("income_band", "40k_75k"),
        state=answers.get("state", "CA"),
        coverage_amount=answers.get("coverage_amount", "unknown"),
        retirement_status=answers.get("retirement", "nothing"),
        answers=answers,
    )
    compliance = await run_compliance_agent(
        agent_name="recommendation",
        user_id=user_id,
        raw_output={"recommendations": rec_result.get("final_recommendations", [])},
        latency_ms=0,
    )
    return {"recommendations": compliance["compliant_output"].get("recommendations", [])}
