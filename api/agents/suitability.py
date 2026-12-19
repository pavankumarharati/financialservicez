"""
Suitability rules — which products a person may be shown at all.

Runs BEFORE any ranking (rule-based or Claude), so a product that doesn't fit
can never be recommended, whatever the ranker says. Every decision carries a
plain-English reason that is stored with the recommendation for the audit log.

Principles:
  * Need first: only suggest cover when someone depends on the income or a
    real gap exists.
  * Cheapest suitable product first: term before permanent cover.
  * IUL only for people who already max tax-advantaged retirement saving,
    have high income, dependents, and many working years left.
  * Never pitch a product the person already has handled.
"""
from api.agents.needs import Needs, assess_needs, HIGH_INCOME

IUL_AGE_BANDS = {"30_44", "45_54"}
FINAL_EXPENSE_AGE_BANDS = {"55_64", "65_plus"}
TERM_MAX_AGE_BANDS = {"under_30", "30_44", "45_54", "55_64"}   # term gets costly / unavailable 65+


def _usd(n: int) -> str:
    return f"${n:,.0f}"


def evaluate(answers: dict, needs: Needs | None = None) -> dict:
    """
    Return {"eligible": [{product_type, reason, priority}], "excluded": [{product_type, reason}]}
    sorted by priority (lower first).
    """
    n = needs or assess_needs(answers)
    age = answers.get("age_band")
    income_band = answers.get("income_band")
    retirement = answers.get("retirement")
    estate = answers.get("estate_planning")
    eligible, excluded = [], []

    def ok(pt, reason, priority):
        eligible.append({"product_type": pt, "reason": reason, "priority": priority})

    def no(pt, reason):
        excluded.append({"product_type": pt, "reason": reason})

    # ── Term life ──────────────────────────────────────────────────────────
    if not n.has_dependents:
        no("term_life", "No one depends on this income, so there is no income to replace.")
    elif n.coverage_ratio >= 1.0 and n.portable:
        no("term_life", "Existing cover already meets the estimated need.")
    elif age is not None and age not in TERM_MAX_AGE_BANDS:
        no("term_life", "Term cover is rarely available or affordable at 65+.")
    else:
        reason = (
            f"{n.dependents} dependent(s) rely on this income; estimated cover gap "
            f"about {_usd(n.coverage_gap_usd)}."
        )
        if not n.portable:
            reason += " Current cover is employer-only and ends with the job."
        ok("term_life", reason, 0 if n.coverage_ratio < 0.5 else 1)

    # ── Final expense ──────────────────────────────────────────────────────
    if age in FINAL_EXPENSE_AGE_BANDS and (n.coverage_multiple == 0 or not n.portable):
        ok("final_expense", "Age 55+ with no personal policy: a small whole life policy covers end-of-life costs.", 2)
    else:
        no("final_expense", "Only suggested at age 55+ without a personal policy.")

    # ── IUL ────────────────────────────────────────────────────────────────
    iul_blockers = []
    if income_band not in HIGH_INCOME:
        iul_blockers.append("income under $150k")
    if age not in IUL_AGE_BANDS:
        iul_blockers.append("age not 30-54 (or not given)")
    if not n.has_dependents:
        iul_blockers.append("no dependents")
    if retirement != "on_track":
        iul_blockers.append("not yet maxing 401(k)/IRA")
    if iul_blockers:
        no("iul", "Not suitable: " + ", ".join(iul_blockers) + ".")
    else:
        ok("iul", "High income, dependents, already maxing 401(k)/IRA: permanent cover with "
                  "cash value linked to an index may fit, after term needs are met.", 4)

    # ── 401(k) rollover ────────────────────────────────────────────────────
    if retirement == "forgotten_401k":
        ok("401k_rollover", "Has old 401(k)s from past jobs that could be consolidated.", 1)
    else:
        no("401k_rollover", "No old 401(k) reported.")

    # ── Will / trust ───────────────────────────────────────────────────────
    if estate == "yes_current":
        no("will_trust", "Already has an up-to-date will or estate plan.")
    else:
        urgent = n.has_dependents or n.has_mortgage
        ok("will_trust",
           "Has dependents or a home but no current will." if urgent
           else "No current will; a simple online will names who inherits.",
           1 if urgent else 3)

    eligible.sort(key=lambda e: e["priority"])
    return {"eligible": eligible, "excluded": excluded}


def eligible_types(answers: dict) -> set[str]:
    return {e["product_type"] for e in evaluate(answers)["eligible"]}
