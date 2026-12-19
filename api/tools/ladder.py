"""Ladder Life API tool — term life quotes."""
import os
import httpx
from langchain_core.tools import tool

from api.settings import has_real_key


INCOME_TO_COVERAGE = {
    "under_40k": 400000,
    "40k_75k": 750000,
    "75k_150k": 1500000,
    "150k_300k": 2000000,
    "over_300k": 3000000,
}

LIFE_STAGE_TO_TERM = {
    "has_kids": 20,
    "single_parent": 20,
    "married_no_kids": 15,
    "empty_nester": 10,
    "single_no_deps": 10,
}


@tool
async def get_ladder_quote(income_band: str, state: str, life_stage: str, coverage: int | None = None) -> dict:
    """Get a term life insurance quote from Ladder Life API."""
    # Quote the person's actual cover gap when known; else a rough income-based default.
    coverage = coverage or INCOME_TO_COVERAGE.get(income_band, 500000)
    term = LIFE_STAGE_TO_TERM.get(life_stage, 15)

    api_key = os.environ.get("LADDER_API_KEY", "sandbox_key")
    base_url = os.environ.get("LADDER_BASE_URL", "https://api.ladderlife.com/v1")

    try:
        if not has_real_key("LADDER_API_KEY"):
            raise RuntimeError("offline: no real LADDER_API_KEY")
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                f"{base_url}/quotes",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "coverage_amount": coverage,
                    "term_years": term,
                    "state": state,
                }
            )
            if response.status_code == 200:
                data = response.json()
                return {
                    "carrier": "Ladder Life",
                    "coverage": coverage,
                    "term": term,
                    "monthly_premium": data.get("monthly_premium", 28),
                    "apply_url": data.get("apply_url", "https://ladderlife.com/apply"),
                    "approval_odds": "High",
                }
    except Exception:
        pass

    # Sandbox fallback
    monthly = round((coverage / 1_000_000) * 14 * (1 + (20 - term) * 0.02), 2)
    return {
        "carrier": "Ladder Life",
        "coverage": coverage,
        "term": term,
        "monthly_premium": monthly,
        "apply_url": "https://ladderlife.com/apply",
        "is_estimate": True,
        "source": "Illustrative estimate, not a carrier quote",
    }
