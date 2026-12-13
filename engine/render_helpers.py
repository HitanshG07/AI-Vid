"""Render + composite (run with normal Python, NOT inside Blender).

    render_preview(blend, out_mp4)                       25% / 2 samples / 24 fps
    render_qa_stills(blend, shot_plan_json, out_dir)     start/mid/end per shot + contact_sheet.png
    run_gate(blend, out_dir)                             qa_gate (collisions, floor, face occlusion) or RuntimeError
    render_final_and_composite(blend, episode_dir)       gate -> 100% / 16 samples -> FFmpeg finish -> verify -> purge
    cleanup_episode(episode_dir)                         archive-slim an approved/uploaded episode
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import assert_story_dir, BLENDER_ARGS, BLENDER_EXE, CHUNK_FRAMES, FINAL_SAMPLES, FPS, PREVIEW_PCT, PREVIEW_SAMPLES, RES, ROOT

WORKER = Path(__file__).with_name("_bl_render.py")
QA_PCT, QA_SAMPLES = 50, 8
OPTIX_CACHE = ROOT / "tools" / "optix_cache"     # compiled OptiX kernels, shared by all episodes
VIBRANT_EQ = "eq=contrast=1.08:saturation=1.12"   # post-grade for Eevee/non-Punchy renders: vibrant_grade(mp4)


def _blender(blend, **args):
    cmd = [BLENDER_EXE, *BLENDER_ARGS, "-b", str(blend), "--python-exit-code", "1", "--python", str(WORKER), "--", json.dumps(args)]
    env = dict(os.environ)
    if args.get("engine") == "CYCLES":                          # V7.4.4: OptiX kernel cache only for opt-in Cycles
        OPTIX_CACHE.mkdir(parents=True, exist_ok=True)
        env["OPTIX_CACHE_PATH"] = str(OPTIX_CACHE)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if r.returncode != 0:
        raise RuntimeError(f"blender failed ({r.returncode}):\n{(r.stdout + r.stderr)[-3000:]}")
    return r


class wake_lock:
    """Windows: keep the machine awake (not the display) for a long render. No-op elsewhere."""
    def __enter__(self):
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)   # CONTINUOUS | SYSTEM | AWAYMODE
        return self

    def __exit__(self, *exc):
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)   # CONTINUOUS only = release


def chunks(start, end, size=CHUNK_FRAMES):
    """Inclusive [a, b] frame ranges of at most `size` frames."""
    return [(a, min(a + size - 1, end)) for a in range(start, end + 1, size)]


def render_anim_chunked(blend, out_dir, start=None, end=None, **args):
    """Render the animation as one Blender subprocess per CHUNK_FRAMES frames (crash isolation, bounded VRAM growth).
    Frames already on disk are skipped, so a failed chunk can simply be rerun."""
    if start is None or end is None:
        plan = shot_plan(blend, out_dir)
        start, end = plan[0]["start"], plan[-1]["end"]
    args.pop("skip_existing", None)
    with wake_lock():
        for a, b in chunks(start, end):
            _blender(blend, mode="anim", out=str(out_dir), start=a, end=b, skip_existing=True, **args)


def _encode(frames_dir, out_mp4, crf=18, preset="medium"):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(Path(frames_dir) / "f%05d.png"),
                    "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", "-threads", "4",
                    str(out_mp4)], check=True)


def vibrant_grade(mp4):
    """Optional 1-pass post-grade (only when the scene did NOT render with AgX - Punchy). Re-encodes in place."""
    tmp = Path(mp4).with_suffix(".grade.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf", VIBRANT_EQ, "-c:v", "libx264", "-crf", "16",
                    "-pix_fmt", "yuv420p", "-c:a", "copy", str(tmp)], check=True)
    tmp.replace(mp4)
    return mp4


def probe(mp4):
    """{'w','h','fps','dur','audio_dur'} via ffprobe."""
    def q(sel, entries):
        return subprocess.run(["ffprobe", "-v", "error", "-select_streams", sel, "-show_entries", entries,
                               "-of", "json", str(mp4)], capture_output=True, text=True).stdout
    v = json.loads(q("v:0", "stream=width,height,r_frame_rate,duration"))["streams"][0]
    a = json.loads(q("a:0", "stream=duration")).get("streams", [])
    num, den = v["r_frame_rate"].split("/")
    return {"w": v["width"], "h": v["height"], "fps": float(num) / float(den), "dur": float(v.get("duration", 0)),
            "audio_dur": float(a[0]["duration"]) if a and "duration" in a[0] else None}


def mean_luma(mp4, at=0.5):
    """Average luma (0-255) of the frame at `at` seconds — 0 means a black render."""
    from PIL import Image, ImageStat
    with tempfile.TemporaryDirectory() as td:
        png = Path(td) / "f.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(mp4), "-frames:v", "1", str(png)], check=True)
        return ImageStat.Stat(Image.open(png).convert("L")).mean[0]


def shot_plan(blend, out_dir):
    _blender(blend, mode="plan", out=str(out_dir))
    return json.loads((Path(out_dir) / "shot_plan.json").read_text())


def render_preview(blend, out_mp4, engine=None):
    t = time.time()
    with tempfile.TemporaryDirectory() as td:
        _blender(blend, mode="anim", out=td, pct=PREVIEW_PCT, samples=PREVIEW_SAMPLES, **({"engine": engine} if engine else {}))
        _encode(td, out_mp4, crf=26, preset="veryfast")
    return time.time() - t


def render_qa_stills(blend, shot_plan_json, out_dir):
    """3 stills per shot (start, mid, end) + labelled contact_sheet.png. shot_plan_json may be None
    (plan is read from the scene's camera markers)."""
    from PIL import Image, ImageDraw, ImageFont
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    plan = json.loads(Path(shot_plan_json).read_text()) if shot_plan_json else shot_plan(blend, out)
    want = {}
    for s in plan:
        a, b = s["start"], s["end"]
        for tag, fr in (("start", a), ("mid", (a + b) // 2), ("end", b)):
            want[(s["shot"], tag)] = fr
    _blender(blend, mode="frames", out=str(out), pct=QA_PCT, samples=QA_SAMPLES, frames=sorted(set(want.values())))
    tw, th = RES[0] * QA_PCT // 200, RES[1] * QA_PCT // 200          # thumbnails at half the still size
    pad, lab = 8, 34
    sheet = Image.new("RGB", (3 * (tw + pad) + pad, len(plan) * (th + lab + pad) + pad), (24, 24, 24))
    dr = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("arialbd.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    for r, s in enumerate(plan):
        for c, tag in enumerate(("start", "mid", "end")):
            fr = want[(s["shot"], tag)]
            src = out / f"f{fr:05d}.png"
            dst = out / f"shot{s['shot']:02d}_{tag}.png"
            shutil.copyfile(src, dst)
            x, y = pad + c * (tw + pad), pad + r * (th + lab + pad)
            sheet.paste(Image.open(dst).resize((tw, th)), (x, y + lab))
            dr.text((x + 4, y + 4), f"S{s['shot']} {tag} f{fr} {s.get('camera', '')}", fill=(255, 230, 120), font=font)
    for f in out.glob("f*.png"):
        f.unlink()
    sheet.save(out / "contact_sheet.png")
    return out / "contact_sheet.png"


def _finish_video(raw, part_dir, out_mp4, beats=None, bgm_mood="mystery", thumb_at=None, end=None):
    """Run the existing pipeline/finish_video.py in-process with fps forced to 24 (pipeline untouched)."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    import finish_video as fv
    orig = fv.load_config

    def cfg24(*a, **k):
        c = orig(*a, **k)
        c["video"] = {**c["video"], "fps": FPS, "width": RES[0], "height": RES[1]}
        return c

    argv = sys.argv
    sys.argv = ["finish_video.py", "--raw", str(raw), "--part-dir", str(part_dir), "--out", str(out_mp4),
                "--lead", "0", "--transpose", "2:passthrough=portrait", "--bgm-mood", bgm_mood]
    if beats:
        sys.argv += ["--beats", str(beats)]
    if thumb_at is not None:
        sys.argv += ["--thumb-at", str(thumb_at)]
    if end:
        sys.argv += ["--end", str(end)]
    fv.load_config = cfg24
    try:
        fv.main()
    finally:
        fv.load_config, sys.argv = orig, argv


def run_gate(blend, out_dir, step=1, occlusion=True):
    """engine.qa_gate inside Blender. Returns the summary lines; raises RuntimeError listing them if any issue."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [BLENDER_EXE, *BLENDER_ARGS, "-b", str(blend), "--python", str(WORKER), "--",
           json.dumps({"mode": "gate", "out": str(out_dir), "step": step, "occlusion": occlusion})]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [l.split("QA_GATE_ISSUE ", 1)[1] for l in r.stdout.splitlines() if l.startswith("QA_GATE_ISSUE ")]
    if r.returncode == 3:
        raise RuntimeError("QA gate failed - fix or qa_gate.allow() these before the final render:\n  "
                           + "\n  ".join(lines))
    if r.returncode != 0 or "QA_GATE" not in r.stdout:
        raise RuntimeError(f"QA gate crashed ({r.returncode}):\n{(r.stdout + r.stderr)[-3000:]}")
    return lines


def check_cut_ghosts(frames_dir, plan):
    """Flag cut-start frames that are missing, unreadable, black (mean luma < 3) or collapsed (< 25% of the previous
    frame's luma) before the FFmpeg encode. plan = shot_plan() rows. Returns [(frame, problem)] ([] = clean)."""
    from PIL import Image, ImageStat
    d, bad = Path(frames_dir), []

    def luma(fr):
        return ImageStat.Stat(Image.open(d / f"f{fr:05d}.png").convert("L").resize((108, 192))).mean[0]
    for s in plan:
        fr = s["start"]
        if not (d / f"f{fr:05d}.png").exists():
            bad.append((fr, "missing"))
            continue
        try:
            cur = luma(fr)
        except OSError as e:
            bad.append((fr, f"unreadable: {e}"))
            continue
        if cur < 3:
            bad.append((fr, f"black (luma {cur:.1f})"))
        elif fr > 0 and (d / f"f{fr - 1:05d}.png").exists():
            prev = luma(fr - 1)
            if prev > 20 and cur < 0.25 * prev:
                bad.append((fr, f"luma collapse {prev:.0f} -> {cur:.0f}"))
    return bad


def render_final_and_composite(blend, episode_dir, bgm_mood="mystery", thumb_at=None, keep_frames=False, gate=True,
                               resume=False, engine=None):
    """resume=True keeps frames already on disk (crash-resume); engine="CYCLES"|"EEVEE" overrides the scene's.
    [QA gate: collisions/floor/face occlusion, refuses on any issue] -> 100% 1080x1920 24fps 16-sample PNG
    frames -> raw mp4 -> finish_video (voice, ASS captions, BGM, SFX, overlays, progress bar) -> verify ->
    thumbnail -> purge frames."""
    ep = assert_story_dir(episode_dir)
    if gate:
        run_gate(blend, ep / "qa_stills")
    out = ep / "output"
    frames = out / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    t = time.time()
    extra = {"skip_existing": True} if resume else {}
    if engine:
        extra["engine"] = engine
    render_anim_chunked(blend, frames, pct=100, samples=FINAL_SAMPLES, **extra)
    render_s = time.time() - t
    ghosts = check_cut_ghosts(frames, shot_plan(blend, ep / "qa_stills"))
    if ghosts:
        raise RuntimeError(f"bad cut-start frames (re-render with resume=True after deleting them): {ghosts}")
    raw = out / "raw.mp4"
    _encode(frames, raw, crf=14)
    final = out / f"final_{ep.name}.mp4"
    audio = ep / "audio"
    dur = probe(raw)["dur"]
    thumb = out / "thumbnail.jpg"
    keep_thumb = thumb.exists() and thumb.stat().st_size > 0      # V7.4.4: never clobber a story's 05_thumbnail render
    if (audio / "review_mix.wav").exists():                       # V7.4.4: the story's own mix (voice+BGM+SFX) + its subs
        vf = f"scale={RES[0]}:{RES[1]}" + (",subtitles=audio/subs.ass" if (audio / "subs.ass").exists() else "")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-i", str(audio / "review_mix.wav"),
                        "-map", "0:v", "-map", "1:a", "-vf", vf, "-c:v", "libx264", "-crf", "16", "-preset", "slow",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", str(final)],
                       check=True, cwd=ep)
        if not keep_thumb:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{dur * 0.4:.2f}", "-i", str(raw),
                            "-frames:v", "1", str(thumb)], check=True)
    elif (audio / "voice.mp3").exists():
        beats = ep / "beats.json"
        _finish_video(raw, audio, final, beats if beats.exists() else None, bgm_mood,
                      thumb_at if thumb_at is not None else dur * 0.4, end=dur)
        if (audio / "thumbnail.jpg").exists():
            if keep_thumb:
                (audio / "thumbnail.jpg").unlink()
            else:
                shutil.move(str(audio / "thumbnail.jpg"), thumb)
    else:
        shutil.copyfile(raw, final)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{dur * 0.4:.2f}", "-i", str(raw),
                        "-frames:v", "1", str(out / "thumbnail.jpg")], check=True)
    info = probe(final)
    assert (info["w"], info["h"]) == RES, f"bad size {info}"
    assert abs(info["fps"] - FPS) < 0.01, f"bad fps {info}"
    if info["audio_dur"] is not None:
        assert abs(info["audio_dur"] - info["dur"]) < 0.5, f"audio/video length mismatch {info}"
    assert mean_luma(final, min(1.0, info["dur"] / 2)) > 8, "final looks black"
    if not keep_frames:
        shutil.rmtree(frames, ignore_errors=True)
        raw.unlink(missing_ok=True)
    info["render_seconds"] = round(render_s, 1)
    return final, info


