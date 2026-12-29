"""Factory for assembling the Agentic AI Career Research Assistant."""

from typing import Any

from langchain.agents import create_agent

from src.config import get_llm, validate_environment
from src.prompts import CAREER_RESEARCH_SYSTEM_PROMPT
from src.tools import get_tools


def build_career_agent(
    system_prompt: str = CAREER_RESEARCH_SYSTEM_PROMPT,
    name: str = "career_research_assistant",
) -> Any:
    """Assemble and return a Career Research Agent.

    Connects the configured Gemini model (ChatGoogleGenerativeAI) with the
    approved read-only Tavily Search tool and system prompt using LangChain's
    create_agent() factory.
    """
    validate_environment()

    llm = get_llm()
    tools = get_tools()

    return create_agent(
        model=llm,
        tools=tools,
        system_prompt=system_prompt,
        name=name,
    )
