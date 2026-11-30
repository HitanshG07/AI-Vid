"""Run V7 QA gate, contact sheet, flicker check, and final 24 fps Eevee Next export for Episode 014."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parents[1] / "blender_v7"))
from engine import render_helpers as rh

BLEND = EP / "scene.blend"
QA = EP / "qa_stills"
AUDIO = EP / "audio"
OUT = EP / "output"

edit = json.loads((AUDIO / "cuts.json").read_text(encoding="utf-8"))


def make_mix(cuts, duration):
    """Dry upbeat corporate-office comedy bed + 0.35s total silence before Line 15 + deadpan sting."""
    rate = 24000
    voice, _ = sf.read(AUDIO / "voice.mp3", dtype="float32")
    if voice.ndim > 1:
        voice = voice.mean(axis=1)
    t = np.arange(round(duration * rate)) / rate
    tau = 2 * np.pi

    # Light, dry upbeat corporate plucky bass + marimba-like office groove (zero noise/hiss)
    bpm = 116.0
    beat_pos = (t * bpm / 60.0) % 4.0
    # Warm dry plucked bass notes (C3 -> G2 -> A2 -> F2)
    bass_freqs = np.select(
        [beat_pos < 1.0, beat_pos < 2.0, beat_pos < 3.0],
        [130.81, 98.00, 110.00],
        default=87.31,
    )
    sub_pos = (t * bpm / 60.0) % 0.5
    pluck_env = np.exp(-9.0 * sub_pos) * np.minimum(1.0, sub_pos * 120.0)
    bass = 0.045 * np.sin(tau * bass_freqs * t) * pluck_env

    # Light clean Rhodes/marimba chord shimmer on off-beats
    chord_env = np.exp(-6.5 * ((t * bpm / 60.0 + 0.5) % 1.0))
    chords = 0.018 * (np.sin(tau * 523.25 * t) + 0.7 * np.sin(tau * 659.25 * t)) * chord_env

    fade = np.minimum(1.0, t * 4.0) * np.minimum(1.0, np.maximum(0.0, (duration - t) * 4.0))
    bed = (bass + chords) * fade

    # Cut music to TOTAL SILENCE during the 0.40s beat right before Line 15 ("I'm just delivering the pizza.")
    silence_start = cuts[14]["speech_end"]
    # Smooth 15ms ramp into total 0.0 silence, stay silent through Line 15 delivery
    ramp = np.clip((silence_start - t) / 0.015, 0.0, 1.0)
    bed = bed * np.where(t < silence_start - 0.015, 1.0, ramp)

    mix = bed.copy()
    mix[:min(len(voice), len(t))] += 0.90 * voice[:len(t)]

    # Crisp comedic deadpan sting right after "pizza."
    sting_at = cuts[15]["speech_end"] + 0.04
    ix = round(sting_at * rate)
    sting_len = min(round(0.42 * rate), len(t) - ix)
    if sting_len > 0:
        dt = np.arange(sting_len) / rate
        # Dry rimshot + low deadpan pizzicato drop
        sting = (
            0.28 * np.sin(tau * (196.0 * dt - 45.0 * dt ** 2)) * np.exp(-9.0 * dt)
            + 0.16 * np.sin(tau * 392.0 * dt) * np.exp(-18.0 * dt)
        ) * np.minimum(1.0, dt * 200.0)
        mix[ix:ix + sting_len] += sting

    path = AUDIO / "mix.wav"
    sf.write(path, np.clip(mix, -0.98, 0.98), rate)
    return path


def check_flicker(frames_dir):
    from PIL import Image
    plan = json.loads((QA / "shot_plan.json").read_text(encoding="utf-8"))
    shot = next(s for s in plan if s["camera"].startswith("03_"))
    first = (shot["start"] + shot["end"]) // 2
    # Sample static office wall region away from Marcus's head/mouth
    region = (40, 80, 180, 320)
    crops = []
    for fr in range(first, first + 5):
        with Image.open(frames_dir / f"f{fr:05d}.png") as png:
            crops.append(np.asarray(png.crop(region), dtype=np.int16))
    delta = np.abs(np.diff(crops, axis=0))
    results = {
        "shot": 3,
        "frames": [first, first + 4],
        "region_xyxy": region,
        "mean_rgb_delta_8bit": float(delta.mean()),
        "p99_rgb_delta_8bit": float(np.percentile(delta, 99)),
    }
    (QA / "flicker_check.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("FLICKER_CHECK", results, flush=True)
    return results


def run_final():
    OUT.mkdir(parents=True, exist_ok=True)
    gate = QA / "qa_gate.json"
    if not gate.exists() or json.loads(gate.read_text(encoding="utf-8"))["count"] != 0:
        res = rh.run_gate(BLEND, QA)
        if res["count"] != 0:
            raise RuntimeError(f"QA gate failed: {res}")
    if not (QA / "contact_sheet.png").is_file():
        raise RuntimeError("Run shot QA before final export")

    duration = edit["duration_sec"]
    mix = make_mix(edit["cuts"], duration)
    frames = OUT / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    rh._blender(BLEND, mode="anim", out=str(frames), pct=100, samples=32)
    check_flicker(frames)

    final = OUT / "final_014.pending.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-framerate", "24", "-start_number", "0",
        "-i", str(frames / "f%05d.png"), "-i", str(mix),
        "-frames:v", str(edit["end_frame"] + 1),
        "-vf", "ass=subs.ass",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", "-threads", "4",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        str(final),
    ], cwd=AUDIO, check=True)

    info = rh.probe(final)
    assert (info["w"], info["h"], info["fps"]) == (1080, 1920, 24), info
    assert abs(info["dur"] - duration) < 0.1, info
    assert abs(info["audio_dur"] - duration) < 0.15, info
    assert rh.mean_luma(final) > 8, info
    final.replace(OUT / "final_014.mp4")
    print("FINAL_OK", info, flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "gate":
        print(rh.run_gate(BLEND, QA))
    elif cmd == "qa":
        print(rh.render_qa_stills(BLEND, None, QA))
    elif cmd == "final":
        run_final()
    else:
        raise ValueError(f"Unknown command: {cmd}")