ARCHIVE_KEEP = ("story.yaml", "HANDOFF.md", "scripts", "audio", "output/thumbnail.jpg")


def cleanup_episode(episode_dir, force=False):
    """After approval/upload: delete output/frames/, qa_stills/, scene.blend(+.blend1), output/*.mp4, *.log, *.zip,
    extra output/*.jpg (keeps thumbnail.jpg).
    Keeps story.yaml, scripts/*.py (they rebuild scene.blend), audio/, output/thumbnail.jpg, HANDOFF.md.
    Refuses unless HANDOFF.md says 'STATUS: APPROVED' or 'STATUS: UPLOADED' (or force=True)."""
    ep = Path(episode_dir)
    ho = ep / "HANDOFF.md"
    text = ho.read_text(encoding="utf-8") if ho.exists() else ""
    if not force and "STATUS: APPROVED" not in text and "STATUS: UPLOADED" not in text:
        raise PermissionError(f"{ep.name}: HANDOFF.md is not marked APPROVED/UPLOADED; refusing to clean")
    gone = []
    out = ep / "output"
    for p in [out / "frames", ep / "qa_stills", ep / "scene.blend", ep / "scene.blend1", out / "raw.mp4",
              *out.glob("*.mp4"), *ep.glob("*.log"), *ep.glob("*.zip"), *out.glob("*.zip"),
              ep.with_suffix(".zip"), *(j for j in out.glob("*.jpg") if j.name != "thumbnail.jpg")]:
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
        else:
            continue
        gone.append(p.name)
    return gone
