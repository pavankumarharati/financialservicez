"""
Run every configured quote provider side by side and merge the results.

Live carrier quotes are only requested when LIVE_QUOTES_ENABLED=true, which
should be switched on once you hold the producer license and the carrier
partnership or appointment each provider requires. Until then, and whenever
no provider returns quotes, people see clearly labelled estimates.
"""
import asyncio
import logging
import os

from api.quotes.models import QuoteRequest, QuoteResponse, SourceStatus
from api.quotes.estimate import estimate_quotes
from api.quotes.ladder import LadderProvider
from api.quotes.ethos import EthosProvider

log = logging.getLogger(__name__)

DISCLAIMER = (
    "For informational purposes only. Prices are not guaranteed: the final premium depends "
    "on the insurer's underwriting. Estimates are based on average market rates and are not "
    "quotes from any insurer."
)


def default_providers():
    return [LadderProvider(), EthosProvider()]


def live_enabled() -> bool:
    return os.environ.get("LIVE_QUOTES_ENABLED", "false").strip().lower() in ("1", "true", "yes")


async def _run(provider, req: QuoteRequest):
    try:
        quotes = await asyncio.wait_for(provider.quote(req), timeout=15)
        status = "live" if quotes else "no_quotes"
        return quotes, SourceStatus(provider=provider.name, status=status, count=len(quotes))
    except Exception as e:  # one provider failing never breaks the page
        log.warning("quote provider %s failed: %s", provider.name, e)
        return [], SourceStatus(provider=provider.name, status="error",
                                message="This source didn't respond; showing others.")


async def get_quotes(req: QuoteRequest, providers=None) -> QuoteResponse:
    providers = default_providers() if providers is None else providers
    sources, tasks = [], []
    for p in providers:
        if not p.configured():
            sources.append(SourceStatus(provider=p.name, status="not_configured"))
            continue
        if not live_enabled():
            sources.append(SourceStatus(provider=p.name, status="disabled",
                                        message="Live quotes are off (LIVE_QUOTES_ENABLED)."))
            continue
        ok, why = p.supports(req)
        if not ok:
            sources.append(SourceStatus(provider=p.name, status="no_quotes", message=why))
            continue
        tasks.append(_run(p, req))

    quotes = []
    for got, status in await asyncio.gather(*tasks):
        quotes.extend(got)
        sources.append(status)

    estimated = not quotes
    if estimated:
        quotes = estimate_quotes(req)
        sources.append(SourceStatus(provider="estimate", status="live", count=len(quotes),
                                    message="Average market rates, not insurer quotes."))
    quotes.sort(key=lambda q: (q.is_estimate, q.monthly_premium))
    return QuoteResponse(quotes=quotes, sources=sources, estimated=estimated, disclaimer=DISCLAIMER)
