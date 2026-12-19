import time
from fastapi import APIRouter, HTTPException, Depends
from api.models.quiz import QuizAnswers, ScoreResponse
from api.agents.score_agent import run_score_agent
from api.agents.recommendation_agent import run_recommendation_agent
from api.agents.compliance_agent import run_compliance_agent
from api.db.client import get_or_create_user, save_score
from api.auth import AuthUser, optional_user, link_user

router = APIRouter(prefix="/quiz", tags=["quiz"])


@router.post("/submit", response_model=ScoreResponse)
async def submit_quiz(answers: QuizAnswers, auth: AuthUser | None = Depends(optional_user)):
    start = time.time()

    # 1. Create / update user. Signed in: save to their account.
    profile = {
        "life_stage": answers.life_stage.value,
        "annual_income_band": answers.income_band.value,
        "state": answers.state,
    }
    user_id = link_user(auth) if auth else None
    if user_id:
        from api.db.client import get_supabase
        get_supabase().table("users").update(profile).eq("id", user_id).execute()
    else:
        user_id = await get_or_create_user(email=answers.email, profile=profile)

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
        answers=answers.model_dump(mode="json"),
    )

    # 5. Compliance Agent on the full output
    latency_ms = int((time.time() - start) * 1000)
    raw_output = {
        "score": score_result["score"],
        "gaps": score_result["gaps"],
        "gap_analysis": score_result.get("gap_analysis", ""),
        "recommendations": rec_result.get("final_recommendations", []),
        # Kept in the audit log: which products were ruled out and why.
        "suitability_excluded": rec_result.get("excluded_products", []),
        "needs": score_result.get("needs", {}),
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
        gap_analysis=score_result.get("gap_analysis", ""),
        needs=score_result.get("needs", {}),
        user_id=user_id,
        score_id=score_id,
    )
