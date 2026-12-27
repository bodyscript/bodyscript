import pytest

from bodyscript_core.llm import FallbackClient, GeminiClient, LLMUnavailableError
from bodyscript_core.llm.gemini import DEFAULT_MODELS, models_from_env


class FakeModels:
    """Plays the Gemini SDK: each model name maps to a list of outcomes (an error or answer text)."""

    def __init__(self, outcomes):
        self.outcomes = outcomes
        self.calls = []

    def generate_content(self, model, contents, config):
        self.calls.append(model)
        outcome = self.outcomes[model].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return type("Response", (), {"text": outcome})()


def gemini(outcomes, models=("a", "b")):
    client = GeminiClient(api_key="test", models=models, sleep=lambda s: None)
    client._client = type("SDK", (), {"models": FakeModels(outcomes)})()
    return client


def test_rate_limit_switches_to_the_next_model():
    client = gemini({"a": [RuntimeError("429 quota")], "b": ['{"ok": true}']})
    assert client.generate("hi", as_json=True) == ('{"ok": true}', "b")


def test_other_errors_are_retried_on_the_same_model():
    client = gemini({"a": [RuntimeError("500"), RuntimeError("503"), "fine"]})
    assert client.generate("hi") == ("fine", "a")
    assert client._client.models.calls == ["a", "a", "a"]


def test_all_models_failing_raises_a_user_message():
    client = gemini({"a": [RuntimeError("429")], "b": [RuntimeError("429")]})
    with pytest.raises(LLMUnavailableError, match="busy"):
        client.generate("hi")


def test_missing_key_fails_fast(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        GeminiClient(models=("a",)).generate("hi")


def test_models_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("BODYSCRIPT_GEMINI_MODELS", " x , y ")
    assert models_from_env() == ("x", "y")
    monkeypatch.setenv("BODYSCRIPT_GEMINI_MODELS", "")
    assert models_from_env() == DEFAULT_MODELS


def test_fallback_client_uses_the_next_provider():
    class Down:
        def generate(self, prompt, *, as_json=False):
            raise LLMUnavailableError("down")

    class Up:
        def generate(self, prompt, *, as_json=False):
            return "answer", "backup-model"

    assert FallbackClient(Down(), Up()).generate("hi") == ("answer", "backup-model")
    with pytest.raises(LLMUnavailableError):
        FallbackClient(Down(), Down()).generate("hi")
