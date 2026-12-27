"""Google Gemini client with retries and backup models."""

import logging
import os
import time
from collections.abc import Callable, Sequence
from typing import Any

from .base import LLMUnavailableError

log = logging.getLogger(__name__)

DEFAULT_MODELS = ("gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite")


def models_from_env() -> tuple[str, ...]:
    """Model names from BODYSCRIPT_GEMINI_MODELS (comma-separated), else the defaults."""
    raw = os.getenv("BODYSCRIPT_GEMINI_MODELS", "")
    names = tuple(m.strip() for m in raw.split(",") if m.strip())
    return names or DEFAULT_MODELS


class GeminiClient:
    def __init__(
        self,
        api_key: str | None = None,
        models: Sequence[str] | None = None,
        tries_per_model: int = 3,
        retry_delay_s: float = 5.0,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.models = tuple(models) if models else models_from_env()
        self.tries_per_model = tries_per_model
        self.retry_delay_s = retry_delay_s
        self.sleep = sleep
        self._client: Any = None  # the SDK client, created on first use

    def _get_client(self):
        if self._client is None:
            if not self.api_key:
                raise RuntimeError("GEMINI_API_KEY is not set (add it to .env or the server environment).")
            import google.genai as genai  # imported lazily so the package works without it

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def generate(self, prompt: str, *, as_json: bool = False) -> tuple[str, str]:
        config: Any = {"response_mime_type": "application/json"} if as_json else {}
        client = self._get_client()  # fails right away (no retries) if the key is missing
        for model in self.models:
            for attempt in range(1, self.tries_per_model + 1):
                try:
                    response = client.models.generate_content(model=model, contents=prompt, config=config)
                    return response.text or "", model
                except Exception as error:  # the SDK raises many error types
                    if "429" in str(error):
                        log.warning("%s: rate limit reached, switching to the next model", model)
                        break
                    log.warning("%s failed (try %d): %s", model, attempt, error)
                    self.sleep(self.retry_delay_s)
        raise LLMUnavailableError("All AI models are busy. Please try again later.")
