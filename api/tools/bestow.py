"""Bestow API tool — no-exam term life up to $1.5M."""
import os
import httpx
from langchain_core.tools import tool


@tool
async def get_bestow_quote(income_band: str, state: str) -> dict:
    """Get a no-exam term life quote from Bestow."""
    coverage_map = {
        "under_40k": 250000, "40k_75k": 500000,
        "75k_150k": 1000000, "150k_300k": 1500000, "over_300k": 1500000,
    }
    coverage = coverage_map.get(income_band, 500000)

    api_key = os.environ.get("BESTOW_API_KEY", "sandbox_key")
    base_url = os.environ.get("BESTOW_BASE_URL", "https://api.bestow.com/v1")

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                f"{base_url}/quotes",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"coverage_amount": coverage, "state": state}
            )
            if response.status_code == 200:
                data = response.json()
                return {
                    "carrier": "Bestow",
                    "coverage": coverage,
                    "monthly_premium": data.get("monthly_premium", 24),
                    "apply_url": data.get("apply_url", "https://bestow.com/apply"),
                    "no_exam": True,
                    "approval_odds": "High",
                }
    except Exception:
        pass

    monthly = round((coverage / 1_000_000) * 16, 2)
    return {
        "carrier": "Bestow",
        "coverage": coverage,
        "monthly_premium": monthly,
        "apply_url": "https://bestow.com/apply",
        "no_exam": True,
        "approval_odds": "High",
    }
