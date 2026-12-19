"""
Langfuse observability — wraps every agent call.
One import, one decorator, traces tokens + latency + inputs/outputs for all agents.

Written for the Langfuse Python SDK v3+ (OpenTelemetry-based). Tracing is
best-effort: if Langfuse is not configured or unreachable, agents still run.
"""
import os
import time
import functools
import logging
from typing import Callable, Any

log = logging.getLogger(__name__)

_client = None


def _configured() -> bool:
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))


def get_langfuse():
    """Return a shared Langfuse client, or None when tracing isn't configured."""
    global _client
    if not _configured():
        return None
    if _client is None:
        try:
            from langfuse import Langfuse
            _client = Langfuse(
                public_key=os.environ["LANGFUSE_PUBLIC_KEY"],
                secret_key=os.environ["LANGFUSE_SECRET_KEY"],
                host=os.environ.get("LANGFUSE_HOST", "https://cloud.langfuse.com"),
            )
        except Exception as e:  # pragma: no cover - depends on env
            log.warning("Langfuse disabled: %s", e)
            return None
    return _client


def get_langfuse_handler(session_id: str | None = None, user_id: str | None = None):
    """Return a LangChain-compatible Langfuse callback handler, or None."""
    if get_langfuse() is None:
        return None
    try:
        from langfuse.langchain import CallbackHandler
        return CallbackHandler(public_key=os.environ["LANGFUSE_PUBLIC_KEY"])
    except Exception as e:  # pragma: no cover
        log.warning("Langfuse LangChain handler unavailable: %s", e)
        return None


def trace_agent(agent_name: str):
    """
    Decorator — wraps an async agent run function with Langfuse tracing.

    Usage:
        @trace_agent("score_agent")
        async def run_score_agent(answers: dict) -> dict:
            ...
    """
    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs) -> Any:
            lf = get_langfuse()
            if not lf:
                return await fn(*args, **kwargs)

            user_id = kwargs.get("user_id")
            start = time.time()
            with lf.start_as_current_observation(
                name=agent_name,
                as_type="agent",
                input={"args": str(args)[:500], "kwargs": str(kwargs)[:500]},
                metadata={"user_id": str(user_id)} if user_id else None,
            ) as span:
                try:
                    result = await fn(*args, **kwargs)
                    span.update(
                        output=str(result)[:1000],
                        metadata={"latency_ms": int((time.time() - start) * 1000)},
                    )
                    return result
                except Exception as e:
                    span.update(output=f"ERROR: {e}", level="ERROR")
                    raise
        return wrapper
    return decorator


def get_langgraph_config(user_id: str | None = None, session_id: str | None = None) -> dict:
    """
    Return LangGraph invoke config with Langfuse callbacks injected.
    Pass to agent.ainvoke(state, config=get_langgraph_config(user_id=...))
    """
    handler = get_langfuse_handler(session_id=session_id, user_id=user_id)
    if not handler:
        return {}
    metadata = {}
    if user_id:
        metadata["langfuse_user_id"] = str(user_id)
    if session_id:
        metadata["langfuse_session_id"] = str(session_id)
    return {"callbacks": [handler], "metadata": metadata}
