"""Streaming wrapper for the genuine LangChain Career Research Agent."""

import time
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlparse

from src.agent import build_career_agent
from src.job_researcher import _parse_tool_payload, _summarize_candidate_profile
from src.llm_utils import extract_response_text, format_api_error_message

MAX_CHAT_RECURSION_LIMIT = 12
MAX_HISTORY_MESSAGES = 6


def _extract_domain(url: str) -> str:
    """Return a clean hostname for display inside source reference cards."""
    try:
        host = urlparse(url).netloc.lower()
        return host.removeprefix("www.") or url
    except Exception:
        return url


def _build_agent_messages(
    question: str,
    history: list[dict[str, Any]] | None = None,
    resume_data: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Build LangChain message dicts from recent conversation turns & non-PII resume."""
    messages: list[dict[str, str]] = []

    if isinstance(history, list):
        for msg in history[-MAX_HISTORY_MESSAGES:]:
            role = msg.get("role")
            content = str(msg.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

    user_content = question.strip()
    profile_summary = _summarize_candidate_profile(resume_data)
    if profile_summary:
        user_content = (
            f"{user_content}\n\n"
            "[Optional candidate context from uploaded resume — contact PII omitted]\n"
            f"{profile_summary}"
        )

    messages.append({"role": "user", "content": user_content})
    return messages


def _extract_sources_from_payload(
    payload: dict[str, Any] | None,
) -> list[dict[str, str]]:
    """Extract verified http(s) sources from a single Tavily JSON tool payload."""
    if not payload:
        return []
    raw_results = payload.get("results")
    if not isinstance(raw_results, list):
        return []

    found: list[dict[str, str]] = []
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        title = str(item.get("title") or "").strip() or url
        snippet = str(item.get("content") or "").strip()
        found.append(
            {
                "title": title,
                "url": url,
                "domain": _extract_domain(url),
                "snippet": snippet[:220],
            }
        )
    return found


def stream_career_research(
    question: str,
    history: list[dict[str, Any]] | None = None,
    resume_data: dict[str, Any] | None = None,
) -> Iterator[dict[str, Any]]:
    """Run the real LangChain Career Research Agent and yield live execution events.

    Events are emitted strictly as real graph updates occur:
      - {"type": "status", "label": str}
      - {"type": "tool_call", "query": str}
      - {"type": "tool_result", "count": int, "sources": list[dict]}
      - {"type": "complete", "content": str, "queries": list[str],
         "sources": list[dict], "steps": list[dict], "elapsed": int}

    Never invents tool calls, queries, or search results.
    """
    clean_question = question.strip() if isinstance(question, str) else ""
    if not clean_question:
        raise ValueError("Please enter a career research question.")

    start_time = time.monotonic()
    yield {"type": "status", "label": "Analysing your question and preparing research"}

    agent = build_career_agent()
    agent_messages = _build_agent_messages(
        question=clean_question,
        history=history,
        resume_data=resume_data,
    )

    executed_queries: list[str] = []
    all_sources: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    recorded_steps: list[dict[str, str]] = []
    final_answer = ""

    try:
        for update in agent.stream(
            {"messages": agent_messages},
            config={"recursion_limit": MAX_CHAT_RECURSION_LIMIT},
            stream_mode="updates",
        ):
            if not isinstance(update, dict):
                continue

            for node_output in update.values():
                if not isinstance(node_output, dict):
                    continue
                node_messages = node_output.get("messages") or []
                for msg in node_messages:
                    tool_calls = getattr(msg, "tool_calls", None) or []
                    for call in tool_calls:
                        if call.get("name") == "tavily_search":
                            query = str((call.get("args") or {}).get("query") or "").strip()
                            if query:
                                executed_queries.append(query)
                                recorded_steps.append(
                                    {
                                        "label": f"Searched web: {query}",
                                        "detail": f"Query dispatched to Tavily Search: `{query}`",
                                    }
                                )
                                yield {"type": "tool_call", "query": query}

                    if getattr(msg, "name", None) == "tavily_search":
                        payload = _parse_tool_payload(getattr(msg, "content", None))
                        batch = _extract_sources_from_payload(payload)
                        new_batch: list[dict[str, str]] = []
                        for src in batch:
                            if src["url"] not in seen_urls:
                                seen_urls.add(src["url"])
                                all_sources.append(src)
                                new_batch.append(src)
                        recorded_steps.append(
                            {
                                "label": f"Reviewed {len(batch)} web result{'s' if len(batch) != 1 else ''}",
                                "detail": (
                                    "\n".join(f"- [{s['title']}]({s['url']})" for s in batch[:5])
                                    if batch
                                    else "No structured web results were returned for this query."
                                ),
                            }
                        )
                        yield {
                            "type": "tool_result",
                            "count": len(batch),
                            "sources": new_batch,
                        }

                    # Capture text from non-tool-calling assistant turns.
                    if not tool_calls and getattr(msg, "type", None) == "ai":
                        text = extract_response_text(getattr(msg, "content", ""))
                        if text:
                            final_answer = text

    except EnvironmentError:
        raise
    except Exception as exc:
        raise RuntimeError(format_api_error_message(exc, "career research")) from exc

    elapsed = max(1, round(time.monotonic() - start_time))
    if not final_answer:
        raise RuntimeError(
            "The research agent did not return a final answer. Please try again."
        )

    recorded_steps.append(
        {
            "label": "Synthesised final response",
            "detail": (
                f"Prepared structured answer grounded in {len(all_sources)} "
                f"retrieved source{'s' if len(all_sources) != 1 else ''}."
                if all_sources
                else "No live web searches were required or returned for this question."
            ),
        }
    )

    yield {
        "type": "complete",
        "content": final_answer,
        "queries": executed_queries,
        "sources": all_sources,
        "steps": recorded_steps,
        "elapsed": elapsed,
    }
