
"""CLI entry point for the Phase 1 Career Research Assistant."""

import sys
import time
from typing import Any

from src.agent import build_career_agent
from src.config import get_gemini_model_name
from src.llm_utils import (
    extract_response_text,
    format_api_error_message,
    is_daily_quota_error,
    is_quota_error,
    is_unavailable_error,
)

DEFAULT_TEST_QUESTION = (
    "What skills are required for a fresher Data Scientist in Bangalore?"
)


def _extract_text(content: Any) -> str:
    """Extract readable text from the agent response."""
    return extract_response_text(content)


def _extract_search_queries(messages: list[Any]) -> list[str]:
    """Extract Tavily search queries from agent messages."""

    queries = []

    for msg in messages:
        tool_calls = getattr(msg, "tool_calls", None) or []

        for call in tool_calls:
            if call.get("name") == "tavily_search":
                query = (call.get("args") or {}).get("query")

                if query:
                    queries.append(str(query))

    return queries


def get_user_question() -> str:
    """Get the user's question."""

    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:]).strip()

    try:
        entered = input(
            "Enter your career research question "
            "(press Enter for the default question):\n> "
        ).strip()

    except EOFError:
        entered = ""

    return entered or DEFAULT_TEST_QUESTION



def invoke_with_retry(agent: Any, question: str) -> Any:
    """Retry only transient network/service failures; never retry quota exhaustion."""
    max_attempts = 2

    for attempt in range(1, max_attempts + 1):
        try:
            return agent.invoke(
                {"messages": [{"role": "user", "content": question}]}
            )
        except Exception as exc:
            # Never retry exhausted daily quotas or rate limits.
            should_retry = (
                is_unavailable_error(exc)
                and not is_daily_quota_error(exc)
                and not is_quota_error(exc)
            )
            if not should_retry or attempt == max_attempts:
                raise

            wait_time = attempt * 5
            print(
                f"Temporary API issue ({type(exc).__name__}). "
                f"Retrying in {wait_time} seconds..."
            )
            time.sleep(wait_time)



def run_query(question: str) -> int:
    """Build the agent and execute the career research query."""

    if not question:
        print("Error: Question cannot be empty.")
        return 1

    print("\n=== Agentic AI Career Research Assistant ===")
    print(f"Model: {get_gemini_model_name()}")
    print(f"Question: {question}\n")

    try:
        agent = build_career_agent()

        print("Running research agent...\n")

        result = invoke_with_retry(agent, question)

    except EnvironmentError as exc:
        print(f"Configuration error: {exc}")
        return 1

    except KeyboardInterrupt:
        print("\nCancelled by user.")
        return 130

    except Exception as exc:
        print(f"\n{format_api_error_message(exc, 'career research')}")
        return 1

    messages = result.get("messages", [])

    if not messages:
        print("The agent did not return any messages.")
        return 1

    queries = _extract_search_queries(messages)

    if queries:
        print("Web searches executed:")

        for idx, query in enumerate(queries, start=1):
            print(f"  {idx}. {query}")

        print()

    else:
        print("No Tavily search calls were recorded.\n")

    final_answer = _extract_text(messages[-1].content)

    print("=== Final Response ===\n")
    print(final_answer or "(Empty response)")

    return 0


def main() -> int:
    """Application entry point."""

    question = get_user_question()
    return run_query(question)


if __name__ == "__main__":
    raise SystemExit(main())
