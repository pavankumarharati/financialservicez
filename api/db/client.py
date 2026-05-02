import os
from supabase import create_client, Client
from functools import lru_cache


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    url = os.environ["SUPABASE_URL"]
    key = os.environ["SUPABASE_SERVICE_KEY"]   # service role — server only
    return create_client(url, key)


async def save_score(user_id: str, score_data: dict) -> str:
    sb = get_supabase()
    result = sb.table("protection_scores").insert({
        "user_id": user_id,
        **score_data
    }).execute()
    return result.data[0]["id"]


async def save_recommendation(rec_data: dict) -> str:
    sb = get_supabase()
    result = sb.table("recommendations").insert(rec_data).execute()
    return result.data[0]["id"]


async def log_audit(audit_data: dict) -> str:
    sb = get_supabase()
    result = sb.table("audit_log").insert(audit_data).execute()
    return result.data[0]["id"]


async def get_or_create_user(email: str, profile: dict) -> str:
    sb = get_supabase()
    existing = sb.table("users").select("id").eq("email", email).execute()
    if existing.data:
        user_id = existing.data[0]["id"]
        sb.table("users").update(profile).eq("id", user_id).execute()
        return user_id
    result = sb.table("users").insert({"email": email, **profile}).execute()
    return result.data[0]["id"]


async def get_product_embeddings(embedding: list[float], limit: int = 10) -> list[dict]:
    sb = get_supabase()
    result = sb.rpc("match_products", {
        "query_embedding": embedding,
        "match_count": limit
    }).execute()
    return result.data
