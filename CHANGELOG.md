# Changelog

## 0.3.0

- **Claude backend**: `--backend claude` (or `CEREBRO_BACKEND=claude`) with `ANTHROPIC_API_KEY`. Uses structured JSON output; model with `CLAUDE_MODEL` (default `claude-opus-5-5`) and effort with `CLAUDE_EFFORT`.
- **Web UI**: `miscoshorts-ui` opens a local page to paste a URL or upload a video and download the Shorts. `--share` gives a public link (handy on Colab).
- **Google Colab notebook**: make Shorts from the browser without installing anything.
- **Published on PyPI**: `pip install miscoshorts-ai`. New extras `claude` and `ui`; `all` now includes them.
- Release workflow: pushing a `v*` tag builds, checks and publishes the package.

## 0.2.0

- Installable package with the `miscoshorts` command, several Shorts per video, face-tracking crop, word-by-word subtitles, transcript cache, local LLMs (Ollama, LM Studio, llama.cpp) and whisper.cpp server support.
