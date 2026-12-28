"""Command-line entry point for PolySub Voice Companion."""

from __future__ import annotations

import argparse
from dataclasses import replace

import uvicorn

from . import __version__
from .config import Settings
from .server import create_app


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polysub-voice",
        description="PolySub Voice Companion — local OpenAI-compatible AI TTS server.",
    )
    parser.add_argument("--host", default=None, help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Bind port (default: 8000)")
    parser.add_argument(
        "--engine",
        choices=["bambu", "mock"],
        default=None,
        help="TTS engine backend (default: bambu)",
    )
    parser.add_argument("--no-trim", action="store_true", help="Disable auto silence trimming")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv=None) -> None:
    args = build_parser().parse_args(argv)
    settings = Settings.from_env()
    if args.host:
        settings = replace(settings, host=args.host)
    if args.port:
        settings = replace(settings, port=args.port)
    if args.engine:
        settings = replace(settings, engine=args.engine)
    if args.no_trim:
        settings = replace(settings, trim_silence=False)

    print(
        f"[PolySub Voice v{__version__}] Starting on http://{settings.host}:{settings.port} "
        f"(engine={settings.engine})"
    )
    print(f"[PolySub Voice] Endpoint for PolySub Local TTS: http://{settings.host}:{settings.port}/v1/audio/speech")
    app = create_app(settings=settings, eager_load=False)
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info")


if __name__ == "__main__":
    main()
