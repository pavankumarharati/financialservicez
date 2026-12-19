"""
Ladder quoter (https://ladderlife.github.io/api).

POST {LADDER_BASE_URL}/quoter with a Bearer key. Ladder needs height,
weight, income, ZIP and date of birth, so we only call it when the request
has them. Access: email api@ladderlife.com for a partner key.
"""
import os
import httpx

from api.settings import has_real_key
from api.quotes.models import Quote, QuoteRequest, ProductType

NAME = "ladder"
DEFAULT_BASE = "https://www.ladderlife.com/api/v1"


class LadderProvider:
    name = NAME

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.transport = transport

    def configured(self) -> bool:
        return has_real_key("LADDER_API_KEY")

    def supports(self, req: QuoteRequest) -> tuple[bool, str | None]:
        if req.product_type != ProductType.term_life:
            return False, "Ladder only sells term life."
        missing = [f for f in ("zipcode", "height_inches", "weight_pounds", "household_income")
                   if getattr(req, f) is None]
        if missing:
            return False, "Needs " + ", ".join(missing) + " for a Ladder quote."
        return True, None

    def _payload(self, req: QuoteRequest, external_id: str) -> dict:
        body = {
            "external_id": external_id,
            "date_of_birth": req.resolved_birth_date().isoformat(),
            "sex": req.sex.value,
            "tobacco_use": "yes" if req.tobacco else "no",
            "zipcode": req.zipcode,
            "height_inches": req.height_inches,
            "weight_pounds": req.weight_pounds,
            "household_income": req.household_income,
            "family_history": False,
            "coverage": req.coverage,
            "term": req.term,
        }
        if req.child_count is not None:
            body["child_count"] = req.child_count
        return body

    async def quote(self, req: QuoteRequest, external_id: str = "fps-anon") -> list[Quote]:
        base = os.environ.get("LADDER_BASE_URL", DEFAULT_BASE).rstrip("/")
        headers = {"Authorization": f"Bearer {os.environ['LADDER_API_KEY']}",
                   "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=12, transport=self.transport) as client:
            r = await client.post(f"{base}/quoter", json=self._payload(req, external_id), headers=headers)
        r.raise_for_status()
        data = r.json()
        apply_url = os.environ.get("LADDER_APPLY_URL") or None
        out = []
        for q in data.get("quotes") or []:
            premium = q.get("monthly_premium")
            if premium is None:
                continue
            out.append(Quote(
                provider=NAME, carrier="Ladder", product_name=f"Ladder {q.get('term', req.term)}-year term",
                product_type=ProductType.term_life, monthly_premium=float(premium),
                annual_premium=round(float(premium) * 12, 2),
                coverage=int(q.get("coverage", req.coverage)), term=q.get("term", req.term),
                issue_type="instant decision", apply_url=apply_url,
            ))
        return out
