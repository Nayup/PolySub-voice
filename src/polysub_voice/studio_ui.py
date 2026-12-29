"""Self-contained HTML Voice Preview & Picker Studio served at GET /."""

STUDIO_HTML = """<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PolySub Voice Studio — Nghe thử & Chọn giọng đọc</title>
  <style>
    :root {
      --bg: #0b1120;
      --panel: #111827;
      --card: #1e293b;
      --border: #334155;
      --ink: #f1f5f9;
      --muted: #94a3b8;
      --accent: #14b8a6;
      --accent-bg: rgba(20, 184, 166, 0.14);
      --gold: #f59e0b;
      --gold-bg: rgba(245, 158, 11, 0.14);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.5;
    }
    .wrap { max-width: 980px; margin: 0 auto; padding: 28px 20px 56px; }
    header { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin-bottom: 22px; }
    h1 { margin: 0; font-size: 22px; font-weight: 700; display: flex; align-items: center; gap: 10px; }
    .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--gold); display: inline-block; }
    .dot.ok { background: #22c55e; box-shadow: 0 0 10px rgba(34,197,94,.5); }
    .sub { color: var(--muted); font-size: 13.5px; margin: 4px 0 0; }
    .endpoint-bar {
      background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
      padding: 12px 16px; margin-bottom: 18px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
      font-size: 13px;
    }
    code { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; color: var(--accent); background: var(--accent-bg); padding: 3px 8px; border-radius: 6px; }
    .composer {
      background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
      padding: 16px; margin-bottom: 22px; display: grid; gap: 12px;
    }
    textarea {
      width: 100%; min-height: 74px; resize: vertical; background: var(--card); color: var(--ink);
      border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; font: inherit; font-size: 14px;
    }
    textarea:focus { outline: none; border-color: var(--accent); }
    .controls { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
    .presets { display: flex; gap: 6px; flex-wrap: wrap; }
    .chip {
      background: var(--card); color: var(--muted); border: 1px solid var(--border);
      border-radius: 999px; padding: 4px 11px; font-size: 12px; cursor: pointer;
    }
    .chip:hover { color: var(--ink); border-color: var(--accent); }
    .speed-box { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--muted); }
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 14px; }
    .card {
      background: var(--card); border: 1px solid var(--border); border-radius: 12px;
      padding: 14px 16px; display: flex; flex-direction: column; justify-content: space-between; gap: 12px;
      transition: border-color .15s ease, transform .15s ease;
    }
    .card.playing { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
    .card-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .v-name { font-weight: 650; font-size: 15.5px; }
    .badge { font-size: 11.5px; padding: 2px 9px; border-radius: 999px; background: var(--accent-bg); color: var(--accent); font-weight: 600; }
    .badge.female { background: var(--gold-bg); color: var(--gold); }
    .id-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; background: rgba(15,23,42,.55); padding: 6px 10px; border-radius: 8px; border: 1px dashed var(--border); }
    .v-id { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12.5px; color: #cbd5e1; }
    .slot-pill { font-size: 11px; color: var(--accent); font-weight: 700; }
    .actions { display: flex; align-items: center; gap: 8px; }
    button.btn {
      flex: 1; padding: 8px 12px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--panel); color: var(--ink); font-weight: 600; font-size: 13px; cursor: pointer;
    }
    button.btn:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); }
    button.btn.primary { background: var(--accent); border-color: var(--accent); color: #042f2e; }
    button.btn.primary:hover:not(:disabled) { filter: brightness(1.08); color: #042f2e; }
    button.btn:disabled { opacity: .55; cursor: wait; }
    .meta { font-size: 11.5px; color: var(--muted); min-height: 16px; }
    .toast {
      position: fixed; bottom: 22px; right: 22px; background: #0f766e; color: #fff;
      padding: 10px 16px; border-radius: 10px; font-size: 13.5px; font-weight: 600;
      box-shadow: 0 10px 25px rgba(0,0,0,.35); opacity: 0; transform: translateY(8px);
      transition: opacity .18s ease, transform .18s ease; pointer-events: none;
    }
    .toast.show { opacity: 1; transform: translateY(0); }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1><span id="status-dot" class="dot"></span> PolySub Voice Studio</h1>
        <p class="sub" id="status-text">Đang kiểm tra trạng thái mô hình...</p>
      </div>
    </header>

    <div class="endpoint-bar">
      <span>Endpoint cho <b>PolySub → Options → AI Dubbing (Local)</b>: <code id="ep-url"></code></span>
      <button class="chip" id="copy-ep">Sao chép Endpoint</button>
    </div>

    <div class="composer">
      <textarea id="sample-text">Xin chào! Đây là giọng thuyết minh tiếng Việt của PolySub, đọc liền mạch và tự nhiên khi xem YouTube.</textarea>
      <div class="controls">
        <div class="presets">
          <button class="chip" data-sample="Xin chào! Đây là giọng thuyết minh tiếng Việt của PolySub, đọc liền mạch và tự nhiên khi xem YouTube.">Câu giới thiệu</button>
          <button class="chip" data-sample="Như bạn có thể thấy, hầu hết mọi người ở New York đều đi bộ vì đường phố rất đông đúc.">Thuyết minh du lịch</button>
          <button class="chip" data-sample="Hôm nay ngày 20/11/2026, tốc độ xử lý AI Dubbing đã tăng 15% chỉ với 100.000 đồng.">Số liệu & Tiếng Anh</button>
        </div>
        <div class="speed-box">
          <label for="speed">Tốc độ:</label>
          <input id="speed" type="range" min="0.6" max="1.6" step="0.05" value="1" />
          <span id="speed-val">1.00×</span>
        </div>
      </div>
    </div>

    <div id="voices-grid" class="grid"></div>
  </div>

  <div id="toast" class="toast"></div>

  <script>
    const epUrl = location.origin + "/v1/audio/speech";
    document.getElementById("ep-url").textContent = epUrl;
    const grid = document.getElementById("voices-grid");
    const dot = document.getElementById("status-dot");
    const statusText = document.getElementById("status-text");
    const speedInput = document.getElementById("speed");
    const speedVal = document.getElementById("speed-val");
    const sampleInput = document.getElementById("sample-text");
    let currentAudio = null;
    let activeCard = null;

    function showToast(msg) {
      const t = document.getElementById("toast");
      t.textContent = msg;
      t.classList.add("show");
      clearTimeout(showToast._timer);
      showToast._timer = setTimeout(() => t.classList.remove("show"), 2200);
    }

    document.getElementById("copy-ep").onclick = () => {
      navigator.clipboard.writeText(epUrl);
      showToast("Đã chép Endpoint: " + epUrl);
    };

    document.querySelectorAll("[data-sample]").forEach(btn => {
      btn.onclick = () => { sampleInput.value = btn.dataset.sample; };
    });

    speedInput.oninput = () => { speedVal.textContent = Number(speedInput.value).toFixed(2) + "×"; };

    async function previewVoice(voiceId, card, metaEl, btn) {
      const text = sampleInput.value.trim();
      if (!text) return;
      if (currentAudio) {
        currentAudio.pause();
        currentAudio = null;
      }
      if (activeCard) activeCard.classList.remove("playing");

      btn.disabled = true;
      const origLabel = btn.textContent;
      btn.textContent = "Đang tạo...";
      metaEl.textContent = "Đang tổng hợp âm thanh...";

      try {
        const res = await fetch("/v1/audio/speech", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            model: "bambu",
            voice: voiceId,
            input: text,
            speed: Number(speedInput.value) || 1.0
          })
        });
        if (!res.ok) throw new Error("HTTP " + res.status);
        const dur = res.headers.get("X-Duration-Seconds") || "?";
        const rtf = res.headers.get("X-RTF") || "?";
        const cache = res.headers.get("X-Cache") || "";
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        currentAudio = audio;
        activeCard = card;
        card.classList.add("playing");
        metaEl.textContent = `Thời lượng: ${dur}s · RTF: ${rtf} (${cache})`;
        audio.onended = () => {
          card.classList.remove("playing");
          URL.revokeObjectURL(url);
        };
        await audio.play();
      } catch (err) {
        metaEl.textContent = "Lỗi: " + err.message;
      } finally {
        btn.disabled = false;
        btn.textContent = origLabel;
      }
    }

    function renderVoices(data) {
      const slots = data.recommended_slots || {};
      const slotByVoice = {};
      for (const [sl, vid] of Object.entries(slots)) {
        if (sl !== "N") slotByVoice[vid] = slotByVoice[vid] ? slotByVoice[vid] + "/" + sl : sl;
      }
      grid.replaceChildren();
      for (const v of data.voices || []) {
        const card = document.createElement("div");
        card.className = "card";

        const top = document.createElement("div");
        top.className = "card-top";
        const name = document.createElement("span");
        name.className = "v-name";
        name.textContent = v.name;
        const badge = document.createElement("span");
        badge.className = "badge" + (v.gender === "female" ? " female" : "");
        badge.textContent = v.description || v.region || v.gender;
        top.append(name, badge);

        const idRow = document.createElement("div");
        idRow.className = "id-row";
        const vid = document.createElement("span");
        vid.className = "v-id";
        vid.textContent = v.id;
        idRow.appendChild(vid);
        if (slotByVoice[v.id]) {
          const sp = document.createElement("span");
          sp.className = "slot-pill";
          sp.textContent = "Mặc định " + slotByVoice[v.id];
          idRow.appendChild(sp);
        }

        const meta = document.createElement("div");
        meta.className = "meta";
        meta.textContent = "Bấm Nghe thử để kiểm tra giọng đọc";

        const actions = document.createElement("div");
        actions.className = "actions";
        const playBtn = document.createElement("button");
        playBtn.className = "btn primary";
        playBtn.textContent = "▶ Nghe thử";
        const copyBtn = document.createElement("button");
        copyBtn.className = "btn";
        copyBtn.textContent = "Lấy ID Voice";

        playBtn.onclick = () => previewVoice(v.id, card, meta, playBtn);
        copyBtn.onclick = () => {
          navigator.clipboard.writeText(v.id);
          showToast("Đã chép mã giọng: " + v.id);
        };

        actions.append(playBtn, copyBtn);
        card.append(top, idRow, meta, actions);
        grid.appendChild(card);
      }
    }

    async function pollReady() {
      try {
        const r = await fetch("/health");
        const h = await r.json();
        if (h.status === "ok") {
          dot.classList.add("ok");
          statusText.textContent = `${h.display_name} · ${h.voices_count} giọng sẵn sàng (${h.sample_rate} Hz)`;
          const vr = await fetch("/v1/voices");
          if (vr.ok) renderVoices(await vr.json());
          return;
        }
        if (h.status === "error") {
          statusText.textContent = "Lỗi nạp mô hình: " + (h.error || "Không rõ");
          return;
        }
        statusText.textContent = "Đang nạp mô hình AI lần đầu, vui lòng chờ giây lát...";
      } catch {
        statusText.textContent = "Không kết nối được tới máy chủ.";
      }
      setTimeout(pollReady, 1500);
    }

    pollReady();
  </script>
</body>
</html>
"""
