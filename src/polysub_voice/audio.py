"""In-memory audio post-processing and encoding for low-latency dubbing."""

from __future__ import annotations

import io
import numpy as np
import soundfile as sf


def trim_silence(
    audio: np.ndarray,
    sample_rate: int,
    threshold_db: float = -38.0,
    pad_ms: float = 20.0,
    fade_ms: float = 5.0,
) -> np.ndarray:
    """Trim leading and trailing silence with smooth edge fades.

    Keeps dubbing tightly aligned to subtitle timestamps without abrupt clicks.
    """
    wav = np.asarray(audio, dtype=np.float32).reshape(-1)
    if wav.size == 0:
        return wav

    peak = float(np.max(np.abs(wav)))
    if peak < 1e-6:
        return wav

    # Frame-based RMS energy (5 ms frames)
    frame_len = max(int(sample_rate * 0.005), 1)
    num_frames = wav.size // frame_len
    if num_frames < 4:
        return wav

    frames = wav[: num_frames * frame_len].reshape(num_frames, frame_len)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    db = 20.0 * np.log10(rms / peak)
    active = np.flatnonzero(db > threshold_db)
    if active.size == 0:
        return wav

    pad_samples = int(sample_rate * (pad_ms / 1000.0))
    start = max(0, int(active[0]) * frame_len - pad_samples)
    end = min(wav.size, (int(active[-1]) + 1) * frame_len + pad_samples)
    trimmed = wav[start:end].copy()

    fade_samples = min(int(sample_rate * (fade_ms / 1000.0)), trimmed.size // 4)
    if fade_samples > 1:
        ramp = np.linspace(0.0, 1.0, fade_samples, dtype=np.float32)
        trimmed[:fade_samples] *= ramp
        trimmed[-fade_samples:] *= ramp[::-1]

    return trimmed


def encode_wav_bytes(audio: np.ndarray, sample_rate: int) -> bytes:
    """Encode mono float32 audio directly to PCM16 WAV bytes in memory."""
    wav = np.asarray(audio, dtype=np.float32).reshape(-1)
    if wav.size > 0:
        peak = float(np.max(np.abs(wav)))
        if peak > 0.99:
            wav = wav * (0.99 / peak)
        wav = np.clip(wav, -1.0, 1.0)
    buf = io.BytesIO()
    sf.write(buf, wav, sample_rate, format="WAV", subtype="PCM_16")
    return buf.getvalue()
