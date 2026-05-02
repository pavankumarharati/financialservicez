"""
Seed carrier product embeddings into Supabase for RAG-based recommendation matching.
Run once: python api/db/seed_products.py
"""
import os
import asyncio
from anthropic import Anthropic

client = Anthropic()

PRODUCTS = [
    {
        "carrier": "Ladder Life",
        "product_name": "Ladder Term Life",
        "product_type": "term_life",
        "description": "Instant-issue term life insurance. No medical exam up to $3M. Online application. API-embedded. Best for ages 20-60 with dependents or mortgage. Commission $300-700 per placed policy.",
        "commission_min_usd": 300,
        "commission_max_usd": 700,
        "eligibility_states": ["CA", "TX", "FL", "NY", "WA", "IL", "PA", "OH", "GA", "NC"],
        "metadata": {"api": True, "instant_issue": True, "exam_required": False}
    },
    {
        "carrier": "Bestow",
        "product_name": "Bestow Term Life",
        "product_type": "term_life",
        "description": "No-exam term life up to $1.5M. Fully digital. Ages 18-60. Decision in minutes. Ideal for freelancers, gig workers, first-time buyers. Commission $300-700/policy.",
        "commission_min_usd": 300,
        "commission_max_usd": 700,
        "eligibility_states": ["CA", "TX", "FL", "NY", "WA", "IL", "PA"],
        "metadata": {"api": True, "instant_issue": True, "exam_required": False}
    },
    {
        "carrier": "Ethos Life",
        "product_name": "Ethos Term Life",
        "product_type": "term_life",
        "description": "Term life 10-30 year. Coverage $20K-$2M. Ages 20-65. No exam for most applicants. Partner API available. Commission $200-600/policy.",
        "commission_min_usd": 200,
        "commission_max_usd": 600,
        "eligibility_states": ["CA", "TX", "FL", "NY", "WA"],
        "metadata": {"api": True, "instant_issue": False, "exam_required": False}
    },
    {
        "carrier": "Pacific Life",
        "product_name": "Discovery Xelerator IUL",
        "product_type": "iul",
        "description": "Indexed Universal Life with S&P 500 and Nasdaq 100 index options. Cash value accumulation. Death benefit. Best for high-income earners 30-55 looking for tax-advantaged growth alongside protection. Commission 90-120% first-year premium.",
        "commission_min_usd": 1100,
        "commission_max_usd": 5000,
        "eligibility_states": ["CA", "TX", "FL", "NY", "WA", "IL"],
        "metadata": {"api": False, "exam_required": True, "suitability_required": True}
    },
    {
        "carrier": "Capitalize",
        "product_name": "401k Rollover Discovery",
        "product_type": "401k_rollover",
        "description": "Find forgotten 401k accounts from past employers. Execute rollover to IRA. Average forgotten account $55K. Over $1.65T in stranded retirement assets in US. Commission $1500-5000 per completed rollover.",
        "commission_min_usd": 1500,
        "commission_max_usd": 5000,
        "eligibility_states": ["ALL"],
        "metadata": {"api": True, "requires_series_65": True, "ria_partner_ok": True}
    },
    {
        "carrier": "Trust & Will",
        "product_name": "Online Will & Trust",
        "product_type": "will_trust",
        "description": "Fully digital will, trust, and estate plan. Completed in minutes. Legally valid in all 50 states. Affiliate model. No license needed. 55% of Americans have no will. Commission $80-180 per completed plan.",
        "commission_min_usd": 80,
        "commission_max_usd": 180,
        "eligibility_states": ["ALL"],
        "metadata": {"affiliate": True, "no_license_required": True, "launch_today": True}
    },
    {
        "carrier": "Mutual of Omaha",
        "product_name": "Final Expense Whole Life",
        "product_type": "final_expense",
        "description": "Guaranteed issue whole life. No medical exam. Coverage $5K-$25K. Ages 45-85. Covers funeral and end-of-life costs (avg $12,400). Best for age 50+ demographic. Commission 80-110% first-year premium, avg $400-1200/policy.",
        "commission_min_usd": 400,
        "commission_max_usd": 1200,
        "eligibility_states": ["ALL"],
        "metadata": {"api": False, "fmo_required": True, "guaranteed_issue": True}
    },
    {
        "carrier": "AIG / Corebridge",
        "product_name": "Final Expense Life",
        "product_type": "final_expense",
        "description": "Simplified issue final expense. Guaranteed acceptance option. Ages 50-80. $5K-$25K coverage. Funeral cost protection. Commission 80-100% first-year premium.",
        "commission_min_usd": 400,
        "commission_max_usd": 1100,
        "eligibility_states": ["ALL"],
        "metadata": {"api": False, "fmo_required": True, "guaranteed_issue": True}
    },
]


def embed_text(text: str) -> list[float]:
    # Use Voyage AI or OpenAI for embeddings — fallback to text-embedding-3-small via openai
    # For now returns placeholder — wire real embedding API in production
    import openai
    oc = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = oc.embeddings.create(model="text-embedding-3-small", input=text)
    return response.data[0].embedding


async def seed():
    from api.db.client import get_supabase
    sb = get_supabase()

    for product in PRODUCTS:
        text = f"{product['product_name']} {product['carrier']} {product['description']}"
        embedding = embed_text(text)
        sb.table("product_embeddings").upsert({
            **product,
            "embedding": embedding,
            "eligibility_states": product["eligibility_states"],
        }).execute()
        print(f"✓ seeded {product['carrier']} — {product['product_name']}")

    print("\nAll products seeded.")


if __name__ == "__main__":
    asyncio.run(seed())
