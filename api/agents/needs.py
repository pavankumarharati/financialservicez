"""
Needs analysis — how much protection this person actually needs.

Pure functions, no I/O, so the score and the recommendations always agree and
are easy to test. Inputs are the quiz answers (a dict); outputs are plain
numbers and booleans.

Approach (simplified DIME / income-replacement method):
  need (in multiples of income) =
      years of income the household would need replaced
    + mortgage / debt payoff
  scaled down with age (fewer working years left).

A person with no one depending on their income has no income-replacement
need. Their debts are settled from their estate, so life insurance is at most
a small final-expense policy.
"""
from dataclasses import dataclass, asdict

INCOME_MIDPOINT_USD = {
    "under_40k": 30_000,
    "40k_75k": 57_500,
    "75k_150k": 112_500,
    "150k_300k": 225_000,
    "over_300k": 400_000,
}

# Coverage the person says they have, as a multiple of income.
COVERAGE_MULTIPLE = {
    "less_than_1x": 0.5,
    "1_to_5x": 3.0,
    "5_to_10x": 7.5,
    "more_than_10x": 12.0,
    "unknown": 1.5,       # typical employer group cover is 1-2x salary
}

# Default number of financial dependents when the quiz didn't ask.
DEFAULT_DEPENDENTS = {
    "single_no_deps": 0,
    "married_no_kids": 1,     # partner who relies on shared income
    "has_kids": 2,
    "single_parent": 1,
    "empty_nester": 0,
}

# Years of income to replace, before debts and age scaling.
BASE_INCOME_YEARS = {
    "single_no_deps": 0,
    "married_no_kids": 5,
    "has_kids": 10,
    "single_parent": 10,
    "empty_nester": 2,
}

DEBT_MULTIPLE = {
    "mortgage_only": 3.0,
    "debt_only": 1.0,
    "both": 4.0,
    "no_debt": 0.0,
    "renting": 0.0,
}

# Fewer working years left means less income to replace.
AGE_FACTOR = {
    "under_30": 1.0,
    "30_44": 1.0,
    "45_54": 0.8,
    "55_64": 0.5,
    "65_plus": 0.25,
}

HIGH_INCOME = {"150k_300k", "over_300k"}


@dataclass
class Needs:
    age_band: str | None
    dependents: int
    has_dependents: bool
    has_mortgage: bool
    has_debt: bool
    income_usd: int
    need_multiple: float          # income multiples of cover needed
    coverage_multiple: float      # income multiples of cover held
    coverage_ratio: float         # 0..1, share of the need that's covered
    coverage_gap_usd: int         # dollars of cover still missing
    portable: bool                # False when all cover is through an employer

    def to_dict(self) -> dict:
        return asdict(self)


def _dependents(answers: dict) -> int:
    value = answers.get("dependents")
    if value is not None:
        return max(0, int(value))
    return DEFAULT_DEPENDENTS.get(answers.get("life_stage", ""), 0)


def assess_needs(answers: dict) -> Needs:
    stage = answers.get("life_stage", "single_no_deps")
    age_band = answers.get("age_band")
    dependents = _dependents(answers)
    mortgage_debt = answers.get("mortgage_debt", "no_debt")
    has_mortgage = mortgage_debt in ("mortgage_only", "both")
    has_debt = mortgage_debt in ("debt_only", "both")
    income = INCOME_MIDPOINT_USD.get(answers.get("income_band", ""), 57_500)

    has_dependents = dependents > 0
    if has_dependents:
        years = BASE_INCOME_YEARS.get(stage, 5)
        if stage in ("single_no_deps", "empty_nester"):
            # The quiz said "no dependents" by stage but the user gave a count.
            years = 5
        if stage == "has_kids" and dependents > 2:
            years += min(dependents - 2, 3)        # +1 year per extra child, max +3
        need = (years + DEBT_MULTIPLE.get(mortgage_debt, 0.0)) * AGE_FACTOR.get(age_band, 1.0)
    else:
        need = 0.0      # no one relies on this income; debts settle from the estate

    status = answers.get("life_insurance", "none")
    if status == "none":
        held = 0.0
    elif status == "not_sure":
        held = 1.0
    else:
        held = COVERAGE_MULTIPLE.get(answers.get("coverage_amount", "unknown"), 1.5)

    ratio = 1.0 if need == 0 else min(held / need, 1.0)
    gap_usd = int(max(need - held, 0.0) * income)
    # Round the gap to the nearest $50k: what a person would actually buy.
    gap_usd = int(round(gap_usd / 50_000) * 50_000)

    return Needs(
        age_band=age_band,
        dependents=dependents,
        has_dependents=has_dependents,
        has_mortgage=has_mortgage,
        has_debt=has_debt,
        income_usd=income,
        need_multiple=round(need, 2),
        coverage_multiple=held,
        coverage_ratio=round(ratio, 3),
        coverage_gap_usd=gap_usd,
        portable=status not in ("employer_only",),
    )
