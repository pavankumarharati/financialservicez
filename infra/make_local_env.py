#!/usr/bin/env python3
"""
Create a local .env from .env.example with freshly generated secrets for the
self-hosted Supabase stack (JWT secret, anon + service_role keys, Postgres
password). Third-party keys (Anthropic, Plaid, carriers...) stay as
placeholders; the app runs offline until you fill them in.

Usage:  python3 infra/make_local_env.py          (refuses to overwrite .env)
"""
import base64, hashlib, hmac, json, re, secrets, sys, time
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src, dst = root / ".env.example", root / ".env"
if dst.exists() and "--force" not in sys.argv:
    sys.exit(".env already exists; pass --force to replace it.")


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def jwt(payload: dict, secret: str) -> str:
    head = b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = b64(hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
    return f"{head}.{body}.{sig}"


secret = secrets.token_urlsafe(40)
now = int(time.time())
exp = now + 10 * 365 * 86400
anon = jwt({"role": "anon", "iss": "supabase", "iat": now, "exp": exp}, secret)
service = jwt({"role": "service_role", "iss": "supabase", "iat": now, "exp": exp}, secret)

values = {
    "JWT_SECRET": secret,
    "SUPABASE_ANON_KEY": anon,
    "NEXT_PUBLIC_SUPABASE_ANON_KEY": anon,
    "SUPABASE_SERVICE_KEY": service,
    "POSTGRES_PASSWORD": secrets.token_urlsafe(18),
    "LANGFUSE_NEXTAUTH_SECRET": secrets.token_urlsafe(24),
    "DOCUMENT_WEBHOOK_SECRET": secrets.token_hex(32),
}
text = src.read_text()
for key, val in values.items():
    text = re.sub(rf"^{key}=.*$", f"{key}={val}", text, flags=re.M)
dst.write_text(text)
dst.chmod(0o600)
print(f"Wrote {dst} with fresh local secrets.")

# Next.js reads web/.env.local, not the root .env, during `npm run dev`.
web_env = root / "web" / ".env.local"
if web_env.parent.exists() and (not web_env.exists() or "--force" in sys.argv):
    web_env.write_text(
        "NEXT_PUBLIC_API_URL=http://localhost:8000\n"
        "API_URL=http://localhost:8000\n"
        "NEXT_PUBLIC_SUPABASE_URL=http://localhost:54321\n"
        f"NEXT_PUBLIC_SUPABASE_ANON_KEY={anon}\n"
    )
    print(f"Wrote {web_env}")
