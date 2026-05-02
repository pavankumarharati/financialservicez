from pydantic import BaseModel
from typing import Optional
from enum import Enum


class ProductType(str, Enum):
    term_life = "term_life"
    iul = "iul"
    rollover_401k = "401k_rollover"
    will_trust = "will_trust"
    final_expense = "final_expense"


class RecommendationCard(BaseModel):
    id: str
    product_type: ProductType
    carrier: str
    headline: str
    body: str
    cta_label: str
    cta_url: str
    approval_odds: str              # "High" | "Medium" | "Low"
    estimated_savings_label: str    # "Protect $550K for $28/mo"
    disclaimer: str
    rank: int


class RecommendationsResponse(BaseModel):
    user_id: str
    score_id: str
    recommendations: list[RecommendationCard]
    compliance_cleared: bool
    audit_id: str
