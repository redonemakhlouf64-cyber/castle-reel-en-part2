#!/usr/bin/env python3
"""Transcribe the reference audio with faster-whisper (Arabic, word timestamps)."""
import json, os, sys
from pathlib import Path

src = Path(sys.argv[1] if len(sys.argv) > 1 else "asr/reference_16k.wav")
outdir = Path(sys.argv[2] if len(sys.argv) > 2 else "asr")
outdir.mkdir(parents=True, exist_ok=True)

from faster_whisper import WhisperModel
model_size = os.environ.get("WHISPER_MODEL", "large-v3")
model = WhisperModel(model_size, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
segments, info = model.transcribe(
    str(src), language="ar", task="transcribe", beam_size=5,
    vad_filter=True, vad_parameters={"min_silence_duration_ms": 350},
    word_timestamps=True, condition_on_previous_text=True,
    initial_prompt="هذا فيديو ماينكرافت بالدارجة المغربية عن بناء قلعة والدفاع عنها.",
)
rows = []
for s in segments:
    rows.append({
        "id": len(rows), "start": round(s.start, 3), "end": round(s.end, 3),
        "text": s.text.strip(),
        "words": [{"w": w.word, "start": round(w.start, 3), "end": round(w.end, 3),
                   "p": round(w.probability, 3)} for w in (s.words or [])],
    })
data = {"language": info.language, "language_probability": info.language_probability,
        "duration": info.duration, "model": model_size, "segments": rows}
(outdir / "transcript.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
with (outdir / "transcript.srt").open("w", encoding="utf-8") as f:
    def ts(t):
        h = int(t // 3600); m = int(t % 3600 // 60); sec = t % 60
        return f"{h:02d}:{m:02d}:{sec:06.3f}".replace(".", ",")
    for i, r in enumerate(rows, 1):
        f.write(f"{i}\n{ts(r['start'])} --> {ts(r['end'])}\n{r['text']}\n\n")
print(json.dumps({"segments": len(rows), "duration": info.duration, "language": info.language}, ensure_ascii=False))
for r in rows:
    print(f"[{r['start']:6.2f}-{r['end']:6.2f}] {r['text']}")
