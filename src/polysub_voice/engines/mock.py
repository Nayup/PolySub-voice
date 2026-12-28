"""Zero-download mock TTS engine for fast automated testing and CI."""

from __future__ import annotations

import threading
from typing import Dict, List, Optional

import numpy as np

from .base import SynthesisCancelled, VoiceInfo


class MockSineEngine:
    engine_id = "mock"
    display_name = "PolySub Mock Engine (Testing)"
    sample_rate = 24_000
    device = "cpu"

    _VOICES = [
        VoiceInfo("vi_f1", "Lan (Nữ Bắc)", "female", "North", "vi-VN", "Mock female voice 1"),
        VoiceInfo("vi_m1", "Minh (Nam Bắc)", "male", "North", "vi-VN", "Mock male voice 1"),
        VoiceInfo("vi_f2", "Thảo (Nữ Nam)", "female", "South", "vi-VN", "Mock female voice 2"),
        VoiceInfo("vi_m2", "Nam (Nam Nam)", "male", "South", "vi-VN", "Mock male voice 2"),
    ]
    _FREQS = {"vi_f1": 330.0, "vi_m1": 180.0, "vi_f2": 370.0, "vi_m2": 155.0}
    _ALIASES = {
        "": "vi_f1",
        "default": "vi_f1",
        "alloy": "vi_f1",
        "nova": "vi_f1",
        "shimmer": "vi_f2",
        "onyx": "vi_m1",
        "echo": "vi_m2",
        "af_heart": "vi_f1",
        "af_bella": "vi_f2",
        "am_adam": "vi_m1",
        "am_michael": "vi_m2",
        "n": "vi_f1",
        "f1": "vi_f1",
        "f2": "vi_f2",
        "m1": "vi_m1",
        "m2": "vi_m2",
    }

    def list_voices(self) -> List[VoiceInfo]:
        return list(self._VOICES)

    def recommended_slots(self) -> Dict[str, str]:
        return {"N": "vi_f1", "F1": "vi_f1", "M1": "vi_m1", "F2": "vi_f2", "M2": "vi_m2"}

    def resolve_voice(self, requested: Optional[str]) -> str:
        key = (requested or "").strip().lower()
        if key in self._FREQS:
            return key
        if key in self._ALIASES:
            return self._ALIASES[key]
        for v in self._VOICES:
            if v.name.lower() == key:
                return v.id
        return "vi_f1"

    def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
        cancel_event: Optional[threading.Event] = None,
    ) -> np.ndarray:
        if cancel_event is not None and cancel_event.is_set():
            raise SynthesisCancelled("Synthesis cancelled before start")
        vid = self.resolve_voice(voice)
        freq = self._FREQS.get(vid, 260.0)
        clamped_speed = max(0.5, min(2.0, float(speed or 1.0)))
        duration = max(0.18, min(2.5, (len(text.strip()) * 0.03) / clamped_speed))
        n = int(self.sample_rate * duration)
        t = np.arange(n, dtype=np.float32) / self.sample_rate
        # Add brief leading/trailing silence so trim_silence can be verified in tests
        pad = int(self.sample_rate * 0.06)
        tone = 0.25 * np.sin(2.0 * np.pi * freq * t, dtype=np.float32)
        return np.concatenate([np.zeros(pad, dtype=np.float32), tone, np.zeros(pad, dtype=np.float32)])

    def close(self) -> None:
        return None
