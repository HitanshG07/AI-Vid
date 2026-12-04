"""Blender-side render worker (called by render_helpers via `blender -b scene.blend --python _bl_render.py -- <json>`).
json: {"mode": "frames"|"anim"|"plan"|"gate", "out": dir, "pct": int, "samples": int, "frames": [..], "start": a, "end": b}
gate: engine.qa_gate.check(step) -> out/qa_gate.json; exit 3 when any unallowed issue exists.
"""
import json
import os
import sys

import bpy

args = json.loads(sys.argv[sys.argv.index("--") + 1])
sc = bpy.context.scene
os.makedirs(args["out"], exist_ok=True)

if args["mode"] == "plan":
    ms = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    plan = [{"shot": i + 1, "camera": m.camera.name, "start": m.frame,
             "end": (ms[i + 1].frame - 1) if i + 1 < len(ms) else sc.frame_end} for i, m in enumerate(ms)]
    if not plan:
        plan = [{"shot": 1, "camera": sc.camera.name, "start": sc.frame_start, "end": sc.frame_end}]
    with open(os.path.join(args["out"], "shot_plan.json"), "w") as f:
        json.dump(plan, f, indent=1)
    sys.exit(0)

if args["mode"] == "gate":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from engine import qa_gate
    issues = qa_gate.check(step=args.get("step", 1), occlusion=args.get("occlusion", True))
    lines = qa_gate.summarize(issues)
    with open(os.path.join(args["out"], "qa_gate.json"), "w") as f:
        json.dump({"count": len(issues), "summary": lines}, f, indent=1)
    print("QA_GATE", len(issues))
    for line in lines:
        print("QA_GATE_ISSUE", line)
    sys.stdout.flush()
    os._exit(3 if issues else 0)

sc.render.resolution_percentage = args.get("pct", 100)
sc.eevee.taa_render_samples = args.get("samples", 16)
sc.cycles.samples = args.get("samples", 16)
sc.render.use_motion_blur = False                  # never ghost-smear across hard cuts
if args.get("engine") == "EEVEE":
    sc.render.engine = "BLENDER_EEVEE_NEXT"
elif args.get("engine") == "CYCLES" or sc.render.engine == "CYCLES":            # V7.3 scenes: keep Cycles, re-enable the OptiX GPU on this machine
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from engine.lighting_helpers import use_optix
    if not use_optix(sc):
        sc.render.engine = "BLENDER_EEVEE_NEXT"
else:
    sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.compression = 0
sc.render.use_persistent_data = True

if args["mode"] == "frames":
    for fr in args["frames"]:
        sc.frame_set(fr)
        sc.render.filepath = os.path.join(args["out"], f"f{fr:05d}.png")
        bpy.ops.render.render(write_still=True)
elif args.get("skip_existing"):                    # crash-resume: render only frames missing on disk
    for fr in range(args.get("start", sc.frame_start), args.get("end", sc.frame_end) + 1):
        path = os.path.join(args["out"], f"f{fr:05d}.png")
        if os.path.exists(path) and os.path.getsize(path) > 1024:
            continue
        sc.frame_set(fr)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
else:
    sc.frame_start = args.get("start", sc.frame_start)
    sc.frame_end = args.get("end", sc.frame_end)
    sc.render.filepath = os.path.join(args["out"], "f#####")   # -> f00000.png ...
    bpy.ops.render.render(animation=True)
