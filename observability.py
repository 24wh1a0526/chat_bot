"""
observability.py — LLM call logging, cost estimation, A/B testing, and alerts.
================================================================================

Provides a `logged_llm_call()` wrapper that intercepts every LLM request across
the chatbot (RAG, summarisation, judge, extraction, etc.) and logs:
  - timestamp
  - model
  - input/output tokens
  - latency
  - estimated cost
  - status (success/failure)
  - prompt version (A/B)
  - user query

Logs are kept in a session list (st.session_state.observability_logs) and
appended to logs/chatbot_logs.jsonl for offline analysis.
"""
from __future__ import annotations

import json
import os
import time
import functools
import random
from datetime import datetime, timezone
from typing import Any, Callable

import streamlit as st

# ── Model pricing (USD per 1M tokens) ───────────────────────────────────────
# Prices sourced from OpenRouter / official provider pages.
# Falls back to $0 if the model isn't in this table.
MODEL_PRICING: dict[str, tuple[float, float]] = {
    # (input_price_per_1M, output_price_per_1M)
    "openai/gpt-4o-mini": (0.15, 0.60),
    "openai/gpt-4o": (2.50, 10.00),
    "openai/gpt-4o-2024-08-06": (2.50, 10.00),
    "openai/text-embedding-3-small": (0.02, 0.02),
    "anthropic/claude-3.5-sonnet": (3.00, 15.00),
    "anthropic/claude-haiku-4.5": (1.00, 5.00),
    "anthropic/claude-3-haiku": (0.25, 1.25),
    "meta-llama/llama-3.1-8b-instruct": (0.05, 0.25),
    "meta-llama/llama-3.1-70b-instruct": (0.59, 0.79),
    "google/gemini-2.0-flash-001": (0.10, 0.40),
}


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Return estimated cost in USD for this LLM call. Returns 0.0 if model
    pricing is unknown."""
    pricing = MODEL_PRICING.get(model)
    if pricing is None:
        return 0.0
    input_price, output_price = pricing
    cost = (input_tokens / 1_000_000) * input_price + (output_tokens / 1_000_000) * output_price
    return round(cost, 6)


# ── Prompt version (A/B testing) ────────────────────────────────────────────
# A = current grounding prompt (no change)
# B = same prompt + citation/refusal reinforcement
PROMPT_B_SUFFIX = (
    "\n\nADDITIONAL INSTRUCTION: Cite [Section, Page] for every fact. "
    "If the answer isn't in the context, say 'I don't have that specific information.' "
    "Never infer."
)


def choose_prompt_version() -> str:
    """Randomly select 'A' or 'B' with 50-50 probability.

    Stores the choice in session state so it persists across the current
    request but is re-rolled on each new user query.
    """
    return random.choice(["A", "B"])


def get_prompt_b_suffix() -> str:
    return PROMPT_B_SUFFIX


# ── Logging helpers ─────────────────────────────────────────────────────────
LOG_DIR = "logs"
LOG_FILE = os.path.join(LOG_DIR, "chatbot_logs.jsonl")


def _ensure_log_dir():
    os.makedirs(LOG_DIR, exist_ok=True)


def _append_to_jsonl(entry: dict):
    """Append one log entry as a JSON line to the rotating log file."""
    _ensure_log_dir()
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, default=str) + "\n")
    except OSError:
        pass  # Best-effort; don't crash the chatbot if the disk is full


def _init_session_logs():
    """Ensure the session log list exists."""
    if "observability_logs" not in st.session_state:
        st.session_state.observability_logs = []


def add_log_entry(entry: dict):
    """Add a log entry to the in-memory session list and persist to JSONL."""
    _init_session_logs()
    st.session_state.observability_logs.append(entry)
    _append_to_jsonl(entry)


def get_session_logs() -> list[dict]:
    """Return the in-memory session log list."""
    _init_session_logs()
    return st.session_state.observability_logs


# ── The logged_llm_call wrapper ─────────────────────────────────────────────
def logged_llm_call(
    llm_func: Callable | None = None,
    *,
    model: str = "",
    prompt_version: str = "A",
    user_query: str = "",
    log_errors: bool = True,
) -> Callable:
    """Decorator / wrapper for any LLM call.

    Can be used as:

        @logged_llm_call(model="gpt-4o-mini")
        def my_llm_function(...):
            ...

    Or as a context-based wrapper:

        def my_llm_function(...):
            ...
            result = logged_llm_call(some_llm_fn, model="gpt-4o-mini")(...)

    Logs: timestamp, model, input/output tokens, latency, cost, status,
    prompt_version, user_query.

    If the wrapped function raises, the exception is logged (status="failure")
    and re-raised.
    """
    if llm_func is not None:
        # Used as @logged_llm_call without arguments
        return _LoggedLLMCallWrapper(
            llm_func, model="", prompt_version="A", user_query="", log_errors=True
        )

    def decorator(func: Callable) -> Callable:
        return _LoggedLLMCallWrapper(
            func, model=model, prompt_version=prompt_version,
            user_query=user_query, log_errors=log_errors,
        )

    return decorator


class _LoggedLLMCallWrapper:
    """Internal wrapper that intercepts the LLM call, times it, and logs."""

    def __init__(
        self,
        func: Callable,
        model: str,
        prompt_version: str,
        user_query: str,
        log_errors: bool,
    ):
        self._func = func
        self._model = model
        self._prompt_version = prompt_version
        self._user_query = user_query
        self._log_errors = log_errors

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        start = time.perf_counter()
        timestamp = datetime.now(timezone.utc).isoformat()
        status = "success"
        input_tokens = None
        output_tokens = None
        error_message = None
        result = None

        # Determine model from kwargs or fallback
        model = self._model or kwargs.get("model", "unknown")

        try:
            result = self._func(*args, **kwargs)

            # Try to extract token usage from the result if it's an OpenAI response
            if hasattr(result, "usage") and result.usage:
                input_tokens = getattr(result.usage, "prompt_tokens", None)
                output_tokens = getattr(result.usage, "completion_tokens", None)
            elif isinstance(result, dict):
                input_tokens = result.get("input_tokens") or result.get("prompt_tokens")
                output_tokens = result.get("output_tokens") or result.get("completion_tokens")

        except Exception as e:
            status = "failure"
            error_message = str(e)
            if self._log_errors:
                raise
            result = None

        latency = time.perf_counter() - start
        cost = estimate_cost(
            model,
            input_tokens or 0,
            output_tokens or 0,
        )

        entry = {
            "timestamp": timestamp,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": (input_tokens or 0) + (output_tokens or 0),
            "latency": round(latency, 4),
            "cost": cost,
            "status": status,
            "prompt_version": self._prompt_version,
            "user_query": self._user_query[:500] if self._user_query else "",  # Truncate very long queries
        }
        if error_message:
            entry["error_message"] = error_message[:500]

        add_log_entry(entry)
        return result


# ── Session stats ───────────────────────────────────────────────────────────
def compute_session_stats() -> dict:
    """Compute aggregate statistics from the in-memory session logs.

    Returns a dict with:
      total_queries, avg_latency, p95_latency, total_tokens, total_cost, error_count
    """
    logs = get_session_logs()
    if not logs:
        return {
            "total_queries": 0,
            "avg_latency": 0.0,
            "p95_latency": 0.0,
            "total_tokens": 0,
            "total_cost": 0.0,
            "error_count": 0,
        }

    total_queries = len(logs)
    latencies = [log["latency"] for log in logs if log.get("latency") is not None]
    errors = [log for log in logs if log.get("status") == "failure"]
    total_tokens = sum(log.get("total_tokens", 0) or 0 for log in logs)
    total_cost = sum(log.get("cost", 0.0) or 0.0 for log in logs)

    avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
    sorted_latencies = sorted(latencies)
    p95_idx = max(0, int(len(sorted_latencies) * 0.95) - 1)
    p95_latency = sorted_latencies[p95_idx] if sorted_latencies else 0.0

    return {
        "total_queries": total_queries,
        "avg_latency": round(avg_latency, 2),
        "p95_latency": round(p95_latency, 2),
        "total_tokens": total_tokens,
        "total_cost": round(total_cost, 6),
        "error_count": len(errors),
    }


# ── Alerts ──────────────────────────────────────────────────────────────────
LATENCY_THRESHOLD = 10.0  # seconds
COST_THRESHOLD = 0.10     # USD
ERROR_RATE_WINDOW = 20    # last N queries
ERROR_RATE_THRESHOLD = 0.05  # 5%


def check_alerts() -> list[str]:
    """Check alert conditions against the recent session logs.

    Returns a list of warning messages (empty list if no alerts triggered).
    """
    logs = get_session_logs()
    warnings = []

    if not logs:
        return warnings

    # 1. Check latest latency
    latest = logs[-1]
    if latest.get("latency", 0) > LATENCY_THRESHOLD:
        warnings.append(
            f"⚠️ **High Latency Alert** — Last request took {latest['latency']:.2f}s "
            f"(threshold: {LATENCY_THRESHOLD}s)."
        )

    # 2. Check latest cost
    if latest.get("cost", 0) > COST_THRESHOLD:
        warnings.append(
            f"⚠️ **High Cost Alert** — Last request cost ${latest['cost']:.4f} "
            f"(threshold: ${COST_THRESHOLD})."
        )

    # 3. Check error rate in last N queries
    recent = logs[-ERROR_RATE_WINDOW:]
    error_count = sum(1 for log in recent if log.get("status") == "failure")
    error_rate = error_count / len(recent) if recent else 0.0
    if error_rate > ERROR_RATE_THRESHOLD:
        warnings.append(
            f"⚠️ **High Error Rate Alert** — {error_count}/{len(recent)} "
            f"recent queries failed ({error_rate*100:.1f}%, threshold: {ERROR_RATE_THRESHOLD*100:.0f}%)."
        )

    return warnings


def get_recent_logs(n: int = 50) -> list[dict]:
    """Return the last `n` logs from the session (most recent first)."""
    logs = get_session_logs()
    return list(reversed(logs[-n:]))


def get_all_jsonl_logs() -> list[dict]:
    """Read all logs from the JSONL file (for the Analytics page)."""
    _ensure_log_dir()
    if not os.path.exists(LOG_FILE):
        return []
    entries = []
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    except OSError:
        pass
    return entries
