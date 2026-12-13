"""Synthetic Stage 3 fixtures: 1 GOOD control (must pass) + 4 FAIL cases (must each be rejected for the right reason).
    python pipeline/stage3_pixel_audio_qa.py --fixtures      (writes qa_fixtures/fixtures_report.json)

All share one generator: textured set, a drawn character face, mouth opening with a speech-like audio envelope,
1 px/frame camera drift, -14 LUFS audio. Each FAIL changes exactly one thing.
"""
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "pipeline" / "qa_fixtures"
FPS, W, H, SEC = 30, 540, 960, 10.0
N = int(FPS * SEC)
FACE = [0.30, 0.22, 0.70, 0.44]          # NDC face box
MOUTH = [0.40, 0.35, 0.60, 0.42]


def speech_env():
    t = np.arange(N) / FPS
    env = np.clip(np.sin(2 * np.pi * 3.7 * t) * 0.5 + 0.5 + 0.25 * np.sin(2 * np.pi * 1.3 * t), 0, 1)
    env[(t % 3.0 > 1.4) & (t % 3.0 < 1.6)] *= 0.25                  # a short breath, still above silence floor
    return 0.35 + 0.65 * env                             # real speech never drops to digital zero between syllables


def background(rng):
    base = cv2.GaussianBlur(rng.random((H + 40, W + 40, 3)).astype(np.float32), (0, 0), 6)
    base = (base - base.min()) / (base.max() - base.min())
    img = (base * np.array([90, 120, 150]) + np.array([60, 70, 80])).astype(np.uint8)
    for y in range(0, H + 40, 48):                       # wall tiles
        cv2.line(img, (0, y), (W + 40, y), (50, 55, 60), 1)
    for x in range(0, W + 40, 64):
        cv2.line(img, (x, 0), (x, H + 40), (50, 55, 60), 1)
    for k in range(14):                                  # posters / lockers / windows
        x, y = rng.integers(0, W), rng.integers(0, H)
        cv2.rectangle(img, (int(x), int(y)), (int(x + rng.integers(30, 90)), int(y + rng.integers(40, 120))),
                      tuple(int(c) for c in rng.integers(30, 230, 3)), -1)
        cv2.rectangle(img, (int(x), int(y)), (int(x + 40), int(y + 60)), (20, 20, 20), 2)
        for j in range(4):                               # poster text lines
            cv2.line(img, (int(x + 6), int(y + 12 + j * 10)), (int(x + 34), int(y + 12 + j * 10)), (240, 240, 240), 2)
    return img


def draw_face(img, open_amt, features=True):
    u0, v0, u1, v1 = FACE
    x0, y0, x1, y1 = int(u0 * W), int(v0 * H), int(u1 * W), int(v1 * H)
    cv2.rectangle(img, (x0, y0), (x1, y1), (120, 170, 230), -1)                       # skin (BGR)
    cv2.rectangle(img, (x0, y0), (x1, y1), (60, 90, 140), 3)
    if not features:
        return
    for ex in (0.40, 0.60):
        cx, cy = int(ex * W), int(0.29 * H)
        cv2.ellipse(img, (cx, cy), (11, 16), 0, 0, 360, (25, 20, 20), -1)
        cv2.circle(img, (cx - 3, cy - 5), 4, (255, 255, 255), -1)
        cv2.line(img, (cx - 16, cy - 30), (cx + 16, cy - 30), (25, 20, 20), 5)
    cv2.line(img, (x0, y0 + 14), (x1, y0 + 14), (40, 50, 70), 4)                   # hairline
    cv2.line(img, (int(0.5 * W), int(0.31 * H)), (int(0.49 * W), int(0.345 * H)), (70, 110, 170), 3)   # nose
    for cx in (0.37, 0.63):                                                          # cheeks
        cv2.circle(img, (int(cx * W), int(0.35 * H)), 9, (130, 140, 235), -1)
    mx, my = int(0.50 * W), int(0.385 * H)
    hh = int(3 + 22 * open_amt)
    cv2.ellipse(img, (mx, my), (40, hh), 0, 0, 360, (40, 25, 80), -1)
    cv2.ellipse(img, (mx, my), (40, hh), 0, 0, 360, (25, 20, 20), 3)


