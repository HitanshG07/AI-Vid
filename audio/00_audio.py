"""Stage: dialogue audio for a story (run in venvs/audio_cpu).
    python audio/00_audio.py stories/<dir>

1. Every shot with a speaker+line becomes a TTS line (voice/style from story.cast, emotion -> instruct).
2. venvs/qwen3_tts runs audio/worker_qwen3.py once (one-shot process, VRAM released on exit).
3. Whisper small.en int8 audits each line; WER > 0.12 regenerates that line (max 3 retries) else fails closed.
4. Rhubarb 3-tier lip-sync per line.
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
            style = cast.get("style", "")
            instr = " ".join(x for x in (style, EMOTION_INSTRUCT[s.get("emotion", "neutral")]) if x)
            out.append({"id": f"s{i:02d}", "shot": i, "speaker": s["speaker"], "voice": cast["voice"], "text": s["line"],
                        "instruct": instr})
    return out


def tts(lines, out_dir, tag):
    job = out_dir / f"job_{tag}.json"
    job.write_text(json.dumps({"out_dir": str(out_dir), "lines": [
        {"id": l["id"], "text": l["text"], "speaker": l["voice"], "instruct": l["instruct"]} for l in lines]}), encoding="utf-8")
    subprocess.run([str(QWEN_PY), str(HERE / "worker_qwen3.py"), str(job)], check=True)
    man = json.loads((out_dir / "tts_manifest.json").read_text(encoding="utf-8"))
    return {l["id"]: l for l in man["lines"]}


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
                cache[(r["text"], r["voice"], r["instruct"])] = r
    for l in lines:
        hit = cache.get((l["text"], l["voice"], l["instruct"]))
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
            dst = src.with_name(f"{l['id']}_{abs(hash((l['text'], l['voice']))) % 10**8}.wav")
            src.replace(dst); g["wav"] = str(dst)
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
    man = {"fps": 30, "lines": [results[l["id"]] for l in lines]}
    (story_dir / "audio" / "audio_manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    print(f"AUDIO_OK {len(lines)} lines, total {sum(r['sec'] for r in results.values()):.1f}s, "
          f"tiers {[r['lipsync']['tier'] for r in man['lines']]}")
    return man


if __name__ == "__main__":
    run(sys.argv[1])
