import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.quotes import ethos as ethos_mod
from api.quotes.estimate import estimate_annual, estimate_quotes
from api.quotes.ethos import EthosProvider
from api.quotes.ladder import LadderProvider
from api.quotes.models import QuoteRequest
from api.quotes.service import get_quotes
import api.routes.quotes as quotes_route

BASE = dict(age=35, sex="male", state="ca", coverage=500_000, term=20)


def req(**kw):
    return QuoteRequest(**{**BASE, **kw})


# ── Estimates ───────────────────────────────────────────────────────────────

def test_estimate_ballpark_for_healthy_35_year_old():
    monthly = estimate_annual(req()) / 12
    assert 20 <= monthly <= 35           # typical $500k / 20yr, 35M preferred


@pytest.mark.parametrize("change", [
    {"age": 50}, {"tobacco": True}, {"health_class": "below"}, {"term": 30}, {"coverage": 1_000_000},
])
def test_estimate_rises_with_risk_and_cover(change):
    assert estimate_annual(req(**change)) > estimate_annual(req())


def test_women_pay_less_than_men():
    assert estimate_annual(req(sex="female")) < estimate_annual(req())


def test_estimates_are_labelled_and_offer_other_terms():
    quotes = estimate_quotes(req(term=15))
    assert {q.term for q in quotes} == {10, 15, 20, 30}
    assert all(q.is_estimate and q.apply_url is None and q.carrier == "Estimate" for q in quotes)


def test_final_expense_estimate():
    quotes = estimate_quotes(req(product_type="final_expense", age=68, coverage=15_000))
    assert len(quotes) == 1 and quotes[0].term is None
    assert 40 <= quotes[0].monthly_premium <= 120


def test_request_needs_age_or_birth_date():
    with pytest.raises(ValueError):
        QuoteRequest(sex="male", state="CA", coverage=100_000)


# ── Ladder adapter ──────────────────────────────────────────────────────────

def test_ladder_payload_and_parsing(monkeypatch):
    monkeypatch.setenv("LADDER_API_KEY", "live-test-key")
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["Authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "q1", "quotes": [
            {"coverage": 500000, "monthly_premium": 24.5, "term": 20, "daily_price": 0.8}]})

    p = LadderProvider(transport=httpx.MockTransport(handler))
    r = req(zipcode="94105", height_inches=70, weight_pounds=175, household_income=120000)
    assert p.supports(r) == (True, None)
    quotes = asyncio.run(p.quote(r))
    assert seen["url"].endswith("/api/v1/quoter")
    assert seen["auth"] == "Bearer live-test-key"
    assert seen["body"]["tobacco_use"] == "no" and seen["body"]["zipcode"] == "94105"
    assert quotes[0].carrier == "Ladder" and quotes[0].monthly_premium == 24.5
    assert not quotes[0].is_estimate


def test_ladder_skips_when_details_missing():
    ok, why = LadderProvider().supports(req())
    assert not ok and "zipcode" in why


# ── Ethos adapter ───────────────────────────────────────────────────────────

def test_ethos_token_then_quotes(monkeypatch):
    monkeypatch.setenv("ETHOS_API_ACCESS_TOKEN", "abc123")
    ethos_mod._token_cache.clear()
    calls = []

    def handler(request: httpx.Request):
        calls.append(request)
        if request.url.path == "/v3/quote_token":
            assert request.headers["Authorization"] == "Basic abc123"
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 86400})
        assert request.headers["Authorization"] == "Bearer tok"
        assert request.url.params["region"] == "CA"
        return httpx.Response(200, json={"quotes": [
            {"category": "term life", "issueType": "simplified", "coverage": 500000,
             "monthlyPremium": 27.1, "term": 20},
            {"category": "whole life", "issueType": "guaranteed", "coverage": 20000,
             "monthlyPremium": 90.0},
        ], "recommended": 0, "minCoverage": 20000, "maxCoverage": 2000000})

    quotes = asyncio.run(EthosProvider(transport=httpx.MockTransport(handler)).quote(req()))
    assert [q.product_name for q in quotes] == ["Ethos 20-year term"]     # whole life filtered out
    assert quotes[0].issue_type == "simplified"


def test_ethos_400_means_no_quote(monkeypatch):
    monkeypatch.setenv("ETHOS_API_ACCESS_TOKEN", "abc123")
    ethos_mod._token_cache.clear()

    def handler(request):
        if request.url.path == "/v3/quote_token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 86400})
        return httpx.Response(400, json={"error": "ineligible"})

    assert asyncio.run(EthosProvider(transport=httpx.MockTransport(handler)).quote(req())) == []


# ── Service: side by side, fallbacks, the live switch ───────────────────────

class FakeProvider:
    def __init__(self, name, quotes=None, fail=False, configured=True):
        self.name, self._quotes, self._fail, self._configured = name, quotes or [], fail, configured

    def configured(self):
        return self._configured

    def supports(self, r):
        return True, None

    async def quote(self, r):
        if self._fail:
            raise RuntimeError("boom")
        return self._quotes


def live_quote(provider, premium):
    from api.quotes.models import Quote
    return Quote(provider=provider, carrier=provider.title(), product_name="term",
                 product_type="term_life", monthly_premium=premium, coverage=500000, term=20)


def test_no_providers_configured_gives_estimates(monkeypatch):
    monkeypatch.setenv("LIVE_QUOTES_ENABLED", "true")
    res = asyncio.run(get_quotes(req(), [FakeProvider("a", configured=False)]))
    assert res.estimated and all(q.is_estimate for q in res.quotes)
    assert res.sources[0].status == "not_configured"


def test_live_switch_off_never_calls_carriers(monkeypatch):
    monkeypatch.delenv("LIVE_QUOTES_ENABLED", raising=False)
    res = asyncio.run(get_quotes(req(), [FakeProvider("a", [live_quote("a", 20)])]))
    assert res.estimated
    assert res.sources[0].status == "disabled"


def test_side_by_side_sorted_and_one_failure_tolerated(monkeypatch):
    monkeypatch.setenv("LIVE_QUOTES_ENABLED", "true")
    res = asyncio.run(get_quotes(req(), [
        FakeProvider("ladder", [live_quote("ladder", 30)]),
        FakeProvider("ethos", [live_quote("ethos", 25)]),
        FakeProvider("broken", fail=True),
    ]))
    assert not res.estimated
    assert [q.provider for q in res.quotes] == ["ethos", "ladder"]
    assert {s.provider: s.status for s in res.sources}["broken"] == "error"


# ── Endpoint ────────────────────────────────────────────────────────────────

def test_quotes_endpoint_offline(monkeypatch):
    logged = {}

    async def fake_log(data):
        logged.update(data)
        return "a1"

    monkeypatch.setattr(quotes_route, "log_audit", fake_log)
    client = TestClient(app)
    r = client.post("/quotes", json={**BASE, "birth_date": "1990-05-01", "zipcode": "94105"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["estimated"] is True
    assert "not quotes from any insurer" in body["disclaimer"]
    assert logged["agent_name"] == "quotes"
    assert "birth_date" not in logged["output"]["request"]      # no personal identifiers logged


def test_quotes_endpoint_rejects_bad_term():
    r = TestClient(app).post("/quotes", json={**BASE, "term": 12})
    assert r.status_code == 422
