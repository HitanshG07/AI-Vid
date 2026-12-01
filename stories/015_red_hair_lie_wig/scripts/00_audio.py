"""Stage 2: Audio synthesis & alignment for Episode 015.

Supports:
  --voice fish_manual (default): Uses user-supplied Fish Audio MP3s in audio/:
      - audio/fish_part1.mp3 (roblox rant male)
      - audio/fish_maya.mp3  (roblox girl female)
      - audio/fish_part2.mp3 (roblox rant male)
    Trims silence per clip, inserts clean beat pauses + 0.35s pause before
    "until a gust of wind..." + 0.70s tail hold, normalizes to -16 LUFS,
    runs GPU Whisper alignment, punchy_2word ASS captions (MarginV=560),
    mouth.json & cuts.json.
  --voice kokoro: Fallback local multi-voice Kokoro synthesis.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EP = Path(__file__).resolve().parent.parent
ROOT = EP.parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "blender_v7"))
sys.path.insert(0, str(ROOT / ".kokoro_deps"))

import voice_subs as vs  # noqa: E402
from engine import FPS, assert_story_dir  # noqa: E402
from engine.audio_bridge import write_cuts  # noqa: E402
from engine.lipsync_dsp import write_mouth_json  # noqa: E402

FISH_CLIPS = [
    (
        "fish_part1.mp3",
        "Fish Audio 'roblox rant' male",
        "In this town, every lie turns your hair bright red—hers never changed once. "
        "Mine turned red every week pretending I wasn't broke just to buy Maya gifts. "
        "Everyone called her the most honest girl alive, with pure golden hair. "
        "On my birthday, I asked her: do you actually love me?",
    ),
    (
        "fish_maya.mp3",
        "Fish Audio 'roblox girl' female",
        "More than anything.",
    ),
    (
        "fish_part2.mp3",
        "Fish Audio 'roblox rant' male",
        "Her hair stayed completely golden. I felt like the luckiest guy in the world... "
        "until a gust of wind blew her blonde wig off, revealing bright red hair underneath! "
        "Her entire head was red—not a single honest word. I dropped the cupcake at her feet and said: "
        "I never want to see you again. And for the first time... my hair stayed completely brown.",
    ),
]

PHRASES = [
    # (speaker_label, kokoro_voice, speed, pause_after_sec, raw_text)
    ("Narrator", "am_michael", 1.00, 0.22,
     "In this town, every lie turns your hair *bright* *red*, hers *never* *changed* once."),
    ("Narrator", "am_michael", 1.00, 0.22,
     "Mine turned *red* every week pretending I wasn't broke just to buy Maya gifts."),
    ("Narrator", "am_michael", 1.00, 0.22,
     "Everyone called her the most honest girl alive, with pure *golden* hair."),
    ("Boy", "am_michael", 1.00, 0.20,
     "On my birthday, I asked her, do you actually love me?"),
    ("Maya", "af_bella", 0.96, 0.22,
     "More than anything."),
    ("Narrator", "am_michael", 1.00, 0.35,
     "Her hair stayed completely *golden*. I felt like the luckiest guy in the world."),
    ("Narrator", "am_michael", 1.00, 0.24,
     "Until a gust of wind blew her *blonde* *wig* off, revealing *bright* *red* *hair* underneath!"),
    ("Narrator", "am_michael", 0.95, 0.28,
     "Her entire head was *red*, not a single *honest* word. I dropped the cupcake at her feet and said..."),
    ("Boy", "am_michael", 0.92, 0.22,
     "I never want to see you again."),
    ("Narrator", "am_michael", 0.94, 0.70,
     "And for the first time... my hair stayed completely *brown*."),
]


def _strip_stars(s: str) -> str:
    return re.sub(r"\*([^*]+)\*", r"\1", s).strip()


def _trim_wav(src: Path, dst: Path):
    """Trim leading and trailing silence cleanly from one clip, normalized to -16 LUFS."""
    af = (
        "silenceremove=start_periods=1:start_silence=0.01:start_threshold=-42dB,"
        "areverse,"
        "silenceremove=start_periods=1:start_silence=0.01:start_threshold=-42dB,"
        "areverse,"
        "loudnorm=I=-16:TP=-1.5:LRA=8"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", af, "-ar", "44100", "-ac", "1", str(dst)],
        check=True,
    )


def _silence_wav(dst: Path, secs: float):
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
         "-t", f"{secs:.3f}", str(dst)],
        check=True,
    )


def _slice_wav(src: Path, dst: Path, ss: float = 0.0, to: float | None = None):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
    if ss > 0:
        cmd += ["-ss", f"{ss:.4f}"]
    if to is not None:
        cmd += ["-to", f"{to:.4f}"]
    cmd += ["-ar", "44100", "-ac", "1", str(dst)]
    subprocess.run(cmd, check=True)


def _probe_dur(path: Path) -> float:
    return float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip())


def _probe_lufs(path: Path) -> str:
    r = subprocess.run(
        ["ffmpeg", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    for line in reversed(r.stderr.splitlines()):
        if "I:" in line and "LUFS" in line:
            return line.strip()
    return "unknown"


def _ensure_until_pause(part2_trim: Path, tmp: Path, target_gap: float = 0.35) -> list[Path]:
    """Ensure a clean ~0.35s music/storytelling silence right before 'until a gust of wind...'."""
    part2_text = (
        "Her hair stayed completely golden. I felt like the luckiest guy in the world. "
        "Until a gust of wind blew her blonde wig off, revealing bright red hair underneath! "
        "Her entire head was red, not a single honest word. I dropped the cupcake at her feet and said "
        "I never want to see you again. And for the first time, my hair stayed completely brown."
    )
    words = vs.word_timestamps(part2_trim, part2_text)
    until_idx = next((i for i, w in enumerate(words) if "until" in w["word"].lower()), None)
    if until_idx is None or until_idx == 0:
        return [part2_trim]
    prev_end = float(words[until_idx - 1]["end"])
    until_start = float(words[until_idx]["start"])
    existing_gap = max(0.0, until_start - prev_end)
    add_gap = max(0.0, target_gap - existing_gap)
    if add_gap < 0.05:
        return [part2_trim]

    p2_a = tmp / "part2_a.wav"
    p2_sil = tmp / "part2_until_sil.wav"
    p2_b = tmp / "part2_b.wav"
    split_before = min(prev_end + 0.03, until_start - 0.01) if until_start > prev_end + 0.01 else prev_end
    split_after = max(split_before, until_start - 0.02)
    _slice_wav(part2_trim, p2_a, ss=0.0, to=split_before)
    _silence_wav(p2_sil, add_gap)
    _slice_wav(part2_trim, p2_b, ss=split_after, to=None)
    print(f"  Inserted +{add_gap:.2f}s pause before 'until' (total gap ~{existing_gap + add_gap:.2f}s)")
    return [p2_a, p2_sil, p2_b]


def _synth_kokoro_phrase(text: str, voice: str, speed: float, dst_wav: Path):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    pipe = KPipeline(lang_code="a")
    chunks = []
    for _, _, aud in pipe(text, voice=voice, speed=speed):
        arr = aud.detach().cpu().numpy() if hasattr(aud, "detach") else np.asarray(aud)
        chunks.append(arr.astype(np.float32).reshape(-1))
    sf.write(str(dst_wav), np.concatenate(chunks), 24000)


def _build_fish_manual(audio_dir: Path, tmp: Path) -> list[Path] | None:
    req = [c for c in FISH_CLIPS if c[0] != "fish_maya.mp3"]
    missing = [name for name, _, _ in req if not (audio_dir / name).exists()]
    if missing:
        print("\n" + "=" * 72)
        print("WAITING_FOR_FISH_AUDIO (--voice fish_manual)")
        print(f"Drop your Fish Audio MP3 files into exact folder:\n  {audio_dir}")
        for fname, voice_label, text in req:
            status = "FOUND" if (audio_dir / fname).exists() else "MISSING"
            print(f"  [{status}] {audio_dir / fname} ({voice_label})\n           Script: {text}\n")
        print("=" * 72)
        return None

    p1 = tmp / "trim_01_part1.wav"
    pm = tmp / "trim_02_maya.wav"
    p2 = tmp / "trim_03_part2.wav"
    _trim_wav(audio_dir / "fish_part1.mp3", p1)
    if (audio_dir / "fish_maya.mp3").exists():
        _trim_wav(audio_dir / "fish_maya.mp3", pm)
    else:
        raw_maya = tmp / "raw_02_maya_kokoro.wav"
        _synth_kokoro_phrase("More than anything.", "af_bella", 0.96, raw_maya)
        _trim_wav(raw_maya, pm)
        print("  Maya Phrase 5 synthesized via local Kokoro af_bella@0.96x")
    _trim_wav(audio_dir / "fish_part2.mp3", p2)
    print(f"  Trimmed clips: part1={_probe_dur(p1):.2f}s | maya={_probe_dur(pm):.2f}s | part2={_probe_dur(p2):.2f}s")

    sil_1 = tmp / "sil_before_maya.wav"
    sil_2 = tmp / "sil_after_maya.wav"
    sil_tail = tmp / "sil_tail.wav"
    _silence_wav(sil_1, 0.20)
    _silence_wav(sil_2, 0.22)
    _silence_wav(sil_tail, 0.70)

    part2_segs = _ensure_until_pause(p2, tmp, target_gap=0.35)
    return [p1, sil_1, pm, sil_2, *part2_segs, sil_tail]


def _build_kokoro(tmp: Path) -> list[Path]:
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    pipe = KPipeline(lang_code="a")
    clips = []
    for idx, (who, voice, speed, pause_after, raw_line) in enumerate(PHRASES, 1):
        text = _strip_stars(raw_line)
        chunks = []
        for _, _, aud in pipe(text, voice=voice, speed=speed):
            arr = aud.detach().cpu().numpy() if hasattr(aud, "detach") else np.asarray(aud)
            chunks.append(arr.astype(np.float32).reshape(-1))
        raw_wav = tmp / f"raw_{idx:02d}_{who}.wav"
        trim_wav = tmp / f"trim_{idx:02d}_{who}.wav"
        sf.write(str(raw_wav), np.concatenate(chunks), 24000)
        _trim_wav(raw_wav, trim_wav)
        clips.append(trim_wav)
        print(f"  Phrase {idx} [{who} | {voice}@{speed:.2f}x]: {text}")
        if pause_after > 0.01:
            sil = tmp / f"sil_{idx:02d}.wav"
            _silence_wav(sil, pause_after)
            clips.append(sil)
    return clips


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", choices=("fish_manual", "kokoro"), default="fish_manual")
    args = parser.parse_args()

    assert_story_dir(EP)
    audio_dir = EP / "audio"
    audio_dir.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        if args.voice == "fish_manual":
            clips = _build_fish_manual(audio_dir, tmp)
            if clips is None:
                return
        else:
            clips = _build_kokoro(tmp)

        lst = tmp / "concat.txt"
        lst.write_text("\n".join(f"file '{c.as_posix()}'" for c in clips), encoding="utf-8")
        stitched = tmp / "stitched.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), str(stitched)],
            check=True,
        )
        out_mp3 = audio_dir / "voice.mp3"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(stitched),
             "-af", "loudnorm=I=-16:TP=-1.5:LRA=9", "-ar", "44100", "-ac", "1",
             "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3)],
            check=True,
        )

    # Compile story.yaml and lock narration text (119 words)
    subprocess.run([sys.executable, str(ROOT / "pipeline" / "compile_story.py"), "--story", str(EP / "story.yaml")],
                   check=True, cwd=ROOT)
    plain_lines = [_strip_stars(p[4]) for p in PHRASES]
    full_text = " ".join(plain_lines)
    (EP / "narration.txt").write_text(full_text + "\n", encoding="utf-8")
    (audio_dir / "narration.txt").write_text(full_text + "\n", encoding="utf-8")

    # GPU Whisper alignment + 0% WER script lock
    raw_words = vs.word_timestamps(audio_dir / "voice.mp3", full_text)
    (audio_dir / "raw_transcript.txt").write_text(" ".join(w["word"] for w in raw_words), encoding="utf-8")
    words = vs.script_lock(raw_words, full_text)
    (audio_dir / "words.json").write_text(json.dumps(words, indent=1), encoding="utf-8")
    shutil.copyfile(audio_dir / "words.json", EP / "words.json")

    # punchy_2word ASS captions (MarginV=560) with starred gold keywords
    starred = {re.sub(r"\W+", "", t).lower()
               for _, _, _, _, raw in PHRASES
               for m in re.findall(r"\*([^*]+)\*", raw)
               for t in m.split()}
    mw, mc, mcs, _ = vs.CAPTION_MODES["punchy_2word"]
    ass_txt = vs.build_ass(words, "SafeCenterPop", mw, mc, "Arial Black", 96, 560, mcs, starred)
    (audio_dir / "subs.ass").write_text(ass_txt, encoding="utf-8")

    # Re-sync beats.json, mouth.json, cuts.json
    subprocess.run(
        [sys.executable, str(ROOT / "pipeline" / "compile_story.py"), "--story", str(EP / "story.yaml"), "--sync-words"],
        check=True, cwd=ROOT,
    )
    if (EP / "beats.json").exists():
        shutil.copyfile(EP / "beats.json", audio_dir / "beats.json")
    write_mouth_json(EP, FPS)
    cuts_data = write_cuts(EP)

    dur = _probe_dur(audio_dir / "voice.mp3")
    lufs = _probe_lufs(audio_dir / "voice.mp3")
    print(f"AUDIO_OK ({args.voice}): {len(words)} words | voice={dur:.2f}s | {lufs}")
    print("RAW_TRANSCRIPT:", (audio_dir / "raw_transcript.txt").read_text(encoding="utf-8"))
    print("CUTS:", json.dumps(cuts_data, indent=2))


if __name__ == "__main__":
    main()
