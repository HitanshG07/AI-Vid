"""Quick contact sheet (inside Blender): one mid frame per shot at low res.
    blender -b scene.blend --python engine/contact_sheet.py -- compiled.json out_dir [pct] [samples]"""
import json
import os
import sys

import bpy

a = sys.argv[sys.argv.index("--") + 1:]
C = json.load(open(a[0], encoding="utf-8"))
out = a[1]; pct = int(a[2]) if len(a) > 2 else 20; spp = int(a[3]) if len(a) > 3 else 8
os.makedirs(out, exist_ok=True)
sc = bpy.context.scene
sc.render.resolution_percentage = pct; sc.eevee.taa_render_samples = spp
for s in C["shots"]:
    f = (s["start"] + s["end"]) // 2
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, f"shot{s['index']:02d}.png")
    bpy.ops.render.render(write_still=True)
print("SHEET_FRAMES_OK", len(C["shots"]))
