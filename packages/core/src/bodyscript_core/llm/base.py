"""Provider-neutral interface for the language models we call (decision D19)."""

from typing import Protocol


class LLMUnavailableError(RuntimeError):
    """No model could answer right now. The message is safe to show to the user."""


class LLMClient(Protocol):
    def generate(self, prompt: str, *, as_json: bool = False) -> tuple[str, str]:
        """Return (answer text, name of the model that answered)."""
        ...


class FallbackClient:
    """Try each client in order; the next one takes over when one is unavailable."""

    def __init__(self, *clients: LLMClient):
        if not clients:
            raise ValueError("FallbackClient needs at least one client")
        self.clients = clients

    def generate(self, prompt: str, *, as_json: bool = False) -> tuple[str, str]:
        last: Exception | None = None
        for client in self.clients:
            try:
                return client.generate(prompt, as_json=as_json)
            except LLMUnavailableError as error:
                last = error
        raise LLMUnavailableError("All AI models are busy. Please try again later.") from last
