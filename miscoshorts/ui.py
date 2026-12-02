"""Web UI: ``miscoshorts-ui`` (needs ``pip install 'miscoshorts-ai[ui]'``)."""

from __future__ import annotations

import argparse
import shutil
import threading
import time
from pathlib import Path

from miscoshorts import __version__
from miscoshorts.config import Settings

BACKENDS = {
    "Gemini (API key)": "gemini",
    "Claude (API key)": "claude",
    "Local / OpenAI-compatible (Ollama, LM Studio…)": "openai",
}
OUTPUT_DIR = Path.cwd() / "miscoshorts_output"


def _settings(backend, model, api_key, base_url, count, min_s, max_s, crop, lang) -> Settings:
    s = Settings.from_env()
    s.backend = BACKENDS[backend]
    if model.strip():
        s.llm_model = model.strip()
    key = api_key.strip()
    if key:
        if s.backend == "gemini":
            s.gemini_api_key = key
        elif s.backend == "claude":
            s.anthropic_api_key = key
        else:
            s.openai_api_key = key
    if s.backend == "openai" and base_url.strip():
        s.openai_base_url = base_url.strip()
    s.count = int(count)
    s.min_seconds, s.max_seconds = float(min_s), float(max_s)
    if s.min_seconds > s.max_seconds:
        raise ValueError("El mínimo de segundos no puede ser mayor que el máximo")
    s.crop = crop
    s.language = lang.strip() or None
    return s


def make_shorts(source: str, settings: Settings, out_dir: Path, log=print) -> list[tuple[Path, object]]:
    """Download, transcribe, ask the LLM and render every proposal. Returns ``[(path, clip)]``."""
    from moviepy import VideoFileClip

    from miscoshorts.cli import write_metadata
    from miscoshorts.download import get_source
    from miscoshorts.llm import find_clips
    from miscoshorts.render import render_clip
    from miscoshorts.transcribe import transcribe

    src = get_source(source, log=log)
    video = None
    try:
        result = transcribe(src.path, src.id, settings, log=log)
        video = VideoFileClip(str(src.path))
        clips = find_clips(result["segments"], settings, duration=video.duration, log=log)
        if not clips:
            raise RuntimeError("La IA no ha propuesto ningún segmento válido. Prueba otro modelo.")
        out_dir.mkdir(parents=True, exist_ok=True)
        done = []
        for i, clip in enumerate(clips, 1):
            path = out_dir / f"{src.id}_{i}.mp4"
            log(f"🚀 Renderizando Short {i}/{len(clips)}…")
            render_clip(video, clip, result["segments"], path, settings, log=log)
            write_metadata(path.with_suffix(".json"), clip, src)
            done.append((path, clip))
        return done
    finally:
        if video is not None:
            video.close()
        if src.temp_dir is not None:
            shutil.rmtree(src.temp_dir, ignore_errors=True)


def _describe(results) -> str:
    parts = []
    for i, (_path, c) in enumerate(results, 1):
        score = f" · ⭐ {c.score:g}" if c.score else ""
        lines = [f"### {i}. {c.title or '(sin título)'}{score}", f"`{c.start:.1f}s → {c.end:.1f}s`"]
        if c.description:
            lines.append(c.description)
        if c.hashtags:
            lines.append(" ".join(c.hashtags))
        parts.append("\n\n".join(lines))
    return "\n\n---\n\n".join(parts)


