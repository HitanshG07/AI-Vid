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




def _probe_audio(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "stream=sample_rate,channels:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    st = j["streams"][0]
    return int(st["sample_rate"]), int(st["channels"]), float(j["format"]["duration"])


def trim_dead_pauses(mp3_path, max_pause_sec=0.25, threshold_db=-40, out_path=None):
    """Viral cadence: leading silence trimmed to < 0.1 s and every internal gap longer than max_pause_sec shortened
    to max_pause_sec. Voice speed, sample rate and channels are untouched (only silence is removed).
    Run BEFORE Whisper alignment (words.json timings change). Returns (out_path, seconds_removed)."""
    src = Path(mp3_path)
    sr, ch, dur = _probe_audio(src)
    out = Path(out_path) if out_path else src
    tmp = src.with_name(src.stem + "_trim_tmp" + src.suffix)
    filt = (f"silenceremove=start_periods=1:start_duration=0:start_threshold={threshold_db}dB:start_silence=0.05:"
            f"stop_periods=-1:stop_duration={max_pause_sec}:stop_silence={max_pause_sec}:"
            f"stop_threshold={threshold_db}dB")
    codec = ["-c:a", "libmp3lame", "-q:a", "2"] if out.suffix.lower() == ".mp3" else []
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", filt, "-ar", str(sr), "-ac", str(ch),
                    *codec, str(tmp)], check=True)
    tmp.replace(out)
    return out, round(dur - _probe_audio(out)[2], 3)


RANT_PITCH, RANT_SPEED = 1.36, 1.25     # kokoro_rant: +36 % pitch, 1.25x final speed


def rant_filter(sr):
    """asetrate already speeds the audio up by RANT_PITCH, so atempo = RANT_SPEED / RANT_PITCH (0.919) lands on a
    1.36x pitch at a 1.25x final speed (not 1.70x)."""
    return f"asetrate={round(sr * RANT_PITCH)},aresample={sr},atempo={RANT_SPEED / RANT_PITCH:.3f}"


def kokoro_rant(mp3_path):
    """Pitch/speed the Kokoro take in place into the $0 viral 'roblox rant' voice."""
    p = Path(mp3_path)
    sr, ch, _ = _probe_audio(p)
    tmp = p.with_name(p.stem + "_rant_tmp.mp3")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(p), "-af", rant_filter(sr), "-ar", str(sr),
                    "-ac", str(ch), "-c:a", "libmp3lame", "-q:a", "2", str(tmp)], check=True)
    tmp.replace(p)
    return p


SFX_DIR = ROOT / "assets" / "sfx"


def auto_layer_micro_sfx(shot_plan, sfx_dir=SFX_DIR, reveal_frames=(), fps=FPS, fast_cut_sec=1.5):
    """Plan subtle micro-SFX: a -18 dB whoosh (whoosh.wav, falls back to impact_whoosh.wav) on every fast cut (shot
    shorter than fast_cut_sec) and a -16 dB ding / chime_soft alternating on each reveal frame. Real files from
    assets/sfx only (never synthetic noise). Returns [{"file", "t", "gain_db"}]; mix with mix_micro_sfx()."""
    d = Path(sfx_dir)
    whoosh = next((d / n for n in ("whoosh.wav", "impact_whoosh.wav") if (d / n).exists()), None)
    reveal = [d / n for n in ("ding.wav", "chime_soft.wav") if (d / n).exists()]
    ev = []
    for s in shot_plan[1:]:                                          # the opening shot is not a cut
        if whoosh and (s["end"] - s["start"] + 1) / fps < fast_cut_sec:
            ev.append({"file": str(whoosh), "t": max(0.0, s["start"] / fps - 0.08), "gain_db": -18.0})
    for i, fr in enumerate(reveal_frames):
        if reveal:
            ev.append({"file": str(reveal[i % len(reveal)]), "t": fr / fps, "gain_db": -16.0})
    return sorted(ev, key=lambda e: e["t"])


def mix_micro_sfx(audio_in, events, out_path):
    """Layer the planned SFX under an existing mix (adelay + volume per event, amix without renormalising)."""
    if not events:
        shutil.copyfile(audio_in, out_path)
        return Path(out_path)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_in)]
    parts = []
    for i, e in enumerate(events, 1):
        cmd += ["-i", e["file"]]
        ms = int(e["t"] * 1000)
        parts.append(f"[{i}:a]adelay={ms}|{ms},volume={e['gain_db']}dB[s{i}]")
    mix = "".join(f"[s{i}]" for i in range(1, len(events) + 1))
    parts.append(f"[0:a]{mix}amix=inputs={len(events) + 1}:duration=first:normalize=0[out]")
    subprocess.run(cmd + ["-filter_complex", ";".join(parts), "-map", "[out]", str(out_path)], check=True)
    return Path(out_path)


def run_voice(episode_dir, voice="kokoro", caption_mode="default", trim_pauses=False):
    """voice='kokoro' ($0 local TTS, default) | 'kokoro_rant' (Kokoro + pitch 1.36x / speed 1.25x, re-aligned) |
    trim_pauses=True cuts every gap > 0.25 s before alignment (viral cadence)."""
    ep = assert_story_dir(episode_dir)
    audio = ep / "audio"
    audio.mkdir(exist_ok=True)
    _py(PIPE / "compile_story.py", "--story", ep / "story.yaml")       # narration.txt, segments, beats.json
    for f in ("narration.txt", "narration_segments.json", "story.yaml"):
        if (ep / f).exists():
            shutil.copyfile(ep / f, audio / f)
    extra = ["--caption-mode", caption_mode]
    _py(PIPE / "voice_subs.py", "--story-dir", audio, *extra)       # voice.mp3, words.json, subs.ass
    if voice == "kokoro_rant" or trim_pauses:                       # change the audio -> re-align the words
        if voice == "kokoro_rant":
            kokoro_rant(audio / "voice.mp3")
        if trim_pauses:
            trim_dead_pauses(audio / "voice.mp3")
        _py(PIPE / "voice_subs.py", "--story-dir", audio, "--align-only", *extra)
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
