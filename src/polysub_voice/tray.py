"""Optional lightweight System Tray companion for Windows/macOS/Linux."""

from __future__ import annotations

import threading
import webbrowser

import uvicorn

from . import __version__
from .config import Settings
from .server import create_app


def _make_tray_icon():
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (64, 64), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((6, 6, 58, 58), radius=14, fill=(13, 148, 136, 255))
    # Minimal sound wave bars
    draw.rounded_rectangle((18, 24, 24, 40), radius=3, fill=(255, 255, 255, 255))
    draw.rounded_rectangle((29, 16, 35, 48), radius=3, fill=(255, 255, 255, 255))
    draw.rounded_rectangle((40, 22, 46, 42), radius=3, fill=(255, 255, 255, 255))
    return img


def main() -> None:
    try:
        import pystray
    except ImportError as exc:
        raise SystemExit(
            "Tray dependencies not installed. Run: uv sync --extra tray"
        ) from exc

    settings = Settings.from_env()
    app = create_app(settings=settings, eager_load=False)
    server = uvicorn.Server(
        uvicorn.Config(app, host=settings.host, port=settings.port, log_level="warning")
    )
    server_thread = threading.Thread(target=server.run, name="polysub-voice-uvicorn", daemon=True)
    server_thread.start()

    base_url = f"http://{settings.host}:{settings.port}"

    def on_open_studio(_icon, _item):
        webbrowser.open(f"{base_url}/")

    def on_open_docs(_icon, _item):
        webbrowser.open(f"{base_url}/docs")

    def on_clear_cache(_icon, _item):
        app.state.engine_state.cache.clear()

    def on_quit(icon, _item):
        server.should_exit = True
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(f"PolySub Voice v{__version__} ({settings.host}:{settings.port})", None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Open Voice Preview Studio", on_open_studio, default=True),
        pystray.MenuItem("Open API Docs", on_open_docs),
        pystray.MenuItem("Clear Audio Cache", on_clear_cache),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", on_quit),
    )

    icon = pystray.Icon("polysub-voice", _make_tray_icon(), "PolySub Voice Companion", menu)
    icon.run()
    server_thread.join(timeout=3.0)


if __name__ == "__main__":
    main()
