"""Gate 0.5 - look-dev preview BEFORE any full render (venvs/audio_cpu python; drives Blender). ~1-3 min.
    python pipeline/gate05_preview.py stories/<dir>            -> qa/gate05_* + qa/gate05_pending.json
    python pipeline/gate05_preview.py approve stories/<dir>    -> qa/gate05_approved.json (ONLY on the owner's word)

qa/gate05_lookdev_quad.jpg   2x2 @ 720x1280, EEVEE 16 spp: cast lineup | tight close-up | wide shot | prop + 96 pt subtitle
qa/gate05_motion_strip.jpg   6 frames (step 5) from a speaking close-up + 6 from a walk/run shot
qa/gate05_audio_10s.wav      10 s of the real master mix covering both voices + BGM + SFX
qa/gate05_stats.json         LUFS / true peak of the clip, voice-vs-beds separation, WPM, chosen shots
render_episode.py refuses to run until qa/gate05_approved.json matches the current story.json + scene.blend hashes.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline"))
from engine import BLENDER_ARGS, BLENDER_EXE  # noqa: E402

BL = r'''
import bpy, json, sys, math
sys.path.insert(0, r"%(root)s")
from mathutils import Vector
from engine import rig_helpers as rig
a = json.loads(sys.argv[sys.argv.index("--") + 1])
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 16
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, a["pct"]
sc.render.use_motion_blur = False
sc.render.image_settings.file_format = "PNG"
def shoot(frame, cam, path):
    sc.frame_set(frame); sc.camera = bpy.data.objects[cam]
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
for job in a["stills"]:
    shoot(job["frame"], job["cam"], job["out"])
for job in a["strip"]:
    shoot(job["frame"], job["cam"], job["out"])
# cast lineup: leads side by side on an open mark, facing a fresh 50 mm camera (scene is not saved)
leads = [o for o in bpy.data.objects if o.type == "ARMATURE" and "head_lo" in o and not o.name.startswith("Extra")]
sc.frame_set(a["lineup_frame"])
base = bpy.data.objects["MK_" + a["lineup_mark"]].matrix_world.translation
for i, arm in enumerate(leads):
    if arm.animation_data:
        arm.animation_data.action = None
    arm.location = base + Vector(((i - (len(leads) - 1) / 2) * 5.0, 0, 0)); arm.rotation_euler = (0, 0, math.pi)
bpy.context.view_layer.update()
for arm in leads:                                   # rest on the floor after the root keys were dropped
    rig.plant_on_ground(arm)
cd = bpy.data.cameras.new("Lineup"); cd.lens = 50; cd.sensor_fit = "VERTICAL"; cd.sensor_height = 36
cam = bpy.data.objects.new("Lineup", cd); sc.collection.objects.link(cam)
tgt = base + Vector((0, 0, 3.0)); cam.location = base + Vector((0, -17.0, 4.0))
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
shoot(a["lineup_frame"], "Lineup", a["lineup_out"])
print("GATE05_RENDER_OK"); sys.stdout.flush()
'''


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pick(comp, man):
    shots = comp["shots"]
    close = next(s for s in shots if s["type"] == "close_up" and s.get("audio"))
    wide = next(s for s in shots if s["type"].startswith("wide"))
    prop = next((s for s in shots if s.get("prop") and s.get("audio")), next(s for s in shots if s.get("audio")))
    walk = next((s for s in shots if any(c in ("walk_confident", "panic_run", "tiptoe_sneak") for c in s["acting"])), wide)
    return close, wide, prop, walk


def audio_window(comp, sec=10.0, fps=30):
    """10 s window with both speakers and the most SFX cues."""
    best, best_t = -1, 0.0
    for s in comp["shots"]:
        t0 = s["start"] / fps
        win = [x for x in comp["shots"] if t0 <= x["start"] / fps < t0 + sec]
        spk = {x["speaker"] for x in win if x.get("speaker")}
        score = 10 * len(spk) + sum(len(x.get("sfx", [])) for x in win)
        if t0 + sec <= comp["frames"] / fps and score > best:
            best, best_t = score, t0
    return best_t


def main(story_dir):
    import cv2
    import numpy as np
    import finish_video as fv
    d = Path(story_dir).resolve()
    qa, out = d / "qa", d / "output"
    comp = json.loads((d / "compiled.json").read_text(encoding="utf-8"))
    man = json.loads((d / "audio" / "audio_manifest.json").read_text(encoding="utf-8"))
    close, wide, prop, walk = pick(comp, man)
    mid = lambda s: (s["start"] + s["end"]) // 2                              # noqa: E731
    tmp = out / "gate05"; tmp.mkdir(parents=True, exist_ok=True)
    stills = [{"frame": mid(s), "cam": f"Cam{s['index']:02d}", "out": str(tmp / f"{k}.png")}
              for k, s in (("close", close), ("wide", wide), ("prop", prop))]
    strip = [{"frame": min(s["end"], s["start"] + 2 + 5 * i), "cam": f"Cam{s['index']:02d}", "out": str(tmp / f"{k}{i}.png")}
             for k, s in (("c", close), ("w", walk)) for i in range(6)]
    args = {"pct": 67, "stills": stills, "strip": strip, "lineup_frame": 0, "lineup_mark": "yard_center",
            "lineup_out": str(tmp / "lineup.png")}
    script = tmp / "_gate05_bl.py"; script.write_text(BL % {"root": str(ROOT)}, encoding="utf-8")
    r = subprocess.run([BLENDER_EXE, *BLENDER_ARGS, "-b", str(d / "scene.blend"), "--python", str(script), "--",
                        json.dumps(args)], capture_output=True, text=True)
    if "GATE05_RENDER_OK" not in r.stdout:
        sys.exit(f"GATE05_FAIL render\n{(r.stdout + r.stderr)[-2500:]}")
    master, stats = fv.mix(d)                                                   # real 5-bus master + stems
    subs = out / "subs.ass"
    fv.build_subs(d, comp, subs)
    t_sub = (prop["audio"]["start"] / 30) + 0.35                               # a caption card is on screen here
    prop_sub = tmp / "prop_sub.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", "0.1", "-i", str(tmp / "prop.png"), "-vf",
                    f"scale=1080:1920,setpts=PTS+{t_sub:.3f}/TB,subtitles={subs.name}", "-frames:v", "1", str(prop_sub)],
                   check=True, cwd=out)
    W, H = 720, 1280

    def tile(p, label):
        im = cv2.resize(cv2.imread(str(p)), (W, H))
        cv2.rectangle(im, (0, 0), (W, 54), (20, 20, 20), -1)
        cv2.putText(im, label, (14, 38), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
        return im
    quad = np.vstack([np.hstack([tile(tmp / "lineup.png", "CAST LINEUP"),
                                 tile(tmp / "close.png", f"CLOSE-UP shot {close['index']}")]),
                      np.hstack([tile(tmp / "wide.png", f"WIDE shot {wide['index']}"),
                                 tile(prop_sub, f"PROP + 96pt SUB shot {prop['index']}")])])
    cv2.imwrite(str(qa / "gate05_lookdev_quad.jpg"), quad, [cv2.IMWRITE_JPEG_QUALITY, 92])
    sw, sh = 360, 640
    rows = [np.hstack([cv2.resize(cv2.imread(str(tmp / f"{k}{i}.png")), (sw, sh)) for i in range(6)]) for k in ("c", "w")]
    cv2.imwrite(str(qa / "gate05_motion_strip.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 90])
    t0 = audio_window(comp)
    clip = qa / "gate05_audio_10s.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.3f}", "-t", "10", "-i", str(master), "-c:a", "pcm_s16le",
                    str(clip)], check=True)
    import soundfile as sf
    seg = lambda p: sf.read(str(p), always_2d=True, start=int(t0 * fv.SR), stop=int((t0 + 10) * fv.SR))[0]  # noqa: E731
    clip_lufs, clip_tp = fv.measure(sf.read(str(clip), always_2d=True)[0].astype("float32"))
    vo_lufs, beds_lufs = fv.measure(seg(out / "voice_stem.wav"))[0], fv.measure(seg(out / "bgm_stem.wav"))[0]
    rep = {"clip_start_s": round(t0, 2), "clip_lufs": clip_lufs, "clip_true_peak": clip_tp,
           "voice_lufs_window": vo_lufs, "beds_lufs_window": beds_lufs, "voice_over_beds_db": round(vo_lufs - beds_lufs, 1),
           "wpm": man.get("wpm"), "master": {k: v for k, v in stats.items() if "loudnorm" not in k},
           "shots": {"close": close["index"], "wide": wide["index"], "prop": prop["index"], "walk": walk["index"]}}
    (qa / "gate05_stats.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    (qa / "gate05_pending.json").write_text(json.dumps({
        "approved": False, "story_sha256": sha(d / "story.json"), "scene_sha256": sha(d / "scene.blend"),
        "previews": {p: sha(qa / p) for p in ("gate05_lookdev_quad.jpg", "gate05_motion_strip.jpg", "gate05_audio_10s.wav")}},
        indent=1), encoding="utf-8")
    print(f"GATE05_READY {qa} | clip {clip_lufs} LUFS TP {clip_tp} | VO over beds {rep['voice_over_beds_db']} dB | "
          f"{rep['wpm']} WPM - waiting for the owner's look-dev approval")


def approve(story_dir):
    d = Path(story_dir).resolve()
    p = json.loads((d / "qa" / "gate05_pending.json").read_text(encoding="utf-8"))
    if p["story_sha256"] != sha(d / "story.json") or p["scene_sha256"] != sha(d / "scene.blend"):
        sys.exit("GATE05_APPROVE_FAIL story.json/scene.blend changed since the preview - re-run the preview")
    (d / "qa" / "gate05_approved.json").write_text(json.dumps({**p, "approved": True}, indent=1), encoding="utf-8")
    print("GATE05_APPROVED")


def require_approved(d):
    """Fail-closed guard used by render_episode.py."""
    p = Path(d) / "qa" / "gate05_approved.json"
    if not p.exists():
        sys.exit("RENDER_BLOCKED no qa/gate05_approved.json - run pipeline/gate05_preview.py and get the owner's approval")
    g = json.loads(p.read_text(encoding="utf-8"))
    if not g.get("approved") or g.get("story_sha256") != sha(Path(d) / "story.json") or \
            g.get("scene_sha256") != sha(Path(d) / "scene.blend"):
        sys.exit("RENDER_BLOCKED gate05 approval missing or stale (story.json/scene.blend changed) - re-run the preview")


if __name__ == "__main__":
    if sys.argv[1] == "approve":
        approve(sys.argv[2])
    else:
        main(sys.argv[1])
