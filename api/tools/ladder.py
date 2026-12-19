"""
Term life price preview for the Recommendation Agent.

The agent only knows the quiz answers (no exact age, height or weight), so
it shows a labelled estimate and links to the /quotes page, where the
person enters their details and gets live quotes from every configured
provider (see api/quotes/).
"""
from datetime import date

from langchain_core.tools import tool

from api.quotes.models import QuoteRequest
from api.quotes.estimate import estimate_annual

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

AGE_BAND_MIDPOINT = {"under_30": 27, "30_44": 37, "45_54": 50, "55_64": 60, "65_plus": 68}


@tool
async def get_ladder_quote(income_band: str, state: str, life_stage: str,
                           coverage: int | None = None, age_band: str | None = None) -> dict:
    """Estimate a term life premium and link to the live quote comparison page."""
    coverage = coverage or INCOME_TO_COVERAGE.get(income_band, 500000)
    term = LIFE_STAGE_TO_TERM.get(life_stage, 15)
    age = AGE_BAND_MIDPOINT.get(age_band or "", 37)
    req = QuoteRequest(age=age, sex="male", state=state or "CA", coverage=max(coverage, 50_000), term=term)
    annual = estimate_annual(req)
    return {
        "carrier": "Compare carriers",
        "coverage": coverage,
        "term": term,
        "monthly_premium": round(annual / 12, 2),
        "apply_url": f"/quotes?product=term_life&coverage={coverage}&term={term}",
        "is_estimate": True,
        "source": "Illustrative estimate, not a carrier quote",
    }
