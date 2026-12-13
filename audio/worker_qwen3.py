"""One-shot GPU TTS worker (run in venvs/qwen3_tts). Exits after the job so VRAM is fully released.

    python audio/worker_qwen3.py job.json
job.json: {"out_dir": "...", "lines": [{"id": "l01", "text": "...", "speaker": "Ryan", "instruct": "fast angry rant"}]}
Writes <out_dir>/<id>.wav (24 kHz mono) and <out_dir>/tts_manifest.json.
"""
import json
import sys
import time
from pathlib import Path

MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"


def main(job_path):
    import soundfile as sf
    import torch
    from faster_qwen3_tts import FasterQwen3TTS

    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    out = Path(job["out_dir"]); out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    model = FasterQwen3TTS.from_pretrained(MODEL, device="cuda", dtype=torch.bfloat16)
    model.warmup(prefill_len=100)
    manifest = {"model": MODEL, "load_s": round(time.perf_counter() - t0, 1), "lines": []}
    for ln in job["lines"]:
        t = time.perf_counter()
        wavs, sr = model.generate_custom_voice(text=ln["text"], speaker=ln["speaker"], language="English",
                                               instruct=ln.get("instruct"))
        p = out / f"{ln['id']}.wav"
        sf.write(p, wavs[0], sr)
        manifest["lines"].append({**ln, "wav": str(p), "sec": round(len(wavs[0]) / sr, 3),
                                  "gen_s": round(time.perf_counter() - t, 2)})
    manifest["peak_vram_mb"] = round(torch.cuda.max_memory_allocated() / 2**20)
    (out / "tts_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print("TTS_OK", json.dumps({k: manifest[k] for k in ("load_s", "peak_vram_mb")}))


if __name__ == "__main__":
    main(sys.argv[1])
