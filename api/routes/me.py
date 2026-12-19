"""Signed-in endpoints: the user's own score history."""
from fastapi import APIRouter, Depends

from api.auth import AuthUser, current_user, link_user
from api.agents.score_agent import label_for
from api.db.client import get_supabase

router = APIRouter(prefix="/me", tags=["me"])

SCORE_FIELDS = ("id, score, life_insurance_pts, mortgage_debt_pts, retirement_pts, "
                "estate_planning_pts, life_stage_pts, gaps, trigger, created_at")


@router.get("/scores")
async def my_scores(user: AuthUser = Depends(current_user)):
    user_id = link_user(user)
    if not user_id:
        return {"email": user.email, "email_confirmed": user.email_confirmed, "scores": []}
    rows = (
        get_supabase().table("protection_scores")
        .select(SCORE_FIELDS)
        .eq("user_id", user_id)
        .order("created_at", desc=False)
        .limit(200)
        .execute()
    )
    scores = []
    for r in rows.data or []:
        label, color = label_for(r["score"])
        scores.append({**r, "label": label, "color": color})
    return {"email": user.email, "email_confirmed": user.email_confirmed, "scores": scores}
