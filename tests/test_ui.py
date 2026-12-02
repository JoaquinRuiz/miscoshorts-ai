import pytest

from miscoshorts.ui import BACKENDS, _settings


def test_settings_from_form(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    s = _settings("Claude (API key)", " claude-sonnet-5-5 ", " sk-x ", "", 3, 20, 45, "center", "es")
    assert (s.backend, s.claude_model, s.anthropic_api_key) == ("claude", "claude-sonnet-5-5", "sk-x")
    assert (s.count, s.min_seconds, s.max_seconds, s.crop, s.language) == (3, 20, 45, "center", "es")


def test_settings_local_backend_uses_base_url():
    label = next(k for k, v in BACKENDS.items() if v == "openai")
    s = _settings(label, "", "", "http://localhost:1234/v1", 1, 30, 60, "auto", "")
    assert (s.backend, s.openai_base_url, s.language) == ("openai", "http://localhost:1234/v1", None)


def test_settings_rejects_min_over_max():
    with pytest.raises(ValueError):
        _settings("Gemini (API key)", "", "", "", 1, 70, 60, "auto", "")
