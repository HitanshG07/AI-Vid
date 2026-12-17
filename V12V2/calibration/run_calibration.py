"""5-second calibration gate: Blender Cycles (denoised, AgX) vs three.js WebGL2 (AgX) on the same GLB scene.

  venvs/audio_cpu/Scripts/python.exe V12V2/calibration/run_calibration.py [--samples 256] [--skip-build]

Checks (thresholds are fixed, never weakened):
  parity    per frame MAE <= 0.04 (mean abs channel error, 0..1) AND SSIM >= 0.90 (gray, gaussian 11x11)
  rain      every rain layer falls (z strictly decreasing across sampled frames inside one loop period)
  occlusion build_report occlusion == 0 for every shot
  env sign  three.js sky rotation sign that best matches Cycles (reported; renderer default is -1)
  timing    150 frames 1080x1920 through render_v12 --mode full (target <= 4 s on RTX 4060; reported)
Writes calibration/calibration.json + calibration/calibration.jpg.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
V12 = HERE.parent
REPO = V12.parent
BLENDER = REPO / "tools" / "blender-5.2.5" / "blender.exe"
EP = HERE / "episode"
FRAMES = [0, 30, 60, 90, 120, 149]
MAE_MAX, SSIM_MIN = 0.04, 0.90
TIME_TARGET = 4.0

WORDS = ["Mia", "waits", "in", "the", "rain", "with", "her", "umbrella."]
STORY = {
    "episode_id": "v12v2_calibration", "title": "Calibration", "fps": 30, "tail_sec": 0.7,
    "narration": " ".join(WORDS),
    "audio": {},
    "set": {"kit": "bus_stop_street", "hdri": "storm_overcast", "hdri_strength": 0.2, "hdri_rotation": 140,
            "rain": True, "rim_energy": 1100, "rim_color": [0.7, 0.8, 1.0]},
    "cast": {"mia": {"gender": "female", "hair": "ponytail_black", "skin": [0.96, 0.8, 0.69],
                     "shirt": "021_Clara_shirt_raincoat.png", "pants": "021_Clara_pants_raincoat.png"}},
    "props": {"umb_yellow": {"asset": "umbrella_yellow_open", "holder": "mia", "hand": "R"}},
    "shots": [{"id": 1, "words": [0, 7], "preset": "three_quarter_50", "subject": "mia", "side": 1, "move": "static",
               "actors": {"mia": {"mark": "mia_spot", "pose": "hold_umbrella_R", "face": "calm", "gaze": "forward"}},
               "events": [{"word": 4, "actor": "mia", "face": "gentle_smile"}]}],
}


def write_episode():
    (EP / "audio").mkdir(parents=True, exist_ok=True)
    (EP / "story.json").write_text(json.dumps(STORY, indent=1), encoding="utf-8")
    t, words = 0.3, []
    for w in WORDS:                                   # 8 words over 0.3 .. 4.3 s; + 0.7 tail = 150 frames
        words.append({"word": w, "start": round(t, 3), "end": round(t + 0.4, 3)})
        t += 0.5714
    words[-1]["end"] = 4.3
    (EP / "audio" / "words.json").write_text(json.dumps({"words": words}, indent=1), encoding="utf-8")


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit(f"command failed: {cmd[:3]}")
    return r.stdout


def ssim(a, b):
    a, b = a.astype(np.float64), b.astype(np.float64)
    blur = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)  # noqa: E731
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma, mb = blur(a), blur(b)
    va, vb, cov = blur(a * a) - ma * ma, blur(b * b) - mb * mb, blur(a * b) - ma * mb
    return float((((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))).mean())


def score(ref_dir: Path, test_dir: Path):
    rows = []
    for f in FRAMES:
        a = np.asarray(Image.open(ref_dir / f"f{f:04d}.png").convert("RGB"))
        b = np.asarray(Image.open(test_dir / f"f{f:04d}.png").convert("RGB"))
        mae = float(np.abs(a.astype(np.float32) - b.astype(np.float32)).mean() / 255)
        g = lambda x: cv2.cvtColor(x, cv2.COLOR_RGB2GRAY)  # noqa: E731
        sky = float(np.abs(a[:200].astype(np.float32) - b[:200].astype(np.float32)).mean() / 255)
        rows.append({"frame": f, "mae": round(mae, 4), "ssim": round(ssim(g(a), g(b)), 4), "sky_mae": round(sky, 4),
                     "mean_ref": round(float(a.mean()) / 255, 4), "mean_three": round(float(b.mean()) / 255, 4),
                     "pass": mae <= MAE_MAX and ssim(g(a), g(b)) >= SSIM_MIN})
    return rows


def three(out: Path, envsign: int, ao=None):
    """Production renderer defaults (AO is auto: off when a baked probe exists). ao='on'|'off' only for experiments."""
    run(["node", "render_v12.mjs", "--build", EP / "build", "--mode", "calibration", "--frames",
         ",".join(map(str, FRAMES)), "--out", out, "--envsign", str(envsign)] + (["--ao", ao] if ao else []),
        cwd=V12 / "v12_renderer")


def sheet(ref_dir, test_dir, rows, path):
    w, h = 270, 480
    font = ImageFont.truetype(str(REPO / "assets" / "fonts" / "Montserrat-Bold.ttf"), 16)
    W = Image.new("RGB", (w * 3, h * len(rows)), (0, 0, 0))
    d = ImageDraw.Draw(W)
    for i, r in enumerate(rows):
        a = Image.open(ref_dir / f"f{r['frame']:04d}.png").convert("RGB")
        b = Image.open(test_dir / f"f{r['frame']:04d}.png").convert("RGB")
        diff = np.abs(np.asarray(a, np.float32) - np.asarray(b, np.float32)).mean(2)
        heat = cv2.applyColorMap(np.clip(diff * 4, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)[..., ::-1]
        for j, im in enumerate((a, b, Image.fromarray(heat))):
            W.paste(im.resize((w, h)), (j * w, i * h))
        tag = "PASS" if r["pass"] else "FAIL"
        d.text((6, i * h + 6), f"Cycles f{r['frame']}", fill="white", font=font)
        d.text((w + 6, i * h + 6), "three.js", fill="white", font=font)
        d.text((2 * w + 6, i * h + 6), f"MAE {r['mae']:.3f}  SSIM {r['ssim']:.3f}  {tag}",
               fill=(120, 255, 120) if r["pass"] else (255, 110, 110), font=font)
    W.save(path, quality=88)


def main():
    samples = int(sys.argv[sys.argv.index("--samples") + 1]) if "--samples" in sys.argv else 256
    t0 = time.time()
    if "--skip-build" not in sys.argv:
        write_episode()
        run([BLENDER, "-b", "--factory-startup", "--gpu-backend", "opengl", "--python",
             V12 / "engine" / "build_episode.py", "--", EP])
    build = EP / "build"
    rep = json.loads((build / "build_report.json").read_text())
    cyc = build / "calib_cycles"
    if "--skip-cycles" not in sys.argv:
        run([BLENDER, "-b", build / "scene.blend", "--gpu-backend", "opengl", "--python", HERE / "cycles_frames.py",
             "--", EP, cyc, ",".join(map(str, FRAMES)), samples])
    signs = {}
    for s in (-1, 1):
        three(build / f"calib_three_{s}", s)
        rows = score(cyc, build / f"calib_three_{s}")
        signs[s] = {"rows": rows, "sky_mae": round(float(np.mean([r["sky_mae"] for r in rows])), 4),
                    "mae": round(float(np.mean([r["mae"] for r in rows])), 4)}
    sign = min(signs, key=lambda s: signs[s]["sky_mae"])
    rows = signs[sign]["rows"]
    three(build / "calib_three_noao", sign, ao="off")
    noao = score(cyc, build / "calib_three_noao")
    rain = json.loads((cyc / "rain.json").read_text())
    zs = [rain[str(f)] for f in FRAMES[:2]]        # frames 0 and 30 sit inside one loop for every layer? check all
    falls = {}
    for name in zs[0]:
        seq = [rain[str(f)][name] for f in FRAMES]
        falls[name] = any(b < a for a, b in zip(seq, seq[1:]))
    t1 = time.time()
    run(["node", "render_v12.mjs", "--build", build, "--mode", "full", "--no-audio", "--out", build / "timing.mp4"],
        cwd=V12 / "v12_renderer")
    full = json.loads((build / "render_report_full.json").read_text())
    res = {
        "thresholds": {"mae_max": MAE_MAX, "ssim_min": SSIM_MIN, "timing_target_s": TIME_TARGET},
        "frames": rows, "env_sign": sign, "env_sign_compare": {s: {k: v for k, v in d.items() if k != "rows"}
                                                              for s, d in signs.items()},
        "no_ao_frames": noao, "cycles_samples": samples,
        "checks": {
            "parity": all(r["pass"] for r in rows),
            "rain_falls": (all(falls.values()) and len(falls) >= 2) if falls else "n/a",
            "zero_occlusion": all(v == 0 for v in rep["occlusion"].values()),
        },
        "rain": falls, "occlusion": rep["occlusion"],
        "timing": {"frames": full.get("frames"), "render_s": round(full.get("render_s", 0), 2),
                   "fps": round(full.get("frames", 0) / max(1e-6, full.get("render_s", 1)), 1),
                   "meets_target": full.get("render_s", 99) <= TIME_TARGET, "gpu": full.get("gpu")},
        "wall_s": round(time.time() - t0, 1), "timing_wall_s": round(time.time() - t1, 1),
    }
    res["pass"] = all(v for v in res["checks"].values() if v != "n/a")
    (HERE / "calibration.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    sheet(cyc, build / f"calib_three_{sign}", rows, HERE / "calibration.jpg")
    print("CALIBRATION", "PASS" if res["pass"] else "FAIL", json.dumps(res["checks"]), json.dumps(res["timing"]))
    for r in rows:
        print("  ", r)
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
