"""ep021 render driver (system Python; re-invokes itself inside Blender for frame rendering).

    python render_chunks.py sheet            mid-frame of all 36 shots, 25 % -> qa/staging_sheet.jpg (cheap staging check)
    python render_chunks.py gate05           Gate-0.5: qa/gate05_lookdev_quad.jpg, gate05_motion_strip.jpg, gate05_audio_10s.wav
                                             + engine/qa_gate.py (Stage 2) -> qa/stage2.json
    python render_chunks.py full             300-frame chunks under wake_lock -> renders/frames, mux -> output/ep021_final_3d.mp4,
                                             pipeline/stage3_pixel_audio_qa + 12-tile contact sheet
Never touches Windows GPU / HAGS / TDR settings.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EP = HERE.parent
ROOT = EP.parents[1]
BLEND = EP / "renders" / "ep021.blend"
QA = EP / "qa"
MIX = EP / "audio" / "ep021_master_mix.mp3"
SUBS = EP / "captions" / "ep021_subs.ass"
FINAL = EP / "output" / "ep021_final_3d.mp4"
FRAMES = EP / "renders" / "frames"

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================ Blender side
def _bl_main():
    import bpy
    from mathutils import Vector
    a = json.loads(sys.argv[sys.argv.index("--") + 1])
    sc = bpy.context.scene
    sc.render.use_motion_blur = False
    sc.render.resolution_percentage = a.get("pct", 100)
    if a.get("res"):
        sc.render.resolution_x, sc.render.resolution_y = a["res"]
    sc.frame_step = a.get("step", 1)
    sc.eevee.taa_render_samples = a.get("samples", 10)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 15
    sc.render.use_persistent_data = True
    os.makedirs(a["out"], exist_ok=True)
    if a.get("lineup"):                                   # Gate-0.5 panel 1: cast lineup in the act-1 plaza
        f = a["lineup"]; sc.frame_set(f)
        cast = ["Kova", "Mom", "Mrs_Finch", "Bully", "Mayor", "Torch1", "Cyclist", "Kid1"]
        for o in sc.objects:
            if o.type == "ARMATURE" and o.name[:-4] not in cast:
                o.animation_data.action = None; o.location = (9000, 9000, 0)
        for o in sc.objects:                              # hand-held props / crowd lanterns out of the way
            if o.name.startswith(("HandLantern", "EmberOrb", "SparkEmitter", "KidPrism", "Prism", "Pebble", "Bike")):
                o.animation_data_clear(); o.location = (9000, 9000, 0)
        for i, n in enumerate(cast):
            r = bpy.data.objects[f"{n}_rig"]
            r.animation_data.action = None
            for pb in r.pose.bones:
                pb.rotation_euler = (0, 0, 0)
            r.location = Vector((((i % 4) - 1.5) * 3.3 + (i // 4) * 1.6, 2.0 - (i // 4) * 3.4, r["z0"]))   # two rows of 4
            r.rotation_euler = (0, 0, 0)
        cat = bpy.data.objects["Orange_Cat"]; cat.animation_data_clear(); cat.location = (-5.2, -2.2, 0)
        cam = bpy.data.objects.new("CamLineup", bpy.data.cameras.new("CamLineup")); sc.collection.objects.link(cam)
        cam.data.lens = 22; cam.location = (0.8, 19.0, 5.0)
        cam.rotation_euler = (Vector((0.8, 0.5, 3.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        for m in list(sc.timeline_markers):
            sc.timeline_markers.remove(m)
        sc.camera = cam
        sc.render.filepath = os.path.join(a["out"], "lineup.png")
        bpy.ops.render.render(write_still=True)
        return
    if a["mode"] == "frames":
        for fr in a["frames"]:
            sc.frame_set(fr)
            sc.render.filepath = os.path.join(a["out"], f"f{fr:05d}.png")
            bpy.ops.render.render(write_still=True)
    else:                                                 # chunk: native animation render (1.66 vs 3.42 s/frame)
        for fr in range(a["start"], a["end"] + 1):        # drop truncated frames from a crash so they re-render
            p = os.path.join(a["out"], f"f{fr:05d}.png")
            if os.path.exists(p) and os.path.getsize(p) <= 1024:
                os.remove(p)
        sc.frame_start, sc.frame_end = a["start"], a["end"]
        sc.render.filepath = os.path.join(a["out"], "f#####")   # -> f02140.png ...
        sc.render.use_overwrite, sc.render.use_placeholder = False, False   # existing frames skipped (crash resume)
        bpy.ops.render.render(animation=True)


# ================================================================ system side
def blender(args, blend=BLEND):
    sys.path.insert(0, str(ROOT))
    from engine import BLENDER_EXE, BLENDER_ARGS
    cmd = [BLENDER_EXE, *BLENDER_ARGS, "-b", str(blend), "--python-exit-code", "1", "--python", str(Path(__file__)),
           "--", json.dumps(args)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError((r.stdout + r.stderr)[-3000:])
    return r


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def story():
    return json.loads((EP / "story.json").read_text(encoding="utf-8"))


def render_frames(frames, out, pct=100, samples=10):
    blender({"mode": "frames", "frames": list(frames), "out": str(out), "pct": pct, "samples": samples})


def tile(images, out, cols, w, h):
    """Grid of images (each scaled to w x h) via ffmpeg xstack."""
    ins, lay = [], []
    for i, im in enumerate(images):
        ins += ["-i", str(im)]
        lay.append(f"{(i % cols) * w}_{(i // cols) * h}")
    sc = "".join(f"[{i}:v]scale={w}:{h}[v{i}];" for i in range(len(images)))
    xs = "".join(f"[v{i}]" for i in range(len(images))) + f"xstack=inputs={len(images)}:layout={'|'.join(lay)}:fill=black"
    ff(*ins, "-filter_complex", sc + xs, "-frames:v", 1, "-q:v", 2, out)


def caption_still(png, t, out):
    """Burn the supplied ASS onto a rendered still as it reads at time t (fontsdir = assets/fonts)."""
    subs = str(SUBS).replace("\\", "/").replace(":", "\\:")
    fonts = str(ROOT / "assets" / "fonts").replace("\\", "/").replace(":", "\\:")
    ff("-loop", 1, "-framerate", 30, "-t", t + 0.2, "-i", png, "-vf", f"ass='{subs}':fontsdir='{fonts}'",
       "-ss", t, "-frames:v", 1, "-q:v", 2, out)


def sheet():
    shots = story()["shots"]
    out = QA / "sheet"
    mids = [(s["start_frame"] + s["end_frame"]) // 2 for s in shots]
    render_frames(mids, out, pct=25, samples=8)
    tile([out / f"f{f:05d}.png" for f in mids], QA / "staging_sheet.jpg", 9, 240, 426)
    print("SHEET", QA / "staging_sheet.jpg")


def gate05(strip=True):
    g = QA / "gate05"
    # panel frames: shot 27 void_awe_idle, shot 30 strain_idle, shot 01 amber wide, shot 20 icy fog wide, shot 09 archway
    F_AWE, F_STRAIN, F_S01, F_S20, F_S09 = 2860, 3200, 120, 2140, 930
    render_frames([F_AWE, F_STRAIN, F_S01, F_S20, F_S09], g)
    blender({"mode": "frames", "lineup": 700, "out": str(g)})
    caption_still(g / f"f{F_S09:05d}.png", F_S09 / 30, g / "s09_caption.jpg")
    # panel 1 lineup (wide -> centre crop to 9:16), panels 2/3 = two stacked half-height crops
    ff("-i", g / "lineup.png", "-vf", "scale=540:960", g / "p1.png")
    for name, a, b in (("p2", F_AWE, F_STRAIN), ("p3", F_S01, F_S20)):
        ff("-i", g / f"f{a:05d}.png", "-i", g / f"f{b:05d}.png", "-filter_complex",
           "[0:v]crop=1080:960:0:360,scale=540:480[a];[1:v]crop=1080:960:0:360,scale=540:480[b];[a][b]vstack",
           g / f"{name}.png")
    ff("-i", g / "s09_caption.jpg", "-vf", "scale=540:960", g / "p4.png")
    tile([g / "p1.png", g / "p2.png", g / "p3.png", g / "p4.png"], QA / "gate05_lookdev_quad.jpg", 2, 540, 960)
    # motion strip: shot 29 bell-tower sprint, 6 frames step 5
    if strip:
        s29 = [3033 + 10 + 5 * i for i in range(6)]
        render_frames(s29, g)
        tile([g / f"f{f:05d}.png" for f in s29], QA / "gate05_motion_strip.jpg", 6, 360, 640)
    ff("-ss", 85.0, "-t", 10.0, "-i", MIX, "-ac", 2, "-ar", 48000, QA / "gate05_audio_10s.wav")
    stage2()
    print("GATE05_DONE", QA)


def stage2():
    sys.path.insert(0, str(ROOT))
    from engine import BLENDER_EXE, BLENDER_ARGS
    r = subprocess.run([BLENDER_EXE, *BLENDER_ARGS, "-b", str(BLEND), "--python", str(ROOT / "engine" / "qa_gate.py"), "--",
                        str(EP / "compiled.json"), str(QA)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [l for l in r.stdout.splitlines() if l.startswith("STAGE2")]
    print("\n".join(lines[-90:]))
    return r.returncode


def animatic():
    """Gate-0.5 animatic: 360x640 @ 15 fps (every 2nd frame), native animation render in 300-frame chunks,
    one fresh Blender process per chunk -> qa/gate05_animatic.mp4 (+ master mix, ASS captions) and a 1080x1920 shot-29 check."""
    sys.path.insert(0, str(ROOT))
    from engine.render_helpers import chunks, wake_lock
    total, out = story()["render_specs"]["total_frames"], QA / "gate05_anim_frames"
    with wake_lock():
        for a, b in chunks(0, total - 1):
            print(f"CHUNK {a}-{b}", flush=True)
            blender({"mode": "chunk", "start": a - a % 2, "end": b, "step": 2, "out": str(out), "res": [360, 640], "samples": 10})
    subs = str(SUBS).replace("\\", "/").replace(":", "\\:")
    fonts = str(ROOT / "assets" / "fonts").replace("\\", "/").replace(":", "\\:")
    lst = out / "frames.txt"
    lst.write_text("".join(f"file 'f{f:05d}.png'\nduration {1 / 15}\n" for f in range(0, total, 2)), encoding="utf-8")
    ff("-f", "concat", "-safe", 0, "-i", lst, "-i", MIX, "-vf", f"fps=15,ass='{subs}':fontsdir='{fonts}'",
       "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", 23, "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", QA / "gate05_animatic.mp4")
    render_frames([3091], QA / "gate05", samples=10)
    ff("-i", QA / "gate05" / "f03091.png", "-q:v", 2, QA / "gate05_s29_f3091_1080x1920.jpg")
    print("ANIMATIC", QA / "gate05_animatic.mp4")


def full():
    sys.path.insert(0, str(ROOT))
    from engine.render_helpers import chunks, wake_lock
    total = story()["render_specs"]["total_frames"]
    with wake_lock():
        for a, b in chunks(0, total - 1):             # 300 frames per fresh Blender process
            print(f"CHUNK {a}-{b}", flush=True)
            blender({"mode": "chunk", "start": a, "end": b, "out": str(FRAMES), "pct": 100, "samples": 10})
    FINAL.parent.mkdir(exist_ok=True)
    subs = str(SUBS).replace("\\", "/").replace(":", "\\:")
    fonts = str(ROOT / "assets" / "fonts").replace("\\", "/").replace(":", "\\:")
    ff("-framerate", 30, "-start_number", 0, "-i", FRAMES / "f%05d.png", "-i", MIX,
       "-vf", f"ass='{subs}':fontsdir='{fonts}'", "-map", "0:v", "-map", "1:a",
       "-c:v", "libx264", "-crf", 18, "-preset", "medium", "-pix_fmt", "yuv420p",
       "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
       "-c:a", "aac", "-b:a", "192k", "-ar", 48000, "-shortest", "-movflags", "+faststart", FINAL)
    shots = story()["shots"]
    picks = [shots[round(i * (len(shots) - 1) / 11)] for i in range(12)]
    tile([FRAMES / f"f{(s['start_frame'] + s['end_frame']) // 2:05d}.png" for s in picks], QA / "contact_sheet_12.jpg", 4, 270, 480)
    print("FINAL", FINAL)


if __name__ == "__main__":
    if IN_BLENDER:
        _bl_main()
    else:
        {"sheet": sheet, "gate05": gate05, "gate05quad": lambda: gate05(strip=False), "full": full, "stage2": stage2, "animatic": animatic}[sys.argv[1]]()
