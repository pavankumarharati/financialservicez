"""
Illustrative premium estimates, used when no live quote source is set up.

These are NOT carrier quotes. The rate tables are rough market averages so
people see a realistic ballpark and can compare terms; every row is marked
is_estimate=True with no carrier name or apply link.
"""
from api.quotes.models import Quote, QuoteRequest, ProductType, Sex, HealthClass

PROVIDER = "estimate"

# Term life: annual $ per $1,000 of cover, 20-year term, male, non-smoker,
# preferred health. Interpolated between ages.
TERM_RATE_BY_AGE = [(18, 0.45), (25, 0.45), (30, 0.50), (35, 0.55), (40, 0.70), (45, 1.15),
                    (50, 1.95), (55, 3.60), (60, 6.00), (65, 10.0), (70, 17.0), (75, 28.0)]
TERM_FACTOR = {10: 0.70, 15: 0.85, 20: 1.00, 25: 1.25, 30: 1.50}

# Final expense (small whole life): annual $ per $1,000, male, non-smoker.
FE_RATE_BY_AGE = [(45, 24.0), (50, 30.0), (55, 36.0), (60, 45.0), (65, 57.0),
                  (70, 72.0), (75, 98.0), (80, 130.0), (85, 175.0)]

HEALTH_FACTOR = {HealthClass.excellent: 0.85, HealthClass.above: 1.0,
                 HealthClass.average: 1.30, HealthClass.below: 1.60}
POLICY_FEE_ANNUAL = 40.0


def _interp(table, age):
    if age <= table[0][0]:
        return table[0][1]
    for (a0, r0), (a1, r1) in zip(table, table[1:]):
        if a0 <= age <= a1:
            return r0 + (r1 - r0) * (age - a0) / (a1 - a0)
    return table[-1][1]


def estimate_annual(req: QuoteRequest, term: int | None = None) -> float:
    age = req.resolved_age()
    per_thousand = req.coverage / 1000
    if req.product_type == ProductType.final_expense:
        rate = _interp(FE_RATE_BY_AGE, age)
        rate *= 0.80 if req.sex == Sex.female else 1.0
        rate *= 1.40 if req.tobacco else 1.0
        return round(rate * per_thousand + POLICY_FEE_ANNUAL, 2)
    rate = _interp(TERM_RATE_BY_AGE, age)
    rate *= TERM_FACTOR[term or req.term or 20]
    rate *= 0.82 if req.sex == Sex.female else 1.0
    rate *= 2.80 if req.tobacco else 1.0
    rate *= HEALTH_FACTOR[req.health_class]
    return round(rate * per_thousand + POLICY_FEE_ANNUAL, 2)


def estimate_quotes(req: QuoteRequest) -> list[Quote]:
    """One estimate for the requested term, plus other terms to compare."""
    note = "Estimate from average market rates, not a quote from any insurer."
    if req.product_type == ProductType.final_expense:
        annual = estimate_annual(req)
        return [Quote(provider=PROVIDER, carrier="Estimate", product_name="Final expense (whole life)",
                      product_type=req.product_type, monthly_premium=round(annual / 12, 2),
                      annual_premium=annual, coverage=req.coverage, is_estimate=True, note=note)]
    terms = sorted({req.term, 10, 20, 30})
    out = []
    for t in terms:
        if req.resolved_age() + t > 90:
            continue
        annual = estimate_annual(req, t)
        out.append(Quote(provider=PROVIDER, carrier="Estimate", product_name=f"{t}-year term",
                         product_type=req.product_type, monthly_premium=round(annual / 12, 2),
                         annual_premium=annual, coverage=req.coverage, term=t,
                         is_estimate=True, note=note))
    return out
