"""Language-model clients. Services depend on LLMClient, never on one provider."""

from .base import FallbackClient, LLMClient, LLMUnavailableError
from .gemini import GeminiClient


def default_client() -> LLMClient:
    """The client used in production: Gemini first (more providers plug in here)."""
    return FallbackClient(GeminiClient())


__all__ = ["FallbackClient", "GeminiClient", "LLMClient", "LLMUnavailableError", "default_client"]
