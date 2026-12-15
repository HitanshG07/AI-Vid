"""One-shot CPU TTS worker, native English Kokoro 82M (run in venvs/audio_cpu, kokoro==0.9.4).

    python audio/worker_kokoro.py job.json
job.json: {"out_dir": "...", "lines": [{"id": "s01", "text": "...", "speaker": "am_puck", "speed": 1.22}]}
Writes <out_dir>/<id>.wav (24 kHz mono) and <out_dir>/tts_manifest.json. Voices: af_* American female, am_* male.
"""
import json
import sys
import time
from pathlib import Path

SR = 24000


def main(job_path):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    out = Path(job["out_dir"]); out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    man = {"model": "hexgrad/Kokoro-82M", "load_s": round(time.perf_counter() - t0, 1), "lines": []}
    for ln in job["lines"]:
        t = time.perf_counter()
        audio = np.concatenate([np.asarray(a, dtype=np.float32) for _, _, a in
                                pipe(ln["text"], voice=ln["speaker"], speed=float(ln.get("speed", 1.0)))])
        p = out / f"{ln['id']}.wav"
        sf.write(p, audio, SR)
        man["lines"].append({**ln, "wav": str(p), "sec": round(len(audio) / SR, 3), "gen_s": round(time.perf_counter() - t, 2)})
    (out / "tts_manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print("TTS_OK", json.dumps({"load_s": man["load_s"], "lines": len(man["lines"])}))


if __name__ == "__main__":
    main(sys.argv[1])
