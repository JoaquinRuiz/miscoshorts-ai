"""Claude backend and backend selection (no network)."""

from types import SimpleNamespace

import pytest

from miscoshorts.config import Settings
from miscoshorts.llm import make_backend


def test_llm_model_follows_backend():
    s = Settings(backend="claude")
    assert s.llm_model == "claude-opus-5-5"
    s.llm_model = "claude-sonnet-5-5"
    assert (s.claude_model, s.gemini_model, s.openai_model) == (
        "claude-sonnet-5-5",
        "gemini-2.5-flash",
        "qwen3:30b",
    )
    assert s.effective_chunk_chars == 400_000


def test_env_selects_claude(monkeypatch):
    monkeypatch.setenv("CEREBRO_BACKEND", "Claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("CLAUDE_EFFORT", "LOW")
    s = Settings.from_env()
    assert (s.backend, s.anthropic_api_key, s.claude_effort) == ("claude", "sk-test", "low")


def test_unknown_backend():
    with pytest.raises(ValueError, match="claude"):
        make_backend(Settings(backend="nope"))


anthropic = pytest.importorskip("anthropic")


def test_claude_needs_key():
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        make_backend(Settings(backend="claude"))


class FakeMessages:
    def __init__(self, stop_reason="end_turn", text='{"clips": []}'):
        self.calls = []
        self.response = SimpleNamespace(
            stop_reason=stop_reason,
            stop_details=None,
            content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=text)],
        )

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def _backend(fake):
    backend = make_backend(Settings(backend="claude", anthropic_api_key="sk-test", claude_effort="low"))
    backend._client = SimpleNamespace(beta=SimpleNamespace(messages=fake))
    return backend


def test_claude_requests_structured_json():
    fake = FakeMessages()
    assert _backend(fake).complete("hola") == '{"clips": []}'
    call = fake.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"]["effort"] == "low"
    fmt = call["output_config"]["format"]
    assert fmt["type"] == "json_schema"
    assert fmt["schema"]["properties"]["clips"]["items"]["additionalProperties"] is False
    assert call["fallbacks"] == "default"
    assert "temperature" not in call


@pytest.mark.parametrize("reason", ["refusal", "max_tokens"])
def test_claude_bad_stop_reasons_raise(reason):
    with pytest.raises(RuntimeError):
        _backend(FakeMessages(stop_reason=reason)).complete("hola")
