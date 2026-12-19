from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class ProductType(str, Enum):
    term_life = "term_life"
    final_expense = "final_expense"


class Sex(str, Enum):
    male = "male"
    female = "female"


class HealthClass(str, Enum):
    excellent = "excellent"     # preferred plus
    above = "above"             # preferred
    average = "average"         # standard plus
    below = "below"             # standard


class QuoteRequest(BaseModel):
    product_type: ProductType = ProductType.term_life
    birth_date: Optional[date] = None
    age: Optional[int] = Field(default=None, ge=18, le=85)
    sex: Sex
    state: str = Field(min_length=2, max_length=2)
    zipcode: Optional[str] = Field(default=None, pattern=r"^\d{5}$")
    tobacco: bool = False
    health_class: HealthClass = HealthClass.above
    coverage: int = Field(ge=5_000, le=10_000_000)
    term: Optional[int] = None          # years; term life only
    # Extra fields some carriers need for an accurate quote (e.g. Ladder).
    height_inches: Optional[int] = Field(default=None, ge=48, le=96)
    weight_pounds: Optional[int] = Field(default=None, ge=70, le=500)
    household_income: Optional[int] = Field(default=None, ge=0)
    child_count: Optional[int] = Field(default=None, ge=0, le=6)

    @model_validator(mode="after")
    def _check(self):
        if self.birth_date is None and self.age is None:
            raise ValueError("Give birth_date or age")
        self.state = self.state.upper()
        if self.product_type == ProductType.term_life:
            if self.term is None:
                self.term = 20
            if self.term not in (10, 15, 20, 25, 30):
                raise ValueError("term must be 10, 15, 20, 25 or 30")
        else:
            self.term = None
        return self

    def resolved_age(self, today: date | None = None) -> int:
        if self.birth_date:
            t = today or date.today()
            b = self.birth_date
            return t.year - b.year - ((t.month, t.day) < (b.month, b.day))
        return int(self.age)

    def resolved_birth_date(self, today: date | None = None) -> date:
        """Carriers want a date of birth; from an age, use mid-year."""
        if self.birth_date:
            return self.birth_date
        t = today or date.today()
        return date(t.year - int(self.age), 1, 1) if (t.month, t.day) >= (7, 1) \
            else date(t.year - int(self.age) - 1, 7, 1)


class Quote(BaseModel):
    provider: str                       # which integration produced it
    carrier: str                        # who issues the policy
    product_name: str
    product_type: ProductType
    monthly_premium: float
    annual_premium: Optional[float] = None
    coverage: int
    term: Optional[int] = None
    am_best_rating: Optional[str] = None
    issue_type: Optional[str] = None    # standard / simplified / guaranteed
    apply_url: Optional[str] = None
    is_estimate: bool = False
    note: Optional[str] = None


class SourceStatus(BaseModel):
    provider: str
    status: str                         # live | not_configured | disabled | error | no_quotes
    message: Optional[str] = None
    count: int = 0


class QuoteResponse(BaseModel):
    quotes: list[Quote]
    sources: list[SourceStatus]
    estimated: bool                     # True when only estimates are shown
    disclaimer: str
