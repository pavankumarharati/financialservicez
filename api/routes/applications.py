"""
Applications API — the AI broker in action.
POST /applications/apply    → AI submits carrier application
GET  /applications/{id}     → check status
POST /applications/webhook  → carrier approval webhook
"""
import uuid
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from api.db.client import get_supabase
from api.agents.apply_agent import run_apply_agent

router = APIRouter(prefix="/applications", tags=["applications"])


class ApplyRequest(BaseModel):
    user_id: str
    score_id: str
    recommendation_id: str
    product_type: str
    carrier: str
    coverage_amount: int
    term_years: int
    # Health questions (4 required by instant-issue carriers)
    first_name: str
    last_name: str
    date_of_birth: str          # YYYY-MM-DD
    gender: str                 # male | female | prefer_not_to_say
    tobacco_use: bool
    height_inches: int
    weight_lbs: int
    health_rating: str          # excellent | good | fair
    beneficiary_name: str
    beneficiary_relationship: str   # spouse | child | parent | other


@router.post("/apply")
async def apply(body: ApplyRequest):
    """AI submits carrier application on behalf of user."""
    sb = get_supabase()

    # Get quiz answers for this user
    score = sb.table("protection_scores").select("quiz_answers").eq(
        "id", body.score_id
    ).execute()
    quiz_answers = score.data[0]["quiz_answers"] if score.data else {}

    # Create application record first
    app_id = str(uuid.uuid4())
    sb.table("applications").insert({
        "id": app_id,
        "user_id": body.user_id,
        "score_id": body.score_id,
        "recommendation_id": body.recommendation_id,
        "product_type": body.product_type,
        "carrier": body.carrier,
        "coverage_amount_usd": body.coverage_amount,
        "term_years": body.term_years,
        "status": "pending",
        "health_answers": {
            "first_name": body.first_name,
            "last_name": body.last_name,
            "date_of_birth": body.date_of_birth,
            "gender": body.gender,
            "tobacco_use": body.tobacco_use,
            "height_inches": body.height_inches,
            "weight_lbs": body.weight_lbs,
            "health_rating": body.health_rating,
            "beneficiary_name": body.beneficiary_name,
            "beneficiary_relationship": body.beneficiary_relationship,
        },
    }).execute()

    # Fire Apply Agent (AI does the work)
    result = await run_apply_agent(
        user_id=body.user_id,
        application_id=app_id,
        product_type=body.product_type,
        carrier=body.carrier,
        coverage_amount=body.coverage_amount,
        term_years=body.term_years,
        quiz_answers=quiz_answers,
        health_answers={
            "first_name": body.first_name,
            "last_name": body.last_name,
            "date_of_birth": body.date_of_birth,
            "gender": body.gender,
            "tobacco_use": body.tobacco_use,
            "height_inches": body.height_inches,
            "weight_lbs": body.weight_lbs,
            "health_rating": body.health_rating,
            "beneficiary_name": body.beneficiary_name,
            "beneficiary_relationship": body.beneficiary_relationship,
        },
    )

    return {
        "application_id": app_id,
        "status": result.get("approval_status", result.get("submit_status", "error")),
        "carrier_application_id": result.get("carrier_application_id", ""),
        "monthly_premium": result.get("monthly_premium", 0),
        "docusign_url": result.get("docusign_url", ""),
        "error": result.get("submit_error", ""),
        "disclaimer": (
            "For informational and educational purposes only. "
            "Not financial, insurance, or legal advice. "
            "All insurance sales require appropriate state licensure."
        ),
    }


@router.get("/{application_id}")
async def get_application_status(application_id: str, user_id: str):
    """Poll application status."""
    sb = get_supabase()
    result = sb.table("applications").select("*").eq(
        "id", application_id
    ).eq("user_id", user_id).execute()

    if not result.data:
        raise HTTPException(status_code=404, detail="Application not found")

    app = result.data[0]
    return {
        "application_id": application_id,
        "status": app["status"],
        "carrier": app["carrier"],
        "coverage_amount": app["coverage_amount_usd"],
        "monthly_premium": app["monthly_premium_usd"],
        "carrier_application_id": app.get("carrier_application_id", ""),
        "docusign_signing_url": app.get("docusign_signing_url", ""),
        "applied_at": app.get("applied_at"),
        "approved_at": app.get("approved_at"),
        "issued_at": app.get("issued_at"),
        "commission_usd": (app.get("commission_usd", 0) or 0) // 100,
    }


@router.post("/carrier-webhook")
async def carrier_approval_webhook(request: Request):
    """
    Carrier calls this when application status changes.
    On approval: triggers DocuSign signature request.
    """
    payload = await request.json()
    carrier_app_id = payload.get("application_id")
    new_status = payload.get("status")            # approved | declined | issued
    carrier = payload.get("carrier", "")

    if not carrier_app_id or not new_status:
        return {"status": "ignored"}

    sb = get_supabase()
    app = sb.table("applications").select("*").eq(
        "carrier_application_id", carrier_app_id
    ).execute()

    if not app.data:
        return {"status": "not_found"}

    record = app.data[0]

    if new_status == "approved":
        # Re-trigger DocuSign via Apply Agent (just the signature step)
        from api.tools.docusign import send_policy_signature_request
        health = record.get("health_answers", {})
        result = await send_policy_signature_request.ainvoke({
            "user_id": record["user_id"],
            "application_id": record["id"],
            "carrier": record["carrier"],
            "coverage_amount": record["coverage_amount_usd"],
            "monthly_premium": record["monthly_premium_usd"] or 0,
            "applicant_name": f"{health.get('first_name', '')} {health.get('last_name', '')}".strip(),
            "applicant_email": "",   # fetch from users table in prod
            "product_type": record["product_type"],
        })
        sb.table("applications").update({
            "status": "signature_requested",
            "docusign_envelope_id": result.get("envelope_id", ""),
            "docusign_signing_url": result.get("signing_url", ""),
            "approved_at": "now()",
        }).eq("id", record["id"]).execute()

    elif new_status == "issued":
        sb.table("applications").update({
            "status": "issued",
            "issued_at": "now()",
        }).eq("id", record["id"]).execute()

    elif new_status == "declined":
        sb.table("applications").update({
            "status": "declined",
            "declined_at": "now()",
            "error_message": payload.get("reason", ""),
        }).eq("id", record["id"]).execute()

    return {"status": "processed"}
