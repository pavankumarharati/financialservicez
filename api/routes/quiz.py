import time
from fastapi import APIRouter, HTTPException
from api.models.quiz import QuizAnswers, ScoreResponse
from api.agents.score_agent import run_score_agent
from api.agents.recommendation_agent import run_recommendation_agent
from api.agents.compliance_agent import run_compliance_agent
from api.db.client import get_or_create_user, save_score

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.post("/submit", response_model=ScoreResponse)
async def submit_quiz(answers: QuizAnswers):
    start = time.time()

    # 1. Create / update user
    user_id = await get_or_create_user(
        email=answers.email,
        profile={
            "life_stage": answers.life_stage,
            "annual_income_band": answers.income_band,
            "state": answers.state,
        }
    )

    # 2. Run Score Agent
    score_result = await run_score_agent(answers.model_dump())

    # 3. Save score
    score_id = await save_score(user_id, {
        "score": score_result["score"],
        "life_insurance_pts": score_result["life_insurance_pts"],
        "mortgage_debt_pts": score_result["mortgage_debt_pts"],
        "retirement_pts": score_result["retirement_pts"],
        "estate_planning_pts": score_result["estate_planning_pts"],
        "life_stage_pts": score_result["life_stage_pts"],
        "gaps": score_result["gaps"],
        "quiz_answers": answers.model_dump(mode="json"),
        "trigger": "quiz",
    })

    # 4. Run Recommendation Agent (top 3 preview)
    rec_result = await run_recommendation_agent(
        user_id=user_id,
        score=score_result["score"],
        gaps=score_result["gaps"],
        life_stage=answers.life_stage,
        income_band=answers.income_band,
        state=answers.state,
        coverage_amount=answers.coverage_amount,
        retirement_status=answers.retirement,
    )

    # 5. Compliance Agent on the full output
    latency_ms = int((time.time() - start) * 1000)
    raw_output = {
        "score": score_result["score"],
        "gaps": score_result["gaps"],
        "gap_analysis": score_result.get("gap_analysis", ""),
        "recommendations": rec_result.get("final_recommendations", []),
    }
    compliance = await run_compliance_agent(
        agent_name="score+recommendation",
        user_id=user_id,
        raw_output=raw_output,
        latency_ms=latency_ms,
    )

    compliant = compliance["compliant_output"]

    return ScoreResponse(
        score=score_result["score"],
        label=score_result["label"],
        color=score_result["color"],
        life_insurance_pts=score_result["life_insurance_pts"],
        mortgage_debt_pts=score_result["mortgage_debt_pts"],
        retirement_pts=score_result["retirement_pts"],
        estate_planning_pts=score_result["estate_planning_pts"],
        life_stage_pts=score_result["life_stage_pts"],
        gaps=score_result["gaps"],
        recommendations_preview=compliant.get("recommendations", [])[:3],
        user_id=user_id,
        score_id=score_id,
    )