def run_job(url, upload, backend, model, api_key, base_url, count, min_s, max_s, crop, lang):
    """Generator for Gradio: yields (log, videos, files, markdown) while the job runs."""
    source = upload or url.strip()
    if not source:
        yield "❌ Pega una URL o sube un vídeo.", None, None, ""
        return
    lines: list[str] = []
    state: dict = {}

    def log(msg="") -> None:
        lines.append(str(msg))

    def work() -> None:
        try:
            settings = _settings(backend, model, api_key, base_url, count, min_s, max_s, crop, lang)
            state["results"] = make_shorts(str(source), settings, OUTPUT_DIR, log=log)
        except Exception as exc:  # shown in the UI instead of a stack trace
            state["error"] = exc

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    while thread.is_alive():
        yield "\n".join(lines[-40:]), None, None, ""
        time.sleep(1)
    if "error" in state:
        log(f"❌ {state['error']}")
        yield "\n".join(lines[-40:]), None, None, ""
        return
    results = state["results"]
    log(f"🎉 {len(results)} Short{'s' if len(results) > 1 else ''} listo{'s' if len(results) > 1 else ''}")
    videos = [str(p) for p, _ in results]
    files = videos + [str(p.with_suffix(".json")) for p, _ in results]
    yield "\n".join(lines[-40:]), videos, files, _describe(results)


def build_app():
    try:
        import gradio as gr
    except ImportError:
        raise SystemExit("La interfaz web necesita Gradio: pip install 'miscoshorts-ai[ui]'") from None

    defaults = Settings.from_env()
    default_backend = next((k for k, v in BACKENDS.items() if v == defaults.backend), next(iter(BACKENDS)))

    with gr.Blocks(title="Miscoshorts AI") as app:
        gr.Markdown(
            f"# 🎬 Miscoshorts AI <sub>v{__version__}</sub>\n"
            "Pega un vídeo largo y la IA elige los mejores momentos, los recorta a 9:16 y les pone "
            "subtítulos palabra a palabra. "
            "[GitHub](https://github.com/JoaquinRuiz/miscoshorts-ai) · "
            "[Tutorial](https://youtu.be/zukJLVUwMxA)"
        )
        with gr.Row():
            with gr.Column(scale=1):
                url = gr.Textbox(label="URL de YouTube", placeholder="https://www.youtube.com/watch?v=…")
                upload = gr.File(label="…o sube un vídeo", file_types=["video"], type="filepath")
                backend = gr.Dropdown(list(BACKENDS), value=default_backend, label="Cerebro (LLM)")
                api_key = gr.Textbox(
                    label="API key (si no está en el entorno / .env)", type="password", placeholder="opcional"
                )
                count = gr.Slider(1, 5, value=defaults.count, step=1, label="Número de Shorts")
                with gr.Accordion("Opciones avanzadas", open=False):
                    model = gr.Textbox(label="Modelo", placeholder=f"por defecto: {defaults.llm_model}")
                    base_url = gr.Textbox(
                        label="URL del servidor local (solo backend local)", value=defaults.openai_base_url
                    )
                    with gr.Row():
                        min_s = gr.Number(value=defaults.min_seconds, label="Mín. segundos")
                        max_s = gr.Number(value=defaults.max_seconds, label="Máx. segundos")
                    crop = gr.Radio(["auto", "smart", "center"], value=defaults.crop, label="Encuadre")
                    lang = gr.Textbox(
                        label="Idioma (es, en…; vacío = autodetectar)", value=defaults.language or ""
                    )
                go = gr.Button("✨ Crear Shorts", variant="primary")
            with gr.Column(scale=2):
                gallery = gr.Gallery(label="Shorts", columns=3, height="auto", object_fit="contain")
                info = gr.Markdown()
                files = gr.File(label="Descargas", file_count="multiple")
                logs = gr.Textbox(label="Progreso", lines=12, max_lines=12, autoscroll=True)
        go.click(
            run_job,
            inputs=[url, upload, backend, model, api_key, base_url, count, min_s, max_s, crop, lang],
            outputs=[logs, gallery, files, info],
        )
    return app


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="miscoshorts-ui", description="Miscoshorts web UI")
    p.add_argument("--share", action="store_true", help="public gradio.live link (e.g. on Colab)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=7860)
    args = p.parse_args(argv)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    build_app().queue().launch(
        server_name=args.host,
        server_port=args.port,
        share=args.share,
        allowed_paths=[str(OUTPUT_DIR)],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
