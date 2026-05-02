"""Trust & Will affiliate tool — zero license needed, instant commission."""
import os
from langchain_core.tools import tool

AFFILIATE_BASE = "https://trustandwill.com"
AFFILIATE_CODE = os.environ.get("TRUST_AND_WILL_AFFILIATE_CODE", "YOUR_CODE_HERE")


@tool
async def get_will_trust_link(state: str) -> dict:
    """Generate a Trust & Will affiliate link for the user's state."""
    affiliate_url = f"{AFFILIATE_BASE}/?ref={AFFILIATE_CODE}&state={state}"
    return {
        "carrier": "Trust & Will",
        "product": "Online Will & Estate Plan",
        "affiliate_url": affiliate_url,
        "commission_range": "$80-$180",
        "time_to_complete": "15 minutes",
        "no_license_required": True,
        "description": (
            "Create a legally-valid will and estate plan online in 15 minutes. "
            "Valid in all 50 states. Protects your family immediately."
        ),
    }
