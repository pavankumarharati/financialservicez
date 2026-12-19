from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from enum import Enum


class LifeStage(str, Enum):
    single_no_deps = "single_no_deps"
    married_no_kids = "married_no_kids"
    has_kids = "has_kids"
    single_parent = "single_parent"
    empty_nester = "empty_nester"


class AgeBand(str, Enum):
    under_30 = "under_30"
    age_30_44 = "30_44"
    age_45_54 = "45_54"
    age_55_64 = "55_64"
    age_65_plus = "65_plus"


class IncomeBand(str, Enum):
    under_40k = "under_40k"
    band_40k_75k = "40k_75k"
    band_75k_150k = "75k_150k"
    band_150k_300k = "150k_300k"
    over_300k = "over_300k"


class LifeInsuranceStatus(str, Enum):
    none = "none"
    employer_only = "employer_only"
    personal_only = "personal_only"
    both = "both"
    not_sure = "not_sure"


class CoverageAmount(str, Enum):
    less_than_1x = "less_than_1x"
    one_to_5x = "1_to_5x"
    five_to_10x = "5_to_10x"
    more_than_10x = "more_than_10x"
    unknown = "unknown"


class MortgageDebt(str, Enum):
    mortgage_only = "mortgage_only"
    debt_only = "debt_only"
    both = "both"
    no_debt = "no_debt"
    renting = "renting"


class RetirementStatus(str, Enum):
    on_track = "on_track"
    contributing_behind = "contributing_behind"
    forgotten_401k = "forgotten_401k"
    barely_started = "barely_started"
    nothing = "nothing"


class EstatePlanning(str, Enum):
    yes_current = "yes_current"
    yes_outdated = "yes_outdated"
    no_planning_to = "no_planning_to"
    no_not_priority = "no_not_priority"
    what_is_it = "what_is_it"


class QuizAnswers(BaseModel):
    life_stage: LifeStage
    income_band: IncomeBand
    life_insurance: LifeInsuranceStatus
    coverage_amount: CoverageAmount
    mortgage_debt: MortgageDebt
    retirement: RetirementStatus
    estate_planning: EstatePlanning
    email: EmailStr
    state: Optional[str] = "CA"
    # Optional so older clients keep working; scoring is more accurate with them.
    age_band: Optional[AgeBand] = None
    dependents: Optional[int] = Field(default=None, ge=0, le=12)


class ScoreResponse(BaseModel):
    score: int
    label: str
    color: str                          # critical|underprotected|partial|well|optimized
    life_insurance_pts: int
    mortgage_debt_pts: int
    retirement_pts: int
    estate_planning_pts: int
    life_stage_pts: int
    gaps: list[dict]
    recommendations_preview: list[dict]  # top 3 teasers before email gate
    user_id: str
    score_id: str
    gap_analysis: str = ""
    needs: dict = {}                     # needs analysis behind the score