def make(name, face_features=True, frozen_mouth=False, blank=False, tp_target=-1.5):
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    bg = background(rng)
    env = speech_env()
    frames_dir = OUT / f"{name}_frames"; frames_dir.mkdir(exist_ok=True)
    for i in range(N):
        if blank:
            img = np.full((H, W, 3), (178, 182, 186), np.uint8)
        else:
            img = bg[20:20 + H, 20 + (i % 20):20 + (i % 20) + W].copy()
            draw_face(img, 0.0 if frozen_mouth else env[i], face_features)
        cv2.imwrite(str(frames_dir / f"f{i:04d}.png"), img)
    sr = 48000
    t = np.arange(int(sr * SEC)) / sr
    e = np.interp(t, np.arange(N) / FPS, env)
    voice = (np.sin(2 * np.pi * 180 * t) + 0.5 * np.sin(2 * np.pi * 360 * t) + 0.25 * np.sin(2 * np.pi * 720 * t)) * e
    bed = 0.18 * np.sin(2 * np.pi * 110 * t) * (1 + 0.2 * np.sin(2 * np.pi * 0.5 * t))                             # music bed keeps silences short
    x = voice + bed
    wav = OUT / f"{name}.wav"
    raw = OUT / f"{name}_raw.wav"
    import soundfile as sf
    sf.write(raw, (x / np.abs(x).max() * 0.5).astype(np.float32), sr)
    if tp_target > -1.0:                                                 # clipping fixture: master peaking at tp_target
        y, _ = sf.read(raw)
        sf.write(wav, (y / np.abs(y).max() * 10 ** (tp_target / 20)).astype(np.float32), sr)
    else:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", "loudnorm=I=-14:TP=-2.0:LRA=7",
                        "-ar", "48000", str(wav)], check=True)
    mp4 = OUT / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", str(frames_dir / "f%04d.png"), "-i", str(wav),
                    "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", str(mp4)],
                   check=True)
    for p in frames_dir.glob("*.png"):
        p.unlink()
    frames_dir.rmdir(); raw.unlink()
    return mp4


def run_fixtures():
    from stage3_pixel_audio_qa import check_video
    compiled = {"fps": FPS, "shots": [{"index": 1, "type": "close_up", "start": 0, "end": N - 1, "frames": N,
                                       "lip_sync_character_id": "A", "audio": {"sec": SEC}}]}
    rois = {"1": {"face": FACE, "mouth": MOUTH, "indoor": True, "lead": "A"}}
    cases = {
        "GOOD_CONTROL": (dict(), None),
        "FAIL_INVISIBLE_FACE": (dict(face_features=False), "invisible face"),
        "FAIL_BLANK_WALL": (dict(blank=True), "blank wall"),
        "FAIL_FROZEN_MOUTH": (dict(frozen_mouth=True), "mouth/audio correlation"),
        "FAIL_AUDIO_CLIPPING": (dict(tp_target=-0.2), "true peak"),
    }
    report, ok = {}, True
    for name, (kw, expect) in cases.items():
        mp4 = make(name, **kw)
        rep = check_video(mp4, compiled, rois, checks=("pixel", "audio"))
        fails = rep["fails"]
        if expect is None:
            verdict = "PASS" if not fails else "WRONG (control rejected)"
            ok &= not fails
        else:
            hit = any(expect in f for f in fails)
            verdict = "CAUGHT" if hit else "MISSED"
            ok &= hit
        report[name] = {"verdict": verdict, "fails": fails, "loudness": rep.get("loudness"),
                        "metrics": rep["shots"][0] if rep["shots"] else None}
        print(f"{name:<22} {verdict:<8} {fails}")
    (OUT / "fixtures_report.json").write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
    caught = sum(1 for k, v in report.items() if k.startswith("FAIL") and v["verdict"] == "CAUGHT")
    print(f"FIXTURES {caught}/4 caught, control {'PASS' if report['GOOD_CONTROL']['verdict'] == 'PASS' else 'FAIL'}")
    return ok
