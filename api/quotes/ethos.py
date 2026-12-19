"""
Ethos Quotes API (Ethos help center: "How do I use the Ethos Quotes API").

1. POST {base}/v3/quote_token with Basic <ETHOS_API_ACCESS_TOKEN> -> Bearer token (24h)
2. GET  {base}/v3/quotes?birthDate=&region=&gender=&tobacco=&targetAmount=&term=&healthClass=

Returns term and whole life (simplified / guaranteed issue), so it covers
final expense too. Access: Ethos Strategic Account Manager issues the token
and whitelists our server IPs.
"""
import os
import time
import httpx

from api.settings import has_real_key
from api.quotes.models import Quote, QuoteRequest, ProductType

NAME = "ethos"
DEFAULT_BASE = "https://eg.ethoslife.com"

_token_cache: dict = {}


class EthosProvider:
    name = NAME

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.transport = transport

    def configured(self) -> bool:
        return has_real_key("ETHOS_API_ACCESS_TOKEN")

    def supports(self, req: QuoteRequest) -> tuple[bool, str | None]:
        if req.product_type == ProductType.term_life and req.term == 25:
            return False, "Ethos offers 10, 15, 20 and 30-year terms."
        return True, None

    async def _token(self, client: httpx.AsyncClient, base: str) -> str:
        cached = _token_cache.get(base)
        if cached and cached["expires_at"] > time.time() + 300:
            return cached["token"]
        r = await client.post(f"{base}/v3/quote_token",
                              headers={"Authorization": f"Basic {os.environ['ETHOS_API_ACCESS_TOKEN']}"})
        r.raise_for_status()
        data = r.json()
        _token_cache[base] = {"token": data["access_token"],
                              "expires_at": time.time() + int(data.get("expires_in", 3600))}
        return data["access_token"]

    def _params(self, req: QuoteRequest) -> dict:
        params = {
            "birthDate": req.resolved_birth_date().isoformat(),
            "region": req.state,
            "gender": req.sex.value,
            "tobacco": "yes" if req.tobacco else "no",
            "target": "coverage",
            "targetAmount": req.coverage,
            "healthClass": req.health_class.value,
        }
        if req.product_type == ProductType.term_life:
            params["term"] = req.term
        return params

    async def quote(self, req: QuoteRequest) -> list[Quote]:
        base = os.environ.get("ETHOS_BASE_URL", DEFAULT_BASE).rstrip("/")
        async with httpx.AsyncClient(timeout=12, transport=self.transport) as client:
            token = await self._token(client, base)
            r = await client.get(f"{base}/v3/quotes", params=self._params(req),
                                 headers={"Authorization": f"Bearer {token}"})
        if r.status_code == 400:
            return []                       # Ethos: no quote possible for this profile
        r.raise_for_status()
        apply_url = os.environ.get("ETHOS_APPLY_URL") or None
        out = []
        for q in r.json().get("quotes") or []:
            category = (q.get("category") or "").lower()
            is_term = "term" in category
            if (req.product_type == ProductType.term_life) != is_term:
                continue
            premium = q.get("monthlyPremium")
            if premium is None:
                continue
            term = q.get("term") if is_term else None
            name = f"Ethos {term}-year term" if is_term else "Ethos whole life"
            out.append(Quote(
                provider=NAME, carrier="Ethos", product_name=name, product_type=req.product_type,
                monthly_premium=float(premium), annual_premium=round(float(premium) * 12, 2),
                coverage=int(q.get("coverage", req.coverage)), term=term,
                issue_type=q.get("issueType"), apply_url=apply_url,
            ))
        return out
