"""Chunked EEVEE render of stories/<dir>/scene.blend -> stories/<dir>/output/frames/f#####.png + qa/render_telemetry.json
    python pipeline/render_episode.py stories/<dir> [--pct 100] [--samples 32]
One Blender (OpenGL) subprocess per 300 frames, frames already on disk are skipped (crash resume), Windows wake-lock,
VRAM polled via nvidia-smi."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import BLENDER_ARGS, BLENDER_EXE, CHUNK_FRAMES  # noqa: E402
from engine.render_helpers import chunks, wake_lock  # noqa: E402


def vram():
    try:
        return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                  capture_output=True, text=True).stdout.split()[0])
    except Exception:
        return -1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story"); ap.add_argument("--pct", type=int, default=100); ap.add_argument("--samples", type=int, default=32)
    a = ap.parse_args()
    d = Path(a.story).resolve()
    comp = json.loads((d / "compiled.json").read_text(encoding="utf-8"))
    frames = d / "output" / "frames"; frames.mkdir(parents=True, exist_ok=True)
    setup = d / "output" / "_render_setup.py"
    setup.write_text("import bpy\nsc = bpy.context.scene\n"
                     f"sc.render.resolution_percentage = {a.pct}\nsc.eevee.taa_render_samples = {a.samples}\n"
                     "sc.render.image_settings.file_format = 'PNG'\nsc.render.image_settings.color_mode = 'RGB'\n"
                     "sc.render.use_overwrite = False\nsc.render.use_placeholder = False\n", encoding="utf-8")
    base, peak, t0, log = vram(), 0, time.perf_counter(), []
    with wake_lock():
        for c0, c1 in chunks(0, comp["frames"] - 1, CHUNK_FRAMES):
            have = sum((frames / f"f{f:05d}.png").exists() for f in range(c0, c1 + 1))
            if have == c1 - c0 + 1:
                continue
            ts = time.perf_counter()
            p = subprocess.Popen([BLENDER_EXE, *BLENDER_ARGS, "-b", str(d / "scene.blend"), "--python", str(setup),
                                  "-o", str(frames / "f#####"), "-s", str(c0), "-e", str(c1), "-a"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            while p.poll() is None:
                peak = max(peak, vram()); time.sleep(1.0)
            err = p.stderr.read()
            if p.returncode:
                sys.exit(f"RENDER_FAIL chunk {c0}-{c1} rc={p.returncode}\n{err[-1500:]}")
            n = c1 - c0 + 1 - have
            log.append({"chunk": [c0, c1], "frames": n, "sec": round(time.perf_counter() - ts, 1)})
            print(f"  chunk {c0}-{c1}: {n} frames {log[-1]['sec']}s ({log[-1]['sec'] / max(n, 1):.2f} s/f) VRAM peak {peak} MB", flush=True)
    missing = [f for f in range(comp["frames"]) if not (frames / f"f{f:05d}.png").exists()]
    if missing:
        sys.exit(f"RENDER_FAIL missing frames {missing[:10]}...")
    wall = time.perf_counter() - t0
    rendered = sum(c["frames"] for c in log)
    tel = {"frames": comp["frames"], "rendered_now": rendered, "wall_s": round(wall, 1),
           "s_per_frame": round(wall / max(rendered, 1), 3), "vram_base_mb": base, "vram_peak_mb": peak,
           "chunks": log, "pct": a.pct, "samples": a.samples, "gpu_backend": "opengl"}
    (d / "qa").mkdir(exist_ok=True)
    (d / "qa" / "render_telemetry.json").write_text(json.dumps(tel, indent=1), encoding="utf-8")
    print(f"RENDER_OK {comp['frames']} frames, {tel['s_per_frame']} s/f, VRAM peak {peak} MB")


if __name__ == "__main__":
    main()
