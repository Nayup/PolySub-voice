"""Unit and integration tests for PolySub Voice Companion."""

from __future__ import annotations

import io
import threading

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from polysub_voice.audio import encode_wav_bytes, trim_silence
from polysub_voice.cache import AudioLRUCache, CachedAudio
from polysub_voice.config import Settings
from polysub_voice.engines.bambu_g2p import split_chunks
from polysub_voice.engines.base import SynthesisCancelled
from polysub_voice.engines.mock import MockSineEngine
from polysub_voice.server import create_app


@pytest.fixture()
def client():
    settings = Settings(engine="mock", trim_silence=True)
    app = create_app(settings=settings, eager_load=True)
    with TestClient(app) as c:
        yield c


def test_trim_silence_removes_leading_and_trailing_zeros():
    sr = 24_000
    tone = 0.5 * np.sin(2 * np.pi * 440 * np.arange(sr // 4, dtype=np.float32) / sr)
    padded = np.concatenate([np.zeros(sr // 2, dtype=np.float32), tone, np.zeros(sr // 2, dtype=np.float32)])
    trimmed = trim_silence(padded, sr, threshold_db=-35.0, pad_ms=10.0, fade_ms=5.0)
    assert trimmed.size < padded.size * 0.5
    assert trimmed.size >= tone.size


def test_encode_wav_bytes_produces_valid_pcm16():
    sr = 24_000
    pcm = np.linspace(-1.5, 1.5, 1200, dtype=np.float32)
    raw = encode_wav_bytes(pcm, sr)
    data, read_sr = sf.read(io.BytesIO(raw), dtype="float32")
    assert read_sr == sr
    assert data.size == pcm.size
    assert float(np.max(np.abs(data))) <= 1.0


def test_lru_cache_eviction_and_hits():
    cache = AudioLRUCache(max_items=2, max_bytes=100)
    a = CachedAudio(b"a" * 40, "audio/wav", 0.5, 24000)
    b = CachedAudio(b"b" * 40, "audio/wav", 0.5, 24000)
    c = CachedAudio(b"c" * 40, "audio/wav", 0.5, 24000)

    cache.put(("k1",), a)
    cache.put(("k2",), b)
    assert cache.get(("k1",)) == a  # k1 becomes MRU
    cache.put(("k3",), c)           # evicts k2 (LRU)
    assert cache.get(("k2",)) is None
    assert cache.get(("k1",)) == a
    assert cache.get(("k3",)) == c
    assert cache.stats()["hits"] == 3


def test_split_chunks_handles_long_vietnamese_sentences():
    text = (
        "Khi học ngoại ngữ qua video, nếu bạn vừa nghe giọng gốc, vừa đọc phụ đề song ngữ, "
        "rồi lặp lại từng cụm từ ngắn, khả năng phản xạ sẽ tiến bộ rất nhanh. "
        "Bạn có muốn thử ngay hôm nay không?"
    )
    chunks = split_chunks(text, max_chars=90)
    assert len(chunks) >= 3
    assert all(len(c) <= 95 for c in chunks)


def test_mock_engine_respects_cancel_event():
    eng = MockSineEngine()
    ev = threading.Event()
    ev.set()
    with pytest.raises(SynthesisCancelled):
        eng.synthesize("Xin chào", cancel_event=ev)


def test_health_and_openai_models_endpoints(client: TestClient):
    h = client.get("/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["engine"] == "mock"
    assert body["sample_rate"] == 24000

    m = client.get("/v1/models")
    assert m.status_code == 200
    mbody = m.json()
    assert mbody["object"] == "list"
    assert mbody["data"][0]["id"] == "mock"
    assert mbody["data"][0]["ready"] is True


def test_voices_endpoint_exposes_polysub_slots(client: TestClient):
    r = client.get("/v1/voices")
    assert r.status_code == 200
    data = r.json()
    assert set(data["recommended_slots"].keys()) == {"N", "M1", "F1", "M2", "F2"}
    assert len(data["voices"]) == 4


def test_openai_speech_endpoint_caches_and_aliases_voices(client: TestClient):
    payload = {
        "model": "bambu-breeze",
        "voice": "am_adam",
        "input": "Xin chào từ PolySub Voice Companion.",
        "speed": 1.1,
        "response_format": "mp3",
    }
    r1 = client.post("/v1/audio/speech", json=payload)
    assert r1.status_code == 200
    assert r1.headers["content-type"].startswith("audio/wav")
    assert r1.headers["x-cache"] == "MISS"
    assert r1.headers["x-voice-id"] == "vi_m1"

    wav, sr = sf.read(io.BytesIO(r1.content), dtype="float32")
    assert sr == 24_000
    assert wav.size > 1000

    r2 = client.post("/v1/audio/speech", json=payload)
    assert r2.status_code == 200
    assert r2.headers["x-cache"] == "HIT"
    assert r2.content == r1.content

    cleared = client.post("/v1/cache/clear")
    assert cleared.status_code == 200
    assert cleared.json()["cleared"] == 1


def test_localhost_host_guard_blocks_external_host(client: TestClient):
    r = client.get("/health", headers={"Host": "evil.example.com"})
    assert r.status_code == 403


def test_voice_studio_preview_ui_renders(client: TestClient):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "PolySub Voice Studio" in r.text
    assert "Lấy ID Voice" in r.text

