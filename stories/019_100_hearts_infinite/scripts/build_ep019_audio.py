"""Episode 019 hybrid audio builder: Kokoro Female (Sienna) + Fish Audio Male (Noah) manual drop.

Usage:
  python stories/019_100_hearts_infinite/scripts/build_ep019_audio.py --prepare
      Generates Sienna's Kokoro Female (af_bella @ 1.00x) dialogue WAVs and writes
      chunk1.txt, chunk2.txt, chunk3.txt into stories/019_100_hearts_infinite/audio/fish_inbox/.

  python stories/019_100_hearts_infinite/scripts/build_ep019_audio.py --stitch
      Reads fish_inbox/chunk1.mp3..chunk3.mp3 (at 1.00x natural speed, NO atempo),
      gently trims dead pauses <= 0.22 s (-42dB), prepends 0.28 s clean digital silence,
      interleaves Sienna's dialogue lines, writes audio/voice.mp3, audio/speakers.json,
      and runs Whisper alignment + script-lock -> audio/words.json.
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EP_DIR = ROOT / "stories" / "019_100_hearts_infinite"
AUDIO_DIR = EP_DIR / "audio"
INBOX_DIR = AUDIO_DIR / "fish_inbox"
KOKORO_DIR = AUDIO_DIR / "kokoro_lines"

NARRATION_CHUNKS = {
    "chunk1.txt": (
        "In this world, everyone is born with one hundred hearts over their head. "
        "Give one away, and you never get it back. "
        "By sixteen, I only had ONE heart left. Meanwhile, Sienna still had all one hundred."
    ),
    "chunk2.txt": (
        "She didn't know I gave ninety-nine of mine away to people who needed them more. "
        "Then after school on the rooftop, her counter cracked straight to zero. "
        "Hoarding all one hundred was actually a curse."
    ),
    "chunk3.txt": (
        "Without thinking, I gave her my very last heart. My counter hit zero... "
        "and exploded into INFINITY. Because only someone willing to give their last heart unlocks endless love."
    ),
}

SIENNA_LINES = [
    ("sienna_01", "Imagine being so weak you're down to ONE heart. I'm keeping all mine forever!", 1.00),
    ("sienna_02", "Wait—my hearts—NO! Somebody help!", 1.06),
]

SILENCE_AF = (
    "silenceremove=start_periods=1:start_duration=0:start_threshold=-42dB:start_silence=0.04:"
    "stop_periods=-1:stop_duration=0.22:stop_threshold=-42dB:stop_silence=0.18"
)
LEAD_IN_SEC = 0.28
GAP_SEC = 0.18
TAIL_SEC = 0.35


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def make_silence(path: Path, secs: float) -> Path:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
         "-t", f"{secs:.3f}", "-c:a", "pcm_s16le", str(path)],
        check=True,
    )
    return path


def normalize_clip(src: Path, dst: Path, trim: bool = True) -> float:
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
    if trim:
        cmd += ["-af", SILENCE_AF]
    cmd += ["-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(dst)]
    subprocess.run(cmd, check=True)
    return probe_duration(dst)


def generate_kokoro_lines():
    KOKORO_DIR.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / ".kokoro_deps"))
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    pipe = KPipeline(lang_code="a")
    results = []
    for name, text, spd in SIENNA_LINES:
        chunks = [
            (a.detach().cpu().numpy() if hasattr(a, "detach") else np.asarray(a)).astype(np.float32).reshape(-1)
            for _, _, a in pipe(text, voice="af_bella", speed=spd)
        ]
        raw_wav = KOKORO_DIR / f"{name}_raw.wav"
        clean_wav = KOKORO_DIR / f"{name}.wav"
        sf.write(str(raw_wav), np.concatenate(chunks), 24000)
        dur = normalize_clip(raw_wav, clean_wav, trim=True)
        raw_wav.unlink(missing_ok=True)
        results.append((name, clean_wav, dur))
        print(f"Kokoro {name}: {dur:.3f} s -> {clean_wav}")
    return results


def prepare():
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    for fname, text in NARRATION_CHUNKS.items():
        p = INBOX_DIR / fname
        p.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {p}")
    generate_kokoro_lines()
    print("\nREADY FOR FISH AUDIO MP3s:")
    print(f"Drop chunk1.mp3, chunk2.mp3, chunk3.mp3 (Fish Audio 5355e61fa47849b4bac5a3417837eb58 @ 1.00x) into:\n  {INBOX_DIR}")


def setup_cuda_dlls():
    if sys.platform == "win32":
        import importlib.util
        for pkg in ("nvidia.cublas", "nvidia.cudnn"):
            spec = importlib.util.find_spec(pkg)
            if spec and spec.submodule_search_locations:
                b = os.path.join(list(spec.submodule_search_locations)[0], "bin")
                if os.path.isdir(b):
                    os.add_dll_directory(b)
                    if b not in os.environ.get("PATH", ""):
                        os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")


def script_lock(words, script_text):
    toks = script_text.replace('"', "").split()
    norm = lambda s: re.sub(r"\W+", "", s).lower()
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
        None, [norm(w["word"]) for w in words], [norm(x) for x in toks]
    ).get_opcodes():
        ws, ts = words[i1:i2], toks[j1:j2]
        if tag == "equal":
            out += [{"word": x, "start": round(w["start"], 3), "end": round(w["end"], 3)} for x, w in zip(ts, ws)]
        elif ts:
            t0 = ws[0]["start"] if ws else (out[-1]["end"] if out else 0.0)
            t1 = ws[-1]["end"] if ws else (words[i1]["start"] if i1 < len(words) else t0 + 0.28 * len(ts))
            step = max(t1 - t0, 0.05 * len(ts)) / len(ts)
            out += [{"word": x, "start": round(t0 + k * step, 3), "end": round(t0 + (k + 1) * step, 3)} for k, x in enumerate(ts)]
    return out


def align_words(voice_mp3: Path, full_script: str) -> list:
    setup_cuda_dlls()
    from faster_whisper import WhisperModel

    def run(device, ctype):
        segs, _ = WhisperModel("small.en", device=device, compute_type=ctype).transcribe(
            str(voice_mp3), word_timestamps=True, condition_on_previous_text=False
        )
        return [{"word": w.word.strip(), "start": w.start, "end": w.end} for s in segs for w in (s.words or [])]

    try:
        raw = run("cuda", "float16")
    except Exception as e:
        print("CUDA whisper fallback to CPU:", e)
        raw = run("cpu", "int8")
    return script_lock(raw, full_script)


def split_combined_chunk12(combined: Path, out1: Path, out2: Path, split_sec: float = 9.06):
    """Split chunk1,2.mp3 cleanly in the silent gap between '100.' (8.88s) and 'She' (9.22s)."""
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(combined), "-t", f"{split_sec:.3f}",
         "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(out1)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(combined), "-ss", f"{split_sec:.3f}",
         "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(out2)],
        check=True,
    )


def stitch():
    combined = INBOX_DIR / "chunk1,2.mp3"
    has_12 = (INBOX_DIR / "chunk1.mp3").exists() and (INBOX_DIR / "chunk2.mp3").exists()
    if not (INBOX_DIR / "chunk3.mp3").exists() or (not has_12 and not combined.exists()):
        raise FileNotFoundError(f"Missing Fish Audio files in {INBOX_DIR} (need chunk1.mp3+chunk2.mp3 or chunk1,2.mp3, plus chunk3.mp3)")
    for name, _, _ in SIENNA_LINES:
        if not (KOKORO_DIR / f"{name}.wav").exists():
            generate_kokoro_lines()
            break

    tmp = AUDIO_DIR / "_stitch_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    lead = make_silence(tmp / "lead.wav", LEAD_IN_SEC)
    gap = make_silence(tmp / "gap.wav", GAP_SEC)
    tail = make_silence(tmp / "tail.wav", TAIL_SEC)

    c1 = tmp / "c1.wav"
    c2 = tmp / "c2.wav"
    c3 = tmp / "c3.wav"
    if has_12:
        d_c1 = normalize_clip(INBOX_DIR / "chunk1.mp3", c1, trim=True)
        d_c2 = normalize_clip(INBOX_DIR / "chunk2.mp3", c2, trim=True)
    else:
        raw1, raw2 = tmp / "raw1.wav", tmp / "raw2.wav"
        split_combined_chunk12(combined, raw1, raw2, split_sec=9.06)
        d_c1 = normalize_clip(raw1, c1, trim=True)
        d_c2 = normalize_clip(raw2, c2, trim=True)
    d_s1 = probe_duration(KOKORO_DIR / "sienna_01.wav")
    d_s2 = probe_duration(KOKORO_DIR / "sienna_02.wav")
    d_c3 = normalize_clip(INBOX_DIR / "chunk3.mp3", c3, trim=True)

    sequence = [
        ("lead", lead, LEAD_IN_SEC),
        ("chunk1", c1, d_c1),
        ("gap1", gap, GAP_SEC),
        ("sienna_01", KOKORO_DIR / "sienna_01.wav", d_s1),
        ("gap2", gap, GAP_SEC),
        ("chunk2", c2, d_c2),
        ("gap3", gap, GAP_SEC),
        ("sienna_02", KOKORO_DIR / "sienna_02.wav", d_s2),
        ("gap4", gap, GAP_SEC),
        ("chunk3", c3, d_c3),
        ("tail", tail, TAIL_SEC),
    ]

    t = 0.0
    timeline = {}
    speakers = []
    for label, _, dur in sequence:
        t0, t1 = round(t, 3), round(t + dur, 3)
        timeline[label] = (t0, t1, round(dur, 3))
        if label.startswith("sienna_"):
            speakers.append({"speaker": "Sienna", "start": t0, "end": t1})
        t += dur

    concat_txt = tmp / "concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for _, p, _ in sequence),
        encoding="utf-8",
    )
    voice_mp3 = AUDIO_DIR / "voice.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
         "-c:a", "libmp3lame", "-q:a", "2", str(voice_mp3)],
        check=True,
    )

    speakers_path = AUDIO_DIR / "speakers.json"
    speakers_path.write_text(json.dumps(speakers, indent=2), encoding="utf-8")

    full_script = " ".join([
        NARRATION_CHUNKS["chunk1.txt"],
        SIENNA_LINES[0][1],
        NARRATION_CHUNKS["chunk2.txt"],
        SIENNA_LINES[1][1],
        NARRATION_CHUNKS["chunk3.txt"],
    ])
    words = align_words(voice_mp3, full_script)
    if words:
        words[0]["start"] = max(LEAD_IN_SEC, words[0]["start"])
        for i, x in enumerate(words):
            if x["end"] - x["start"] < 0.10:
                nxt = words[i + 1]["start"] if i + 1 < len(words) else x["start"] + 0.3
                prev = words[i - 1]["end"] if i > 0 else LEAD_IN_SEC
                x["start"] = round(max(prev, x["start"] - 0.15), 3)
                x["end"] = round(min(nxt - 0.02, max(x["start"] + 0.16, x["end"])), 3)
    words_path = AUDIO_DIR / "words.json"
    words_path.write_text(json.dumps(words, indent=1), encoding="utf-8")

    total_dur = probe_duration(voice_mp3)
    print(f"\nStitched voice.mp3: {total_dur:.3f} s (first word @ {words[0]['start']:.3f} s)")
    for k, v in timeline.items():
        print(f"  {k:10s}: {v[0]:6.3f} -> {v[1]:6.3f} s ({v[2]:.3f} s)")
    print("Speakers:", speakers)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--stitch", action="store_true")
    args = ap.parse_args()
    if args.prepare:
        prepare()
    elif args.stitch:
        stitch()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
