# PolySub Voice Companion

Lightweight, 100% local, OpenAI-compatible AI TTS server built from scratch for **PolySub** real-time video dubbing.

## Highlights
- **Zero-config PolySub compatibility:** Listens on `http://127.0.0.1:8000` with `POST /v1/audio/speech` and `GET /v1/models` — works out of the box with PolySub's built-in **Local TTS** provider.
- **Built for real-time dubbing:**
  - **100% in-memory audio pipeline** (zero temp files on SSD).
  - **Auto silence trimming** with smooth 5 ms edge fades so dubbing locks tightly to subtitle timestamps.
  - **Bounded LRU audio cache** for instant (< 2 ms) replay during PolySub sentence loops / A–B word loops.
  - **Disconnect cancellation** to stop queued/multi-chunk synthesis early when seeking YouTube/Bilibili videos.
  - **Smart voice aliasing:** Automatically maps PolySub/OpenAI default placeholders (`alloy`, `nova`, `onyx`, `echo`, `af_heart`, `am_adam`, `M1`, `F1`, `M2`, `F2`, or empty) to distinct Vietnamese voices.
- **Commercial-friendly Apache-2.0 stack:** Uses **Bambu Breeze** (10 Vietnamese North/South voices, 24 kHz ONNX CPU, Apache-2.0) + **`sea-g2p`** (Rust/Python G2P, Apache-2.0). No PyTorch required, no GPL `espeak-ng` dependency.

## Quick Start

Requires Python 3.10+ and [`uv`](https://docs.astral.sh/uv/).

```bash
cd e:\Workspace\PolySub\PolySub-voice
uv sync
uv run polysub-voice
```

On the first run, Bambu Breeze (~310 MB ONNX) is downloaded once into `%LOCALAPPDATA%\PolySubVoice\models\bambu-breeze` and cached offline thereafter.

### Optional System Tray Mode
```bash
uv sync --extra tray
uv run polysub-voice-tray
```

## Connect from PolySub
1. Open PolySub **Options → AI Dubbing**.
2. Set **Provider** to **Local**.
3. Keep the default endpoint: `http://127.0.0.1:8000/v1/audio/speech`.
4. Click **Test** — PolySub verifies `GET /v1/models` and is ready to dub!
5. *(Optional)* Inspect `GET http://127.0.0.1:8000/v1/voices` to pick specific Vietnamese voice IDs (`vi_nu2_bac`, `vi_nam1_bac`, `vi_nu6_nam`, `vi_nam7_nam`, etc.) for `M1 / F1 / M2 / F2`.

## Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Engine status (`loading`/`ok`/`error`), sample rate, cache stats |
| `GET` | `/v1/models` | OpenAI-compatible model listing (used by PolySub Test button) |
| `GET` | `/v1/voices` | Available voices + recommended PolySub `M1/F1/M2/F2` slots |
| `POST` | `/v1/audio/speech` | OpenAI-compatible speech synthesis returning in-memory `audio/wav` |
| `POST` | `/v1/cache/clear` | Clear in-memory LRU audio cache |

## Running Tests
```bash
uv sync --group dev
uv run pytest
```

## License & Attributions
- **PolySub Voice Companion:** Apache License 2.0.
- **Bambu Breeze model weights:** [Achilles822/bambu-breeze](https://huggingface.co/Achilles822/bambu-breeze) / [Biubiu82/bambu-breeze](https://github.com/Biubiu82/bambu-breeze) (Apache-2.0, fine-tuned from [hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M), Apache-2.0).
- **sea-g2p:** [pnnbao97/sea-g2p](https://github.com/pnnbao97/sea-g2p) (Apache-2.0).
