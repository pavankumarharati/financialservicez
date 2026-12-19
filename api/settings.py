"""
Small helpers for telling real credentials from the placeholders in
.env.example, so local dev runs fully offline (no LLM or carrier calls)
until real keys are filled in.
"""
import os

_PLACEHOLDERS = {"", "sandbox_key", "sk-ant-...", "sk-...", "your_client_id", "your_sandbox_secret"}


def has_real_key(name: str) -> bool:
    value = os.environ.get(name, "").strip()
    return value not in _PLACEHOLDERS and not value.endswith("...")


def llm_available() -> bool:
    """True when a real Anthropic API key is configured."""
    return has_real_key("ANTHROPIC_API_KEY")
