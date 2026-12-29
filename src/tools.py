"""Safe, read-only tools available to the Career Research Agent."""

from langchain_core.tools import BaseTool
from langchain_tavily import TavilySearch

from src.config import get_required_env

DEFAULT_MAX_RESULTS = 5
MIN_MAX_RESULTS = 1
MAX_ALLOWED_RESULTS = 10


def create_tavily_search_tool(max_results: int = DEFAULT_MAX_RESULTS) -> TavilySearch:
    """Create a bounded, read-only Tavily web search tool for career research.

    Reads TAVILY_API_KEY from the environment after validating it is present
    and not a placeholder value. Never logs or prints the key.
    """
    if not (MIN_MAX_RESULTS <= max_results <= MAX_ALLOWED_RESULTS):
        raise ValueError(
            f"max_results must be between {MIN_MAX_RESULTS} and {MAX_ALLOWED_RESULTS}, "
            f"got {max_results}."
        )

    # Ensures .env is loaded and TAVILY_API_KEY is valid in os.environ
    # (TavilySearch reads TAVILY_API_KEY from the environment automatically).
    get_required_env("TAVILY_API_KEY")

    return TavilySearch(
        max_results=max_results,
        topic="general",
        search_depth="basic",
        include_answer=False,
        include_raw_content=False,
        handle_tool_error=True,
        handle_validation_error=True,
        description=(
            "Search the live web for current career and job-market information "
            "(required skills, fresher role expectations, hiring trends, tools, "
            "and location-specific data such as Bangalore). "
            "Input should be a focused search query. "
            "Returns up to a small bounded set of source titles, URLs, and snippets."
        ),
    )


def get_tools() -> list[BaseTool]:
    """Return the approved list of safe, read-only tools for the agent.

    Intentionally excludes any terminal, shell, or file-modification tools.
    """
    return [create_tavily_search_tool()]
