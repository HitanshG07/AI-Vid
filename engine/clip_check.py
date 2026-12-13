"""Self-collision sweep of every acting clip on a Starter rig (run in Blender 5.2.5):
    blender -b --factory-startup --python engine/clip_check.py
Same vertex/OBB test as Stage 2 (engine/qa_gate.self_depth vs the rig's rest baseline + SELF_TOL), every frame of each
clip. Prints CLIP_FAIL <clip> <frame> <pair> <depth> and exits 3 on any failure, else CLIPS_OK."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import anim_library as al, qa_gate as qg, rig_helpers as rig  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bad = 0
for name in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(al.CLIPS)):
    a = rig.spawn_rig("T", "Blocky")
    base = qg.rest_baseline(a)
    spec = al.CLIPS[name]
    st = al.push_clip(a, name, 0)
    n = spec["loop"] if "loop" in spec else al.snap_length(spec)
    worst = {}
    for f in range(0, n + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        parts = qg._parts(a)
        pts = {p: qg._world_verts(o, dg) for p, o in parts.items()}
        for p1, p2 in qg.SELF_PAIRS:
            d = qg.self_depth(a, p1, pts[p1], p2, pts[p2]) - base.get((p1, p2), 0.0)
            if d > worst.get((p1, p2), (-1, 0))[0]:
                worst[(p1, p2)] = (d, f)
    for (p1, p2), (d, f) in worst.items():
        if d > qg.SELF_TOL:
            bad += 1
            print(f"CLIP_FAIL {name} f{f} {p1} in {p2} {d:.2f}")
    bpy.data.objects.remove(a, do_unlink=True)
    for o in [o for o in bpy.data.objects if o.name.startswith("T_") or o.users == 0]:
        bpy.data.objects.remove(o, do_unlink=True)
print("CLIPS_OK" if not bad else f"CLIPS_REJECT {bad}")
sys.stdout.flush()
os._exit(3 if bad else 0)
