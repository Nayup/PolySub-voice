"""OpenAI-compatible FastAPI TTS server tailored for PolySub real-time dubbing."""

from __future__ import annotations

import asyncio
import threading
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import __version__
from .audio import encode_wav_bytes, trim_silence
from .cache import AudioLRUCache, CachedAudio
from .config import Settings
from .engines import create_engine
from .engines.base import BaseTTSEngine, SynthesisCancelled
from .studio_ui import STUDIO_HTML

_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "[::1]", "testserver"})


class SpeechRequest(BaseModel):
    model: str = Field(default="bambu-breeze", description="Model identifier")
    input: str = Field(..., min_length=1, max_length=4000, description="Text to synthesize")
    voice: str = Field(default="", description="Voice ID, display name, or PolySub slot alias")
    response_format: str = Field(default="wav", description="Requested audio format (returns WAV)")
    speed: float = Field(default=1.0, ge=0.5, le=2.0, description="Speech speed multiplier")


class EngineState:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.status: str = "loading"
        self.error: Optional[str] = None
        self.engine: Optional[BaseTTSEngine] = None
        self.cache = AudioLRUCache(
            max_items=settings.cache_max_items,
            max_bytes=settings.cache_max_bytes,
        )
        self._ready = threading.Event()
        self._synth_lock = threading.Lock()

    def load_sync(self) -> None:
        try:
            self.engine = create_engine(self.settings)
            self.status = "ok"
            self.error = None
        except Exception as exc:
            self.status = "error"
            self.error = str(exc)
        finally:
            self._ready.set()

    def start_background_load(self) -> None:
        thread = threading.Thread(target=self.load_sync, name="polysub-voice-loader", daemon=True)
        thread.start()

    def close(self) -> None:
        if self.engine is not None:
            self.engine.close()
            self.engine = None


def create_app(settings: Optional[Settings] = None, eager_load: bool = False) -> FastAPI:
    cfg = settings or Settings.from_env()
    state = EngineState(cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if eager_load:
            state.load_sync()
        else:
            state.start_background_load()
        try:
            yield
        finally:
            state.close()

    app = FastAPI(
        title="PolySub Voice Companion",
        version=__version__,
        description="Local OpenAI-compatible AI TTS server for PolySub real-time video dubbing.",
        lifespan=lifespan,
    )
    app.state.engine_state = state

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Duration-Seconds", "X-Elapsed-Seconds", "X-RTF", "X-Cache", "X-Voice-Id"],
    )

    @app.middleware("http")
    async def localhost_host_guard(request: Request, call_next):
        host_header = (request.headers.get("host") or "").split(":")[0].strip().lower()
        if host_header and host_header not in _LOCAL_HOSTS and cfg.host in ("127.0.0.1", "localhost"):
            return Response(status_code=403, content="Forbidden host header")
        return await call_next(request)

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def voice_studio_ui():
        return HTMLResponse(STUDIO_HTML)

    @app.get("/health")
    def health():
        eng = state.engine
        return {
            "status": state.status,
            "version": __version__,
            "engine": eng.engine_id if eng else cfg.engine,
            "display_name": eng.display_name if eng else cfg.engine,
            "device": eng.device if eng else "cpu",
            "sample_rate": eng.sample_rate if eng else None,
            "voices_count": len(eng.list_voices()) if eng else 0,
            "cache": state.cache.stats(),
            "error": state.error,
        }

    @app.get("/v1/models")
    def list_models():
        eng = state.engine
        model_id = eng.engine_id if eng else cfg.engine
        return {
            "object": "list",
            "data": [
                {
                    "id": model_id,
                    "object": "model",
                    "owned_by": "polysub-voice",
                    "ready": state.status == "ok",
                }
            ],
        }

    @app.get("/v1/voices")
    def list_voices():
        if state.status == "loading":
            raise HTTPException(status_code=503, detail="Model is still loading")
        if state.status != "ok" or state.engine is None:
            raise HTTPException(status_code=500, detail=state.error or "Engine unavailable")
        return {
            "engine": state.engine.engine_id,
            "sample_rate": state.engine.sample_rate,
            "recommended_slots": state.engine.recommended_slots(),
            "voices": [v.to_dict() for v in state.engine.list_voices()],
        }

    @app.post("/v1/cache/clear")
    def clear_cache():
        cleared = state.cache.clear()
        return {"cleared": cleared}

    @app.post("/v1/audio/speech")
    async def create_speech(req: SpeechRequest, request: Request):
        if state.status == "loading":
            raise HTTPException(status_code=503, detail="TTS model is still loading, retry shortly.")
        if state.status != "ok" or state.engine is None:
            raise HTTPException(status_code=500, detail=state.error or "TTS engine failed to load.")

        text = req.input.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Input text must not be empty.")

        eng = state.engine
        try:
            voice_id = eng.resolve_voice(req.voice)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        speed = round(float(req.speed), 2)
        cache_key = (eng.engine_id, voice_id, f"{speed:.2f}", text)
        cached = state.cache.get(cache_key)
        if cached is not None:
            return Response(
                content=cached.data,
                media_type=cached.media_type,
                headers={
                    "X-Duration-Seconds": f"{cached.duration_seconds:.3f}",
                    "X-Elapsed-Seconds": "0.001",
                    "X-RTF": "0.000",
                    "X-Cache": "HIT",
                    "X-Voice-Id": voice_id,
                },
            )

        cancel_event = threading.Event()

        async def watch_disconnect():
            while not cancel_event.is_set():
                if await request.is_disconnected():
                    cancel_event.set()
                    return
                await asyncio.sleep(0.05)

        def run_synthesis() -> tuple[bytes, float, float]:
            t0 = time.perf_counter()
            with state._synth_lock:
                if cancel_event.is_set():
                    raise SynthesisCancelled("Cancelled before synthesis lock acquired")
                pcm = eng.synthesize(text, voice=voice_id, speed=speed, cancel_event=cancel_event)
            if cfg.trim_silence and pcm.size > 0:
                pcm = trim_silence(pcm, eng.sample_rate, threshold_db=cfg.trim_threshold_db)
            wav_bytes = encode_wav_bytes(pcm, eng.sample_rate)
            duration = pcm.size / float(eng.sample_rate) if eng.sample_rate else 0.0
            elapsed = time.perf_counter() - t0
            return wav_bytes, duration, elapsed

        watcher = asyncio.create_task(watch_disconnect())
        try:
            wav_bytes, duration, elapsed = await asyncio.to_thread(run_synthesis)
        except SynthesisCancelled:
            return Response(status_code=499)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Synthesis failed: {exc}") from exc
        finally:
            cancel_event.set()
            watcher.cancel()

        entry = CachedAudio(
            data=wav_bytes,
            media_type="audio/wav",
            duration_seconds=duration,
            sample_rate=eng.sample_rate,
        )
        state.cache.put(cache_key, entry)
        rtf = elapsed / duration if duration > 0 else 0.0
        return Response(
            content=wav_bytes,
            media_type="audio/wav",
            headers={
                "X-Duration-Seconds": f"{duration:.3f}",
                "X-Elapsed-Seconds": f"{elapsed:.3f}",
                "X-RTF": f"{rtf:.3f}",
                "X-Cache": "MISS",
                "X-Voice-Id": voice_id,
            },
        )

    return app
