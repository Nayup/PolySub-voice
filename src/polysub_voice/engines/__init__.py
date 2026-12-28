"""Engine factory for PolySub Voice Companion."""

from __future__ import annotations

from ..config import Settings
from .base import BaseTTSEngine


def create_engine(settings: Settings) -> BaseTTSEngine:
    name = settings.engine.lower()
    if name == "mock":
        from .mock import MockSineEngine
        return MockSineEngine()
    if name == "bambu":
        from .bambu import BambuBreezeEngine
        return BambuBreezeEngine(
            models_dir=settings.models_dir,
            intra_op_threads=settings.intra_op_threads,
        )
    raise ValueError(f"Unsupported engine '{settings.engine}'. Expected 'bambu' or 'mock'.")
