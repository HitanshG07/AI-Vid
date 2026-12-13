"""Smoke Test 1 (run in venvs/audio_cpu): Qwen3 TTS 5 rapid lines -> Whisper WER <= 0.12 each, VRAM freed after exit."""
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wer import wer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "audio" / "smoke" / "s1"
QWEN_PY = ROOT / "venvs" / "qwen3_tts" / "Scripts" / "python.exe"
LINES = [
    ("l01", "ryan", "Very fast, frustrated teenage rant, rapid-fire delivery.",
     "Okay so I spent all my Robux on this sword and it literally broke on the first swing, are you kidding me right now?"),
    ("l02", "ryan", "Very fast, panicked and loud.",
     "No no no, the lava is rising, grab the ladder, grab the ladder, why is nobody grabbing the ladder?"),
    ("l03", "aiden", "Calm, dry, slightly amused side character.",
     "Maybe read the item description next time, it clearly says wooden sword."),
    ("l04", "ryan", "Very fast, outraged, rapid-fire.",
     "Wooden? Wooden? Who sells a wooden sword for five hundred Robux in a dragon fighting game?"),
    ("l05", "aiden", "Deadpan, quick.",
     "The same guy who sold you that invisible backpack last week."),
]


def load16k(path):
    import soundfile as sf
    from scipy.signal import resample_poly
    a, sr = sf.read(path, dtype="float32", always_2d=True)
    return resample_poly(a.mean(1), 16000, sr).astype("float32")


def vram_used():
    q = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                       capture_output=True, text=True).stdout
    return int(q.split()[0])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    job = OUT / "job.json"
    job.write_text(json.dumps({"out_dir": str(OUT), "lines": [
        {"id": i, "speaker": s, "instruct": ins, "text": t} for i, s, ins, t in LINES]}), encoding="utf-8")
    before = vram_used()
    t = time.perf_counter()
    p = subprocess.Popen([str(QWEN_PY), str(ROOT / "audio" / "worker_qwen3.py"), str(job)])
    peak = before
    while p.poll() is None:
        peak = max(peak, vram_used()); time.sleep(0.5)
    if p.returncode:
        raise SystemExit(f"worker failed rc={p.returncode}")
    tts_s = time.perf_counter() - t
    time.sleep(2)
    after = vram_used()
    pids = subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"],
                          capture_output=True, text=True).stdout.split()
    leaked = after - before
    worker_alive = str(p.pid) in pids

    from faster_whisper import WhisperModel
    wm = WhisperModel("small.en", device="cpu", compute_type="int8")
    man = json.loads((OUT / "tts_manifest.json").read_text(encoding="utf-8"))
    rows, ok = [], True
    for ln in man["lines"]:
        hyp = " ".join(s.text for s in wm.transcribe(load16k(ln["wav"]), language="en", beam_size=5)[0])
        w = wer(ln["text"], hyp)
        wpm = len(ln["text"].split()) / ln["sec"] * 60
        rows.append({"id": ln["id"], "wer": round(w, 3), "wpm": round(wpm), "sec": ln["sec"], "hyp": hyp.strip()})
        ok &= w <= 0.12
    vram_ok = leaked <= 0 and not worker_alive        # worker's VRAM fully returned (device total back to baseline)
    res = {"pass": bool(ok and vram_ok), "wer_ok": bool(ok), "vram_ok": vram_ok, "vram_before_mb": before,
           "vram_peak_mb": peak, "vram_after_mb": after, "vram_leak_mb": leaked, "tts_wall_s": round(tts_s, 1),
           "peak_alloc_mb": man["peak_vram_mb"], "lines": rows}
    (OUT / "smoke1_result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
