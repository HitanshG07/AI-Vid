"""Stage 3 final QA on an encoded video (master.mp4 by default, else gate05.mp4):
 - yuv420p, BT.709 tags (colorspace / primaries / transfer), TV range, expected WxH, 30 fps, duration within 1 frame
 - audio -14.0 +-0.5 LUFS, true peak <= -1.0 dBTP (ffmpeg ebur128 on the mp4 itself)
 - cut ghosting: the first frame of each shot must not be a blend of its neighbours
 - decal coverage: every face cell used by the episode is <= 88 % opaque (the decal never paints over the whole head)

  python V12V2/qa/stage3_final_qa.py <episode_dir> [video]   -> <ep>/qa/stage3.json, exit 1 on failure
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
ATLAS = REPO / "assets" / "r6_decal_faces_v1" / "r6_decal_atlas_8x6.png"
COLS, ROWS = 6, 8
SIZES = {"master.mp4": (1080, 1920), "gate05.mp4": (540, 960), "animatic.mp4": (360, 640)}
GW, GH = 64, 114


def probe(v):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(v)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def loudness(v):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(v), "-vn", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    return {"I": float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)),
            "TP": float(re.search(r"Peak:\s+(-?[\d.inf]+) dBFS", s).group(1))}


def grab(v, frames):
    """Decode the given frame indices as small grayscale arrays {frame: array}."""
    ordered = sorted(set(frames))
    out = {}
    for start in range(0, len(ordered), 24):
        chunk = ordered[start:start + 24]
        sel = "+".join(f"eq(n\\,{f})" for f in chunk)
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(v), "-vf", f"select='{sel}',scale={GW}:{GH}",
                            "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True)
        buf = np.frombuffer(r.stdout, np.uint8).astype(np.float32)
        n = len(buf) // (GW * GH)
        for i, f in zip(range(n), chunk):
            out[f] = buf[i * GW * GH:(i + 1) * GW * GH]
    return out


def ghosts(v, cuts):
    """Cut frame f0 is a ghost if it is closer to the average of f0-1 and f0+1 than to f0+1 itself."""
    fr = grab(v, sorted({x for f in cuts for x in (f - 1, f, f + 1)}))
    bad = []
    for f in cuts:
        if not all(k in fr for k in (f - 1, f, f + 1)):
            continue
        a, b, c = fr[f - 1], fr[f], fr[f + 1]
        if np.abs(a - c).mean() < 6:            # no real picture change across the cut -> nothing to ghost
            continue
        if np.abs(b - (a + c) / 2).mean() < np.abs(b - c).mean():
            bad.append(f)
    return bad


def decal_coverage(cells):
    # ponytail: counts all opaque pixels as non-skin (atlas cells carry no skin fill); per-colour test if that changes
    img = np.asarray(Image.open(ATLAS).convert("RGBA"))
    h, w = img.shape[0] // ROWS, img.shape[1] // COLS
    return {f"{c},{r}": float((img[r * h:(r + 1) * h, c * w:(c + 1) * w, 3] > 128).mean()) for c, r in cells}


def check(ep: Path, video: Path | None = None) -> dict:
    m = json.loads((ep / "build" / "manifest.json").read_text(encoding="utf-8"))
    if video is None:
        video = next((ep / "build" / n for n in ("master.mp4", "gate05.mp4") if (ep / "build" / n).exists()), None)
    F = []
    fail = lambda layer, chk, detail: F.append({"layer": layer, "check": chk, "detail": detail})  # noqa: E731
    if video is None or not video.exists():
        fail("render", "video_missing", str(video))
        return {"pass": False, "failures": F}
    p = probe(video)
    vs = next(s for s in p["streams"] if s["codec_type"] == "video")
    aus = [s for s in p["streams"] if s["codec_type"] == "audio"]
    want = SIZES.get(video.name, tuple(m["resolution"]))
    if vs.get("pix_fmt") != "yuv420p":
        fail("render", "pix_fmt", vs.get("pix_fmt"))
    for k in ("color_space", "color_primaries", "color_transfer"):
        if vs.get(k) != "bt709":
            fail("render", k, vs.get(k))
    if vs.get("color_range") != "tv":
        fail("render", "color_range", vs.get("color_range"))
    if (vs["width"], vs["height"]) != tuple(want):
        fail("render", "size", f"{vs['width']}x{vs['height']} != {want[0]}x{want[1]}")
    num, den = map(int, vs["r_frame_rate"].split("/"))
    fps = num / den
    full_rate = abs(fps - m["fps"]) < 0.01
    if video.name != "animatic.mp4" and not full_rate:
        fail("render", "fps", f"{fps:.3f}")
    dur = float(vs.get("duration") or p["format"]["duration"])
    if abs(dur - m["duration"]) > 1.0 / m["fps"] + 1e-3:
        fail("render", "duration", f"{dur:.3f}s vs manifest {m['duration']:.3f}s")
    loud = None
    if not aus:
        fail("audio", "no_audio_stream", video.name)
    else:
        loud = loudness(video)
        if abs(loud["I"] + 14.0) > 0.5:
            fail("audio", "loudness", f"{loud['I']} LUFS")
        if loud["TP"] > -1.0:
            fail("audio", "true_peak", f"{loud['TP']} dBTP")
    g = ghosts(video, [s["f0"] for s in m["shots"][1:]]) if full_rate else []
    for f in g:
        fail("L1", "cut_ghosting", f"frame {f} is a blend of both shots")
    cells = {(round(k[1] * COLS), round(k[2] * ROWS)) for tr in m["faces"].values() for k in tr["keys"]}
    cov = decal_coverage(cells)
    for c, v in cov.items():
        if v > 0.88:
            fail("L2", "decal_coverage", f"cell {c} {v:.0%} opaque > 88%")
    return {"pass": not F, "failures": F, "video": str(video),
            "stats": {"fps": fps, "duration": dur, "size": [vs["width"], vs["height"]], "loudness": loud,
                      "ghost_cuts": g, "decal_coverage": cov}}


if __name__ == "__main__":
    ep = Path(sys.argv[1]).resolve()
    r = check(ep, Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None)
    (ep / "qa").mkdir(exist_ok=True)
    (ep / "qa" / "stage3.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    print("STAGE3", "PASS" if r["pass"] else f"FAIL ({len(r['failures'])})", json.dumps(r.get("stats", {})))
    for f in r["failures"]:
        print("  ", f)
    sys.exit(0 if r["pass"] else 1)
