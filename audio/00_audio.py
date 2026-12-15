"""Stage: dialogue audio for a story (run in venvs/audio_cpu).
    python audio/00_audio.py stories/<dir>

1. Every shot with a speaker+line becomes a TTS line. ONE clean prompt per line: Kokoro (af_/am_ voices, native
   English, cast.speed) or Qwen3 English speakers (ryan/aiden, emotion instruct only - never cast.style + emotion).
2. One-shot worker per engine (Kokoro on CPU in venvs/audio_cpu; Qwen3 in venvs/qwen3_tts, VRAM released on exit).
3. ffmpeg silenceremove (-42 dB): lead/trail silence gone, internal pauses > 0.20 s cut to 0.20 s.
4. Whisper small.en int8 audits each line; WER > 0.12 regenerates that line (max 3 retries) else fails closed.
5. Pace: spoken words / speech seconds in [max(175, story.pace_wpm - 20), 230] WPM, else fails closed.
6. Rhubarb 3-tier lip-sync per line.
Writes <story>/audio/lines/<id>.wav and <story>/audio/audio_manifest.json.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from rhubarb_sync import visemes_for  # noqa: E402
from smoke1 import load16k  # noqa: E402
from wer import wer  # noqa: E402

QWEN_PY = ROOT / "venvs" / "qwen3_tts" / "Scripts" / "python.exe"
CPU_PY = ROOT / "venvs" / "audio_cpu" / "Scripts" / "python.exe"
WPM_MIN, WPM_MAX = 175, 230
WER_MAX, RETRIES = 0.12, 3
EMOTION_INSTRUCT = {
    "angry_tense": "Fast, loud, exasperated rant with sharp emphasis.",
    "happy_excited": "Fast, bright, excited and playful.",
    "neutral": "Natural, casual, conversational pace.",
}


def lines_of(story):
    out = []
    for i, s in enumerate(story["shots"], 1):
        if s.get("speaker") and s.get("line"):
            cast = story["cast"][s["speaker"]]
            kok = cast["voice"][:3] in ("af_", "am_", "bf_", "bm_")
            out.append({"id": f"s{i:02d}", "shot": i, "speaker": s["speaker"], "voice": cast["voice"], "text": s["line"],
                        "engine": "kokoro" if kok else "qwen3",
                        "speed": round(cast.get("speed", 1.0) + (0.04 if s.get("emotion") == "angry_tense" else 0.0), 3),
                        "instruct": "" if kok else EMOTION_INSTRUCT[s.get("emotion", "neutral")]})
    return out


def trim_silence(wav):
    """Lead/trail silence removed, internal pauses > 0.20 s shortened to 0.20 s (-42 dB threshold)."""
    tmp = Path(wav).with_suffix(".trim.wav")
    f = ("silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.10,"         # 0.10 s air: soft onsets ("Rain", "Then") survive
         "silenceremove=stop_periods=-1:stop_duration=0.20:stop_threshold=-42dB:stop_silence=0.20,"
         "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.06,areverse")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", f, str(tmp)], check=True)
    Path(tmp).replace(wav)
    import soundfile as sf
    info = sf.info(str(wav))
    return round(info.frames / info.samplerate, 3)


def tts(lines, out_dir, tag):
    gen = {}
    for engine, py, worker in (("kokoro", CPU_PY, "worker_kokoro.py"), ("qwen3", QWEN_PY, "worker_qwen3.py")):
        sub = [l for l in lines if l["engine"] == engine]
        if not sub:
            continue
        job = out_dir / f"job_{tag}_{engine}.json"
        job.write_text(json.dumps({"out_dir": str(out_dir), "lines": [
            {"id": l["id"], "text": l["text"], "speaker": l["voice"], "speed": l["speed"],
             **({"instruct": l["instruct"]} if l["instruct"] else {})} for l in sub]}), encoding="utf-8")
        subprocess.run([str(py), str(HERE / worker), str(job)], check=True)
        man = json.loads((out_dir / "tts_manifest.json").read_text(encoding="utf-8"))
        gen.update({l["id"]: l for l in man["lines"]})
    return gen


def run(story_dir):
    story_dir = Path(story_dir)
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    lines = lines_of(story)
    out = story_dir / "audio" / "lines"; out.mkdir(parents=True, exist_ok=True)
    from faster_whisper import WhisperModel
    wm = WhisperModel("small.en", device="cpu", compute_type="int8")
    results, todo = {}, []
    old = story_dir / "audio" / "audio_manifest.json"
    cache = {}
    if old.exists():                                   # reuse lines that already passed with identical text/voice/style
        for r in json.loads(old.read_text(encoding="utf-8"))["lines"]:
            if r["wer"] <= WER_MAX and Path(r["wav"]).exists():
                cache[(r["text"], r["voice"], r["instruct"], r.get("speed"))] = r
    for l in lines:
        hit = cache.get((l["text"], l["voice"], l["instruct"], l["speed"]))
        if hit:
            results[l["id"]] = {**hit, **l, "cached": True}
            print(f"  {l['id']} {l['speaker']:<14} WER {hit['wer']:.3f} cached")
        else:
            todo.append(l)
    for attempt in range(1 + RETRIES):
        if not todo:
            break
        gen = tts(todo, out, f"a{attempt}")
        for l in todo:                                 # unique wav per text so cached files are never overwritten
            g = gen[l["id"]]; src = Path(g["wav"])
            dst = src.with_name(f"{l['id']}_{abs(hash((l['text'], l['voice'], l['speed']))) % 10**8}.wav")
            src.replace(dst); g["wav"] = str(dst)
            g["sec"] = trim_silence(dst)
        retry = []
        for l in todo:
            g = gen[l["id"]]
            hyp = " ".join(s.text for s in wm.transcribe(load16k(g["wav"]), language="en", beam_size=5)[0]).strip()
            w = wer(l["text"], hyp)
            results[l["id"]] = {**l, "wav": g["wav"], "sec": g["sec"], "wer": round(w, 3), "hyp": hyp, "attempt": attempt}
            print(f"  {l['id']} {l['speaker']:<14} WER {w:.3f} {g['sec']:.2f}s {'OK' if w <= WER_MAX else 'RETRY'}")
            if w > WER_MAX:
                retry.append(l)
        todo = retry
    if todo:
        raise SystemExit(f"AUDIO FAIL: WER > {WER_MAX} after {RETRIES} retries: {[l['id'] for l in todo]}")
    for r in results.values():
        if not r.get("cached") or "lipsync" not in r:
            r["lipsync"] = visemes_for(r["wav"], r["text"])
    words = sum(len(r["text"].split()) for r in results.values())
    secs = sum(r["sec"] for r in results.values())
    wpm = round(60 * words / max(secs, 1e-6), 1)
    need = max(WPM_MIN, story.get("pace_wpm", WPM_MIN) - 20)
    if not need <= wpm <= WPM_MAX:
        raise SystemExit(f"AUDIO FAIL: pace {wpm} WPM outside [{need}, {WPM_MAX}] (tune cast speed)")
    man = {"fps": 30, "wpm": wpm, "lines": [results[l["id"]] for l in lines]}
    (story_dir / "audio" / "audio_manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(f"AUDIO_OK {len(lines)} lines, total {secs:.1f}s, {wpm} WPM, "
          f"tiers {[r['lipsync']['tier'] for r in man['lines']]}")
    return man


if __name__ == "__main__":
    run(sys.argv[1])
