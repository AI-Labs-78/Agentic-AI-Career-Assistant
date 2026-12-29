"""Shared LLM response-parsing and safe API error-handling helpers."""

import json
from typing import Any

from src.config import get_llm


def extract_response_text(content: Any) -> str:
    """Extract only text content from a LangChain LLM message payload.

    Handles both plain strings and structured block lists returned by Gemini 3+
    models while ignoring non-text blocks such as internal thought blocks.
    """
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                text = item.get("text", "")
                if text:
                    parts.append(str(text))
        return "".join(parts).strip()

    return str(content).strip()


def strip_markdown_fences(text: str) -> str:
    """Remove surrounding Markdown code fences if the model included them."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```json")
        cleaned = cleaned.removeprefix("```")
        cleaned = cleaned.removesuffix("```")
        cleaned = cleaned.strip()
    return cleaned


def clean_str_list(value: Any) -> list[str]:
    """Return a clean list of non-empty strings from a possibly null/mixed value."""
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if item is not None and str(item).strip()]


def collect_error_text(exc: Exception) -> str:
    """Combine exception class names, codes, and messages across the cause chain.

    Used strictly internally for error classification—never returned raw to users.
    """
    parts: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        parts.append(type(current).__name__)
        parts.append(str(current))
        code = getattr(current, "code", None)
        if code is not None:
            parts.append(str(code))
        current = current.__cause__ or current.__context__
    return " ".join(parts).lower()


def is_daily_quota_error(exc: Exception) -> bool:
    """Return True when an error indicates daily quota exhaustion (do not retry)."""
    combined = collect_error_text(exc)
    indicators = (
        "perday",
        "per_day",
        "requestsperday",
        "daily quota",
        "exceeded your current quota",
        "check your plan and billing",
    )
    return any(token in combined for token in indicators)


def is_quota_error(exc: Exception) -> bool:
    """Return True when an error indicates API quota or rate-limit exhaustion."""
    combined = collect_error_text(exc)
    indicators = (
        "resourceexhausted",
        "resource_exhausted",
        "quota",
        "rate limit",
        "ratelimit",
        "rate_limit",
        "too many requests",
        "429",
    )
    return any(token in combined for token in indicators)


def is_unavailable_error(exc: Exception) -> bool:
    """Return True when an error looks like a transient overload or network failure."""
    combined = collect_error_text(exc)
    indicators = (
        "503",
        "504",
        "unavailable",
        "overloaded",
        "deadline_exceeded",
        "deadlineexceeded",
        "timed out",
        "timeout",
        "connectionerror",
        "connection error",
        "connection reset",
        "network",
        "name resolution",
    )
    return any(token in combined for token in indicators)


def is_tavily_error(exc: Exception) -> bool:
    """Return True when an error originates from the Tavily search integration."""
    combined = collect_error_text(exc)
    return "tavily" in combined


def safe_status_hint(exc: Exception) -> str:
    """Extract only a known safe HTTP status/reason label (never raw text or keys)."""
    combined = collect_error_text(exc)
    known = (
        ("400", "invalid_argument", "400 INVALID_ARGUMENT"),
        ("401", "unauthenticated", "401 UNAUTHENTICATED"),
        ("403", "permission_denied", "403 PERMISSION_DENIED"),
        ("404", "not_found", "404 NOT_FOUND"),
        ("429", "resource_exhausted", "429 RESOURCE_EXHAUSTED"),
        ("500", "internal", "500 INTERNAL"),
        ("503", "unavailable", "503 UNAVAILABLE"),
        ("504", "deadline_exceeded", "504 DEADLINE_EXCEEDED"),
    )
    for code, reason, label in known:
        if code in combined or reason in combined:
            return f"{type(exc).__name__} — {label}"
    return type(exc).__name__


def format_api_error_message(exc: Exception, task_label: str) -> str:
    """Return a clear, secret-safe user-facing error message for API failures."""
    hint = safe_status_hint(exc)

    if is_daily_quota_error(exc):
        return (
            f"Daily API quota exhausted during {task_label} ({hint}). "
            "Retrying right now will not help—please wait for your daily quota to reset "
            "or check your billing/plan limits."
        )
    if is_quota_error(exc):
        return (
            f"API rate limit or quota reached during {task_label} ({hint}). "
            "Please wait a minute before trying again."
        )
    if is_tavily_error(exc):
        return (
            f"Tavily web search failed during {task_label} ({hint}). "
            "Please verify your TAVILY_API_KEY, search quota, and internet connection."
        )
    if is_unavailable_error(exc):
        return (
            f"Temporary network or API service issue during {task_label} ({hint}). "
            "Please wait a few seconds and try again."
        )
    return (
        f"Unable to complete {task_label} ({hint}). "
        "Please check your API configuration and internet connection."
    )


def invoke_llm_json(prompt: str, task_label: str) -> dict[str, Any]:
    """Invoke the shared Gemini client and return a validated JSON dictionary."""
    llm = get_llm()

    try:
        response = llm.invoke(prompt)
    except EnvironmentError:
        raise
    except Exception as exc:
        raise RuntimeError(format_api_error_message(exc, task_label)) from exc

    response_text = strip_markdown_fences(extract_response_text(response.content))

    try:
        parsed = json.loads(response_text)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Gemini returned an invalid JSON response during {task_label}. Please try again."
        ) from exc

    if not isinstance(parsed, dict):
        raise ValueError(
            f"Unexpected response format returned by Gemini during {task_label}. Please try again."
        )

    return parsed
