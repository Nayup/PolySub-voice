"""Base protocol and types for PolySub Voice TTS engines."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Dict, List, Optional, Protocol

import numpy as np


class SynthesisCancelled(Exception):
    """Raised when a synthesis job is cancelled due to client disconnect or seek."""


@dataclass(frozen=True)
class VoiceInfo:
    id: str
    name: str
    gender: str        # "female" | "male" | "neutral"
    region: str        # e.g. "North", "South", "General"
    language: str      # e.g. "vi-VN"
    description: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "gender": self.gender,
            "region": self.region,
            "language": self.language,
            "description": self.description,
        }


class BaseTTSEngine(Protocol):
    engine_id: str
    display_name: str
    sample_rate: int
    device: str

    def list_voices(self) -> List[VoiceInfo]:
        ...

    def recommended_slots(self) -> Dict[str, str]:
        """Return recommended voice IDs for PolySub speaker slots (N, M1, F1, M2, F2)."""
        ...

    def resolve_voice(self, requested: Optional[str]) -> str:
        ...

    def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
        cancel_event: Optional[threading.Event] = None,
    ) -> np.ndarray:
        ...

    def close(self) -> None:
        ...
