"""Voice for a V7 episode via the existing pipeline (run with normal Python, NOT inside Blender).

    run_voice(episode_dir)  story.yaml -> compile_story -> voice_subs (Kokoro 0.98x, 0.25 s beat
                            pauses, Whisper words.json, subs.ass) into audio/ -> --sync-words -> audio/cuts.json
    cut_frames(episode_dir) beat start frames at 24 fps (frame = round(seconds * 24))
    run_voice also writes audio/mouth.json (lipsync_dsp) for rig_helpers.apply_lipsync
Speed and beat pause come from config.yaml (voice.kokoro_speed, voice.beat_pause_sec).
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import FPS, ROOT, assert_story_dir, sec_to_frame

PIPE = ROOT / "pipeline"


def _py(*args):
    subprocess.run([sys.executable, *map(str, args)], check=True, cwd=ROOT)


def split_for_fish(text, parts=2):
    """Split narration at the sentence boundary nearest each 1/parts mark (Fish Audio's free tier takes short
    inputs). Returns the chunks; joined back they equal the original text."""
    import re
    sents = re.findall(r"[^.!?]+[.!?]+[\"')\]]*\s*|[^.!?]+$", text.strip())
    total = sum(len(x) for x in sents)
    chunks, cur, acc, k = [], "", 0, 1
    for snt in sents:
        if cur and k < parts and acc + len(snt) / 2 > total * k / parts:
            chunks.append(cur.strip())
            cur, k = "", k + 1
        cur += snt
        acc += len(snt)
    chunks.append(cur.strip())
    return chunks


def stitch_fish(episode_dir):
    """audio/fish_inbox/*.mp3 (sorted by name) -> audio/voice.mp3 (ffmpeg concat, re-encoded 44.1 kHz mono)."""
    ep = Path(episode_dir)
    inbox = ep / "audio" / "fish_inbox"
    mp3s = sorted(inbox.glob("*.mp3"))
    if len(mp3s) < 2:
        raise FileNotFoundError(f"put the Fish Audio takes (chunk1.mp3, chunk2.mp3) in {inbox}")
    lst = inbox / "_concat.txt"
    lst.write_text("".join(f"file '{m.as_posix()}'\n" for m in mp3s), encoding="utf-8")
    out = ep / "audio" / "voice.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-q:a", "2", str(out)], check=True)
    lst.unlink()
    return out


def run_voice(episode_dir, voice="kokoro", caption_mode="default"):
    """voice='kokoro' ($0 local TTS, default) | 'fish_manual' (first call writes audio/fish_inbox/chunk1.txt +
    chunk2.txt to paste into Fish Audio; once chunk1.mp3 + chunk2.mp3 are dropped there, stitch + Whisper-align)."""
    ep = assert_story_dir(episode_dir)
    audio = ep / "audio"
    audio.mkdir(exist_ok=True)
    _py(PIPE / "compile_story.py", "--story", ep / "story.yaml")       # narration.txt, segments, beats.json
    for f in ("narration.txt", "narration_segments.json", "story.yaml"):
        if (ep / f).exists():
            shutil.copyfile(ep / f, audio / f)
    extra = ["--caption-mode", caption_mode]
    if voice == "fish_manual":
        inbox = audio / "fish_inbox"
        inbox.mkdir(exist_ok=True)
        if len(list(inbox.glob("*.mp3"))) < 2:
            for i, c in enumerate(split_for_fish((audio / "narration.txt").read_text(encoding="utf-8")), 1):
                (inbox / f"chunk{i}.txt").write_text(c, encoding="utf-8")
            return {"waiting_for": str(inbox), "chunks": sorted(p.name for p in inbox.glob("chunk*.txt"))}
        stitch_fish(ep)
        _py(PIPE / "voice_subs.py", "--story-dir", audio, "--align-only", *extra)
    else:
        _py(PIPE / "voice_subs.py", "--story-dir", audio, *extra)       # voice.mp3, words.json, subs.ass
    shutil.copyfile(audio / "words.json", ep / "words.json")
    _py(PIPE / "compile_story.py", "--story", ep / "story.yaml", "--sync-words")
    if (ep / "beats.json").exists():
        shutil.copyfile(ep / "beats.json", audio / "beats.json")
    from .lipsync_dsp import write_mouth_json
    write_mouth_json(ep, FPS)                                            # audio/mouth.json for lip-sync
    return write_cuts(ep)


def cut_frames(episode_dir):
    """[{beat, t0, frame}] from beats.json (word-synced) or, failing that, sentence starts in words.json."""
    ep = Path(episode_dir)
    beats_p = ep / "beats.json"
    if beats_p.exists():
        beats = json.loads(beats_p.read_text(encoding="utf-8"))["beats"]
        out = []
        for i, b in enumerate(beats):
            t0 = float(b.get("t0", b.get("start", 0.0)))
            out.append({"beat": i + 1, "t0": t0, "frame": sec_to_frame(t0)})
        return out
    words = json.loads((ep / "audio" / "words.json").read_text(encoding="utf-8"))
    starts = [w["start"] for i, w in enumerate(words) if i == 0 or words[i - 1]["word"].rstrip()[-1:] in ".!?"]
    return [{"beat": i + 1, "t0": t, "frame": sec_to_frame(t)} for i, t in enumerate(starts)]


def write_cuts(episode_dir):
    ep = Path(episode_dir)
    cuts = cut_frames(ep)
    words = json.loads((ep / "audio" / "words.json").read_text(encoding="utf-8"))
    dur = words[-1]["end"] if words else 0.0
    data = {"fps": FPS, "duration_sec": dur, "end_frame": sec_to_frame(dur), "cuts": cuts}
    (ep / "audio" / "cuts.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    return data
