"""Runtime configuration for PolySub Voice Companion."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def default_data_dir() -> Path:
    """Return platform-appropriate local app data directory."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "PolySubVoice"
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / "polysub-voice"
    return Path.home() / ".local" / "share" / "polysub-voice"


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8000
    engine: str = "bambu"
    data_dir: Path = default_data_dir()
    cache_max_items: int = 128
    cache_max_bytes: int = 32 * 1024 * 1024
    trim_silence: bool = True
    trim_threshold_db: float = -38.0
    intra_op_threads: int = 0

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @classmethod
    def from_env(cls) -> "Settings":
        data_env = os.environ.get("POLYSUB_VOICE_DATA_DIR")
        return cls(
            host=os.environ.get("POLYSUB_VOICE_HOST", "127.0.0.1").strip() or "127.0.0.1",
            port=int(os.environ.get("POLYSUB_VOICE_PORT", "8000")),
            engine=os.environ.get("POLYSUB_VOICE_ENGINE", "bambu").strip().lower() or "bambu",
            data_dir=Path(data_env) if data_env else default_data_dir(),
            cache_max_items=int(os.environ.get("POLYSUB_VOICE_CACHE_ITEMS", "128")),
            cache_max_bytes=int(os.environ.get("POLYSUB_VOICE_CACHE_MB", "32")) * 1024 * 1024,
            trim_silence=os.environ.get("POLYSUB_VOICE_TRIM_SILENCE", "1") != "0",
            intra_op_threads=int(os.environ.get("POLYSUB_VOICE_THREADS", "0")),
        )
