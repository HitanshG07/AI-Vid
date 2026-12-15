"""Chunked EEVEE render of stories/<dir>/scene.blend -> stories/<dir>/output/frames/f#####.png + qa/render_telemetry.json
    python pipeline/render_episode.py stories/<dir> [--pct 100] [--samples 32] [--shots 5,6,16] [--range A-B]
One fresh Blender (OpenGL) OS subprocess per <=300 frames, frames already on disk are skipped (crash resume), Windows
wake-lock, VRAM polled via nvidia-smi per chunk (own peak + baseline before/after = proof VRAM is released).
--shots: delete and re-render only those shots' frame ranges (partial re-render). --range: benchmark A..B into a temp dir."""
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
    ap.add_argument("--shots", default=""); ap.add_argument("--range", default="")
    a = ap.parse_args()
    d = Path(a.story).resolve()
    if not a.range:                                         # benchmarks may run; real frames need the look-dev approval
        sys.path.insert(0, str(ROOT / "pipeline"))
        from gate05_preview import require_approved
        require_approved(d)
    comp = json.loads((d / "compiled.json").read_text(encoding="utf-8"))
    frames = d / "output" / "frames"
    if a.range:
        r0, r1 = map(int, a.range.split("-"))
        frames = d / "output" / "_bench"
        for f in frames.glob("*.png"):
            f.unlink()
        spans = [(r0, r1)]
    elif a.shots:
        want = {int(x) for x in a.shots.split(",")}
        spans = [(s["start"], s["end"]) for s in comp["shots"] if s["index"] in want]
        for s0, s1 in spans:
            for f in range(s0, s1 + 1):
                (frames / f"f{f:05d}.png").unlink(missing_ok=True)
    else:
        spans = [(0, comp["frames"] - 1)]
    frames.mkdir(parents=True, exist_ok=True)
    setup = d / "output" / "_render_setup.py"
    setup.write_text("import bpy\nsc = bpy.context.scene\n"
                     f"sc.render.resolution_percentage = {a.pct}\nsc.eevee.taa_render_samples = {a.samples}\n"
                     "sc.render.image_settings.file_format = 'PNG'\nsc.render.image_settings.color_mode = 'RGB'\n"
                     "sc.render.image_settings.compression = 1\n"          # lossless; 15 cost ~0.3 s/frame in zlib
                     "sc.render.use_overwrite = False\nsc.render.use_placeholder = False\n"
                     "sc.render.use_motion_blur = False\n", encoding="utf-8")       # never ghost across cuts
    base, peak, t0, log = vram(), 0, time.perf_counter(), []
    with wake_lock():
        for c0, c1 in [c for s0, s1 in spans for c in chunks(s0, s1, CHUNK_FRAMES)]:
            have = sum((frames / f"f{f:05d}.png").exists() for f in range(c0, c1 + 1))
            if have == c1 - c0 + 1:
                continue
            ts, before, cpeak = time.perf_counter(), vram(), 0
            p = subprocess.Popen([BLENDER_EXE, *BLENDER_ARGS, "-b", str(d / "scene.blend"), "--python", str(setup),
                                  "-o", str(frames / "f#####"), "-s", str(c0), "-e", str(c1), "-a"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            while p.poll() is None:
                cpeak = max(cpeak, vram()); time.sleep(1.0)
            peak = max(peak, cpeak)
            err = p.stderr.read()
            if p.returncode:
                sys.exit(f"RENDER_FAIL chunk {c0}-{c1} rc={p.returncode}\n{err[-1500:]}")
            n = c1 - c0 + 1 - have
            sec = round(time.perf_counter() - ts, 1)
            time.sleep(2.0)
            log.append({"chunk": [c0, c1], "frames": n, "sec": sec, "s_per_frame": round(sec / max(n, 1), 3),
                        "vram_before_mb": before, "vram_peak_mb": cpeak, "vram_after_mb": vram()})
            print(f"  chunk {c0}-{c1}: {n} frames {sec}s ({sec / max(n, 1):.2f} s/f) VRAM before {before} / peak {cpeak} / "
                  f"after {log[-1]['vram_after_mb']} MB", flush=True)
    if a.range:
        print(f"BENCH {a.range}: {log[-1]['s_per_frame'] if log else 0} s/f (wall incl. Blender start) VRAM peak {peak} MB")
        return
    missing = [f for f in range(comp["frames"]) if not (frames / f"f{f:05d}.png").exists()]
    if missing:
        sys.exit(f"RENDER_FAIL missing frames {missing[:10]}...")
    wall = time.perf_counter() - t0
    rendered = sum(c["frames"] for c in log)
    tel = {"frames": comp["frames"], "partial_shots": a.shots or None, "rendered_now": rendered, "wall_s": round(wall, 1),
           "s_per_frame": round(wall / max(rendered, 1), 3), "vram_base_mb": base, "vram_peak_mb": peak,
           "chunks": log, "pct": a.pct, "samples": a.samples, "gpu_backend": "opengl"}
    (d / "qa").mkdir(exist_ok=True)
    (d / "qa" / "render_telemetry.json").write_text(json.dumps(tel, indent=1), encoding="utf-8")
    print(f"RENDER_OK {comp['frames']} frames, {tel['s_per_frame']} s/f, VRAM peak {peak} MB")


if __name__ == "__main__":
    main()
