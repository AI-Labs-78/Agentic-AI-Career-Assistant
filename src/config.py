"""Environment configuration and Gemini model factory."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

# Guard against accidentally leaving example placeholder strings in .env.
_PLACEHOLDER_PREFIX = "your_"


def load_environment() -> None:
    """Load variables from the project root .env file without overriding existing ones."""
    load_dotenv(dotenv_path=ENV_PATH, override=False)


def _get_streamlit_secret(name: str) -> str:
    """Safely read a secret from Streamlit Cloud st.secrets if available."""
    try:
        import streamlit as st

        if name in st.secrets:
            value = str(st.secrets[name]).strip()
            return value
    except Exception:
        return ""
    return ""


def get_required_env(name: str) -> str:
    """Return a required environment variable or raise a clear error.

    Checks local .env / OS environment first, then Streamlit Cloud st.secrets.
    Synchronizes valid values into os.environ for integrations (such as TavilySearch)
    that read environment variables directly. Never includes secret values in errors.
    """
    load_environment()
    value = os.getenv(name, "").strip() or _get_streamlit_secret(name)
    if not value or value.lower().startswith(_PLACEHOLDER_PREFIX):
        raise EnvironmentError(
            f"Missing or placeholder value for required environment variable: {name}. "
            "Set it in your local .env file or Streamlit Cloud secrets."
        )
    # Keep os.environ populated so third-party wrappers (e.g., TavilySearch) find it.
    os.environ.setdefault(name, value)
    return value


def get_gemini_model_name() -> str:
    """Return the configured Gemini model ID, falling back to DEFAULT_GEMINI_MODEL."""
    load_environment()
    model_name = (
        os.getenv("GEMINI_MODEL", "").strip()
        or _get_streamlit_secret("GEMINI_MODEL")
        or DEFAULT_GEMINI_MODEL
    )
    return model_name


def validate_environment() -> None:
    """Fail fast if any required Phase 1 API key is missing."""
    get_required_env("GOOGLE_API_KEY")
    get_required_env("TAVILY_API_KEY")


def get_llm() -> ChatGoogleGenerativeAI:
    """Create and return the configured ChatGoogleGenerativeAI instance.

    Note: temperature/top_p/top_k are intentionally omitted because gemini-3.8-flash
    deprecates those sampling parameters; determinism is guided via system prompt.
    """
    api_key = get_required_env("GOOGLE_API_KEY")
    model_name = get_gemini_model_name()

    return ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        timeout=120,
        max_retries=2,
    )
