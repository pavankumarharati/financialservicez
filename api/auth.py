"""
Sign-in support. The web app signs people in with Supabase Auth and sends the
access token as `Authorization: Bearer <token>`. We ask Supabase who the token
belongs to, then link that account to the quiz user with the same email.
"""
from dataclasses import dataclass
from fastapi import Header, HTTPException

from api.db.client import get_supabase


@dataclass
class AuthUser:
    id: str
    email: str
    email_confirmed: bool


def _verify(token: str) -> AuthUser | None:
    try:
        res = get_supabase().auth.get_user(token)
    except Exception:
        return None
    user = getattr(res, "user", None)
    if not user or not user.email:
        return None
    return AuthUser(id=str(user.id), email=user.email.lower(),
                    email_confirmed=bool(getattr(user, "email_confirmed_at", None)))


def _token(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip() or None
    return None


async def current_user(authorization: str | None = Header(None)) -> AuthUser:
    """FastAPI dependency: the signed-in user, or 401."""
    token = _token(authorization)
    user = _verify(token) if token else None
    if not user:
        raise HTTPException(status_code=401, detail="Sign in required")
    return user


async def optional_user(authorization: str | None = Header(None)) -> AuthUser | None:
    """FastAPI dependency: the signed-in user if a valid token was sent."""
    token = _token(authorization)
    return _verify(token) if token else None


def link_user(auth: AuthUser) -> str | None:
    """
    Return the users.id for this account, linking or creating the row.
    An existing quiz row is only linked by email when the email is confirmed,
    so nobody can claim someone else's scores by signing up with their address.
    """
    sb = get_supabase()
    linked = sb.table("users").select("id").eq("auth_user_id", auth.id).execute()
    if linked.data:
        return linked.data[0]["id"]
    if not auth.email_confirmed:
        return None
    by_email = sb.table("users").select("id, auth_user_id").eq("email", auth.email).execute()
    if by_email.data:
        row = by_email.data[0]
        if row.get("auth_user_id") and row["auth_user_id"] != auth.id:
            return None
        sb.table("users").update({"auth_user_id": auth.id}).eq("id", row["id"]).execute()
        return row["id"]
    created = sb.table("users").insert({"email": auth.email, "auth_user_id": auth.id}).execute()
    return created.data[0]["id"]
