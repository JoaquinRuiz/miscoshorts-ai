"""Claude backend (Anthropic API), kept in its own module so the SDK is only imported when used."""

from __future__ import annotations

from miscoshorts.config import Settings


class ClaudeBackend:
    def __init__(self, settings: Settings):
        try:
            import anthropic
        except ImportError:
            raise RuntimeError(
                "El backend 'claude' necesita el SDK de Anthropic: pip install 'miscoshorts-ai[claude]'"
            ) from None
        if not settings.anthropic_api_key:
            raise RuntimeError(
                "Falta ANTHROPIC_API_KEY (créala en https://console.anthropic.com). "
                "Ponla en el entorno o en un archivo .env."
            )
        from miscoshorts.llm import clips_schema

        self.name = settings.claude_model
        self._anthropic = anthropic
        self._effort = settings.claude_effort
        self._schema = clips_schema(strict=True)
        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=900.0)

    def complete(self, prompt: str) -> str:
        # Server-side fallback: if the model declines, the API retries on another model in the same call.
        response = self._client.beta.messages.create(
            model=self.name,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={
                "effort": self._effort,
                "format": {"type": "json_schema", "schema": self._schema},
            },
            messages=[{"role": "user", "content": prompt}],
        )
        if response.stop_reason == "refusal":
            raise RuntimeError(f"Claude ha rechazado la petición ({response.stop_details})")
        if response.stop_reason == "max_tokens":
            raise RuntimeError("La respuesta de Claude se ha cortado (max_tokens)")
        return next((b.text for b in response.content if b.type == "text"), "")
