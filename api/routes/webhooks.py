"""Plaid webhook endpoint — triggers Life Event Agent."""
import hmac
import hashlib
import os
from fastapi import APIRouter, Request, HTTPException, Header
from api.agents.life_event_agent import run_life_event_agent
from api.db.client import get_supabase

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def verify_plaid_signature(payload: bytes, signature: str) -> bool:
    secret = os.environ.get("PLAID_WEBHOOK_SECRET", "")
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/plaid")
async def plaid_webhook(
    request: Request,
    plaid_verification: str = Header(None, alias="Plaid-Verification"),
):
    body = await request.body()

    # Fail closed: an unsigned request must never trigger the Life Event Agent.
    # TODO: Plaid signs webhooks with an ES256 JWT (see Plaid's
    # /webhook_verification_key/get); replace this HMAC check with JWT verification.
    if not plaid_verification or not verify_plaid_signature(body, plaid_verification):
        raise HTTPException(status_code=401, detail="Invalid Plaid signature")

    payload = await request.json()
    item_id = payload.get("item_id")

    # Look up user by Plaid item_id
    sb = get_supabase()
    user = sb.table("users").select("id").eq("plaid_item_id", item_id).execute()
    if not user.data:
        return {"status": "ignored", "reason": "no user for item_id"}

    user_id = user.data[0]["id"]

    # Fire Life Event Agent async (don't block webhook response)
    result = await run_life_event_agent(user_id=user_id, webhook_payload=payload)

    return {
        "status": "processed",
        "event_detected": result.get("event_detected"),
        "event_type": result.get("event_type"),
    }


@router.post("/document-upload")
async def document_upload_webhook(
    request: Request,
    webhook_secret: str = Header(None, alias="X-Webhook-Secret"),
):
    """Called by Supabase Storage webhook when user uploads a document."""
    from api.agents.document_agent import run_document_agent
    expected = os.environ.get("DOCUMENT_WEBHOOK_SECRET", "")
    if not expected or not webhook_secret or not hmac.compare_digest(expected, webhook_secret):
        raise HTTPException(status_code=401, detail="Invalid webhook secret")
    payload = await request.json()

    user_id = payload.get("user_id")
    document_id = payload.get("document_id")
    doc_type = payload.get("doc_type", "policy")
    storage_path = payload.get("storage_path")

    if not all([user_id, document_id, storage_path]):
        raise HTTPException(status_code=400, detail="Missing required fields")

    result = await run_document_agent(user_id, document_id, doc_type, storage_path)
    return {"status": "processed", "confidence": result.get("confidence")}
