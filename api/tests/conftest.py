import os

# Tests run fully offline: no LLM, carrier, Langfuse or database calls.
for var in ("ANTHROPIC_API_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY",
            "LADDER_API_KEY", "CAPITALIZE_API_KEY",
            "ETHOS_API_ACCESS_TOKEN", "LIVE_QUOTES_ENABLED"):
    os.environ.pop(var, None)
os.environ.setdefault("DOCUMENT_WEBHOOK_SECRET", "test-secret")
