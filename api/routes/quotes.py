"""POST /quotes — side-by-side life insurance quotes (live where set up, else estimates)."""
import hashlib
import json
import logging
from fastapi import APIRouter

from api.quotes.models import QuoteRequest, QuoteResponse
from api.quotes.service import get_quotes
from api.db.client import log_audit

router = APIRouter(prefix="/quotes", tags=["quotes"])
log = logging.getLogger(__name__)


@router.post("", response_model=QuoteResponse)
async def quotes(req: QuoteRequest):
    result = await get_quotes(req)
    try:
        # Compliance: every price shown is logged (no personal identifiers).
        await log_audit({
            "user_id": None,
            "agent_name": "quotes",
            "input_hash": hashlib.sha256(
                json.dumps(req.model_dump(mode="json"), sort_keys=True).encode()).hexdigest(),
            "output": {
                "request": req.model_dump(mode="json", exclude={"birth_date", "zipcode"}),
                "sources": [s.model_dump() for s in result.sources],
                "quotes": [q.model_dump(mode="json") for q in result.quotes],
            },
            "model": "none",
            "tokens_used": 0,
            "latency_ms": 0,
            "disclaimer_injected": True,
        })
    except Exception as e:
        log.warning("quote audit log failed: %s", e)
    return result
