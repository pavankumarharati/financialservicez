"""
Langfuse observability — wraps every agent call.
One import, one decorator, traces tokens + latency + inputs/outputs for all agents.
"""
import os
import time
import functools
from typing import Callable, Any
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler


def get_langfuse() -> Langfuse | None:
    pk = os.environ.get("LANGFUSE_PUBLIC_KEY")
    sk = os.environ.get("LANGFUSE_SECRET_KEY")
    host = os.environ.get("LANGFUSE_HOST", "https://cloud.langfuse.com")
    if not pk or not sk:
        return None
    return Langfuse(public_key=pk, secret_key=sk, host=host)


def get_langfuse_handler(session_id: str | None = None, user_id: str | None = None) -> CallbackHandler | None:
    """Return a LangChain-compatible Langfuse callback handler."""
    pk = os.environ.get("LANGFUSE_PUBLIC_KEY")
    sk = os.environ.get("LANGFUSE_SECRET_KEY")
    host = os.environ.get("LANGFUSE_HOST", "https://cloud.langfuse.com")
    if not pk or not sk:
        return None
    return CallbackHandler(
        public_key=pk,
        secret_key=sk,
        host=host,
        session_id=session_id,
        user_id=user_id,
    )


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

            user_id = kwargs.get("user_id") or (args[0] if args else None)
            trace = lf.trace(
                name=agent_name,
                user_id=str(user_id) if user_id else None,
                input={"args": str(args)[:500], "kwargs": str(kwargs)[:500]},
            )
            span = trace.span(name=f"{agent_name}_run")
            start = time.time()
            try:
                result = await fn(*args, **kwargs)
                latency = int((time.time() - start) * 1000)
                span.end(output=str(result)[:1000], metadata={"latency_ms": latency})
                trace.update(output=str(result)[:500])
                return result
            except Exception as e:
                span.end(output=f"ERROR: {e}", level="ERROR")
                raise
            finally:
                lf.flush()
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
    return {"callbacks": [handler]}
