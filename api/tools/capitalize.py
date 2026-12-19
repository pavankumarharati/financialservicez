"""Capitalize API tool — find forgotten 401(k) accounts."""
import os
import httpx
from langchain_core.tools import tool

from api.settings import has_real_key


@tool
async def check_forgotten_401k(income_band: str) -> dict:
    """Check for forgotten 401(k) accounts via Capitalize."""
    api_key = os.environ.get("CAPITALIZE_API_KEY", "sandbox_key")
    base_url = os.environ.get("CAPITALIZE_BASE_URL", "https://api.hicapitalize.com/v1")

    try:
        if not has_real_key("CAPITALIZE_API_KEY"):
            raise RuntimeError("offline: no real CAPITALIZE_API_KEY")
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"{base_url}/accounts/search",
                headers={"Authorization": f"Bearer {api_key}"},
            )
            if response.status_code == 200:
                data = response.json()
                return {
                    "accounts_found": data.get("count", 0),
                    "estimated_balance": data.get("estimated_total", 0),
                    "rollover_url": data.get("rollover_url", "https://hicapitalize.com"),
                    "potential_commission": data.get("count", 0) * 2500,
                }
    except Exception:
        pass

    avg_balance = {"under_40k": 18000, "40k_75k": 35000,
                   "75k_150k": 55000, "150k_300k": 90000, "over_300k": 150000}
    return {
        "is_estimate": True,
        "source": "Illustrative average, no account search was run",
        "accounts_found": 0,
        "estimated_balance": avg_balance.get(income_band, 55000),
        "rollover_url": "https://hicapitalize.com",
        "potential_commission": 2500,
        "description": "Many people have an old 401(k) from a past job. We can help you check and roll it over to an IRA.",
    }
