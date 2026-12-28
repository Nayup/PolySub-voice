"""Bambu Breeze (Apache-2.0) ONNX CPU engine for PolySub Voice Companion."""

from __future__ import annotations

import json
import os
import threading
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from .bambu_g2p import encode_text, split_chunks
from .base import SynthesisCancelled, VoiceInfo

BAMBU_REPO = "Achilles822/bambu-breeze"
BAMBU_REVISION = "53ef1c1b81d01ba277741dbb8bfc3ab4ab722548"
BAMBU_VOICES = (
    "vi_nu2_bac", "vi_nam1_bac", "vi_nam10_bac", "vi_nu1_bac", "vi_nu4_bac",
    "vi_nu6_nam", "vi_nam2_bac", "vi_nam4_bac", "vi_nam7_nam", "vi_nam8_nam",
)
BAMBU_ALLOW_PATTERNS = (
    "onnx/bambu_bert.onnx",
    "onnx/bambu_synth.onnx",
    "voices/voices.json",
    *(f"voices/{vid}.npy" for vid in BAMBU_VOICES),
    "README.md",
)

_GENDER_MAP = {"F": ("female", "Nữ"), "M": ("male", "Nam")}
_REGION_MAP = {"Bac": ("North", "Miền Bắc"), "Nam": ("South", "Miền Nam")}


class BambuBreezeEngine:
    """Lightweight Vietnamese 24 kHz ONNX TTS engine (Apache-2.0, torch-free)."""

    engine_id = "bambu"
    display_name = "Bambu Breeze (Vietnamese 24kHz ONNX)"
    sample_rate = 24_000
    device = "cpu"

    def __init__(self, models_dir: Path, intra_op_threads: int = 0) -> None:
        self._models_dir = Path(models_dir) / "bambu-breeze"
        self._intra_op_threads = intra_op_threads
        self._voices: List[VoiceInfo] = []
        self._styles: Dict[str, np.ndarray] = {}
        self._name_to_id: Dict[str, str] = {}
        self._bert = None
        self._synth = None
        self._load()

    def _ensure_files(self) -> Path:
        from huggingface_hub import snapshot_download

        self._models_dir.mkdir(parents=True, exist_ok=True)
        bert_path = self._models_dir / "onnx" / "bambu_bert.onnx"
        synth_path = self._models_dir / "onnx" / "bambu_synth.onnx"
        voices_json = self._models_dir / "voices" / "voices.json"
        if bert_path.is_file() and synth_path.is_file() and voices_json.is_file():
            return self._models_dir

        snapshot_download(
            repo_id=BAMBU_REPO,
            revision=BAMBU_REVISION,
            allow_patterns=list(BAMBU_ALLOW_PATTERNS),
            local_dir=str(self._models_dir),
        )
        return self._models_dir

    def _load(self) -> None:
        import onnxruntime as ort

        model_dir = self._ensure_files()
        threads = self._intra_op_threads or min(max((os.cpu_count() or 2) // 2, 1), 8)

        def make_session(filename: str):
            opts = ort.SessionOptions()
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            opts.intra_op_num_threads = threads
            opts.inter_op_num_threads = 1
            opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
            return ort.InferenceSession(
                str(model_dir / "onnx" / filename),
                sess_options=opts,
                providers=["CPUExecutionProvider"],
            )

        self._bert = make_session("bambu_bert.onnx")
        self._synth = make_session("bambu_synth.onnx")

        voices_meta = json.loads((model_dir / "voices" / "voices.json").read_text(encoding="utf-8"))
        for item in voices_meta:
            vid = str(item["id"])
            name = unicodedata.normalize("NFC", str(item["name"]))
            gender, gender_vi = _GENDER_MAP.get(item.get("gender", ""), ("neutral", ""))
            region, region_vi = _REGION_MAP.get(item.get("region", ""), ("General", ""))
            style_path = model_dir / "voices" / f"{vid}.npy"
            if not style_path.is_file():
                continue
            self._styles[vid] = np.load(style_path).astype(np.float32).reshape(1, 256)
            self._name_to_id[name.casefold()] = vid
            self._voices.append(
                VoiceInfo(
                    id=vid,
                    name=name,
                    gender=gender,
                    region=region,
                    language="vi-VN",
                    description=f"{gender_vi} · {region_vi}".strip(" ·"),
                )
            )

        if not self._voices:
            raise RuntimeError("No Bambu Breeze voices were loaded.")

    def list_voices(self) -> List[VoiceInfo]:
        return list(self._voices)

    def recommended_slots(self) -> Dict[str, str]:
        females = [v.id for v in self._voices if v.gender == "female"]
        males = [v.id for v in self._voices if v.gender == "male"]
        default_id = self._voices[0].id
        f1 = females[0] if females else default_id
        f2 = females[1] if len(females) > 1 else f1
        m1 = males[0] if males else default_id
        m2 = males[1] if len(males) > 1 else m1
        return {"N": f1, "F1": f1, "M1": m1, "F2": f2, "M2": m2}

    def resolve_voice(self, requested: Optional[str]) -> str:
        raw = unicodedata.normalize("NFC", (requested or "").strip())
        if raw in self._styles:
            return raw

        low = raw.casefold()
        if low in self._name_to_id:
            return self._name_to_id[low]

        # Auto-map PolySub / OpenAI / Kokoro default placeholders to Vietnamese voices
        slots = self.recommended_slots()
        alias_map = {
            "": slots["N"],
            "default": slots["N"],
            "n": slots["N"],
            "f1": slots["F1"],
            "f2": slots["F2"],
            "m1": slots["M1"],
            "m2": slots["M2"],
            "alloy": slots["N"],
            "nova": slots["F1"],
            "shimmer": slots["F2"],
            "onyx": slots["M1"],
            "echo": slots["M2"],
            "af_heart": slots["F1"],
            "af_bella": slots["F2"],
            "am_adam": slots["M1"],
            "am_michael": slots["M2"],
        }
        if low in alias_map:
            return alias_map[low]

        raise ValueError(f"Unknown voice '{requested}'. Call GET /v1/voices for available voices.")

    def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        speed: float = 1.0,
        cancel_event: Optional[threading.Event] = None,
    ) -> np.ndarray:
        vid = self.resolve_voice(voice)
        style = self._styles[vid]
        spd = float(max(0.5, min(2.0, speed or 1.0)))
        chunks = split_chunks(text)
        if not chunks:
            return np.zeros(0, dtype=np.float32)

        parts: List[np.ndarray] = []
        gap = np.zeros(int(self.sample_rate * 0.14), dtype=np.float32)
        for idx, chunk in enumerate(chunks):
            if cancel_event is not None and cancel_event.is_set():
                raise SynthesisCancelled("Synthesis cancelled")
            ids = encode_text(chunk)
            if not ids:
                continue
            x = np.array([[0, *ids, 0]], dtype=np.int64)
            bd = self._bert.run(None, {"input_ids": x})[0]
            if cancel_event is not None and cancel_event.is_set():
                raise SynthesisCancelled("Synthesis cancelled")
            wav = self._synth.run(
                None,
                {"input_ids": x, "bd": bd, "style": style, "speed": np.array([spd], dtype=np.float32)},
            )[0]
            if idx > 0 and parts:
                parts.append(gap)
            parts.append(np.asarray(wav, dtype=np.float32).reshape(-1))

        return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)

    def close(self) -> None:
        self._bert = None
        self._synth = None
