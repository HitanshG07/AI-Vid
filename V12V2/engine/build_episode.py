"""Episode orchestrator (runs inside Blender):

  blender -b --factory-startup --gpu-backend opengl --python V12V2/engine/build_episode.py -- <episode_dir>

Reads <ep>/story.json + <ep>/audio/words.json, runs the 4 layers, solves camera occlusion, bakes, saves
<ep>/build/scene.blend, exports <ep>/build/scene.glb + manifest.json + build_report.json.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402

from engine import export_v12_glb  # noqa: E402
from engine.layers import EpisodeContext  # noqa: E402
from engine.layers import layer_rig_anim as L2  # noqa: E402
from engine.layers import layer_set_lighting as L3  # noqa: E402
from engine.layers import layer_timing_camera as L1  # noqa: E402
from engine.layers import layer_vfx_props as L4  # noqa: E402
from engine.schema_v12 import build_timeline, load_json, load_words  # noqa: E402


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 30
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920


def build(ep_dir: Path):
    t0 = time.time()
    reset_scene()
    story = load_json(ep_dir / "story.json")
    words = load_words(ep_dir / "audio" / "words.json")
    tl = build_timeline(story, words)
    out = ep_dir / "build"
    out.mkdir(parents=True, exist_ok=True)
    ctx = EpisodeContext(story, tl, ep_dir, out)
    log = {}
    L3.build(ctx)
    log["set_s"] = round(time.time() - t0, 1)
    L2.build(ctx)
    L4.build(ctx)
    L1.build(ctx)
    samples = L2.sample_timeline(ctx)
    L2.bake(ctx, samples)
    L4.bake(ctx, samples)
    log["bake_s"] = round(time.time() - t0, 1)
    failures = L1.solve(ctx)
    if any(v != (0, 0, 0) for v in ctx.cam["variants"].values()):
        # 'camera' gaze depends on the lens: re-bake heads against the solved track
        samples = L2.sample_timeline(ctx)
        L2.bake(ctx, samples)
        L4.bake(ctx, samples)
    L1.write(ctx)
    log["solve_s"] = round(time.time() - t0, 1)
    # baked light probe at the actors' mean mark, head height (bounce light + sky occlusion for the rasterizer)
    from engine import light_probe
    if len(ctx.set.get("kits", {})) > 1:
        from engine.layers.layer_set_lighting import HDRI_DIR, blurred_hdri
        nt = bpy.context.scene.world.node_tree
        envs = [nd for nd in nt.nodes if nd.type == "TEX_ENVIRONMENT"]
        bgs = [nd for nd in nt.nodes if nd.type == "BACKGROUND"]
        maps = [nd for nd in nt.nodes if nd.type == "MAPPING"]
        for kname, kdata in ctx.set["kits"].items():
            wc = kdata["world_cfg"]
            if len(envs) >= 2:
                envs[0].image = bpy.data.images.load(str(HDRI_DIR / f"{wc['hdri']}.exr"), check_existing=True)
                envs[1].image = bpy.data.images.load(str(blurred_hdri(wc["hdri"])), check_existing=True)
            for b in bgs:
                b.inputs["Strength"].default_value = wc["strength"]
            for mp in maps:
                mp.inputs["Rotation"].default_value = (0, 0, __import__("math").radians(wc["rotation"]))
            # Activate only this kit's lights for the probe bake
            klights = set(kdata["lights"])
            hidden_l = []
            for o in bpy.context.scene.objects:
                if o.type == "LIGHT" and o.name not in klights and not o.hide_render:
                    o.hide_render = True
                    hidden_l.append(o)
            used = {sh.spec.get("actors", {}).get(n, {}).get("mark")
                    for sh in tl.shots if (sh.spec.get("kit") or story["set"]["kit"]) == kname for n in story["cast"]} - {None}
            pts = [kdata["marks"][m] for m in used if m in kdata["marks"]]
            if not pts:
                ox, oy, _oz = ctx.set["kit_offsets"][kname]
                pts = [(ox, oy, ctx.set["ground_z"], 0)]
            probe_pt = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), ctx.set["ground_z"] + 4.5)
            pname = f"probe_{kname}.exr"
            light_probe.bake(ctx, probe_pt, out / pname)
            kdata["env"]["probe"] = pname
            for o in hidden_l:
                o.hide_render = False
        ctx.set["env"]["probe"] = ctx.set["kits"][story["set"]["kit"]]["env"]["probe"]
    else:
        used = {sh.spec.get("actors", {}).get(n, {}).get("mark") for sh in tl.shots for n in story["cast"]} - {None}
        pts = [ctx.set["marks"][m] for m in used] or [(0, 0, ctx.set["ground_z"], 0)]
        probe_pt = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), ctx.set["ground_z"] + 4.5)
        light_probe.bake(ctx, probe_pt, out / "probe.exr")
        ctx.set["env"]["probe"] = "probe.exr"
    log["probe_s"] = round(time.time() - t0, 1)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, tl.total_frames - 1
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"))
    audio = story.get("audio", {}).get("master")
    res = export_v12_glb.export(ctx, out / "scene.glb", out / "manifest.json", audio=audio)
    log["export_s"] = round(time.time() - t0, 1)
    rep = {"episode": story["episode_id"], "frames": tl.total_frames, "duration": round(tl.duration, 2),
           "glb_bytes": res["glb_bytes"], "glb_ok": res["ok"], "camera_variants": ctx.cam["variants"],
           "occlusion": ctx.cam["occlusion"], "failures": failures, "timing": log,
           "holding": {k: sorted(v) for k, v in ctx.vfx["holding"].items()}}
    if not res["ok"]:
        rep["failures"].append({"layer": "export", "check": "glb_size", "value": res["glb_bytes"]})
    (out / "build_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print("[V12V2 BUILD]", json.dumps(rep))
    return rep


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build(Path(argv[0]).resolve())
