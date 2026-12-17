"""Cycles reference stills for calibration (inside Blender):
  blender -b <ep>/build/scene.blend --python cycles_frames.py -- <ep> <out_dir> <frames csv> <samples>
Matches render_v12 --mode calibration: AgX, exposure 0, 540x960, no fog/bloom/vignette, face cells per frame.
Also writes rain.json (rain layer z per frame) next to the stills."""
import json
import sys
from pathlib import Path

import bpy  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.blender_compat import set_agx, setup_cycles  # noqa: E402
from engine.gltf_r6_rig_v12 import ATLAS_COLS, ATLAS_ROWS, set_face_cell  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
ep, out, frames, samples = Path(argv[0]), Path(argv[1]), [int(x) for x in argv[2].split(",")], int(argv[3])
out.mkdir(parents=True, exist_ok=True)
M = json.loads((ep / "build" / "manifest.json").read_text())
sc = bpy.context.scene
setup_cycles(sc, samples=samples, gpu=True)
if len(argv) > 4:                       # optional light-transport depth (experiments; default = full GI)
    sc.cycles.max_bounces = int(argv[4])
    sc.cycles.diffuse_bounces = min(sc.cycles.diffuse_bounces, int(argv[4]))
set_agx(sc)
if len(argv) > 5 and argv[5] == 'standard':
    sc.view_settings.view_transform = 'Standard'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 540, 960, 100
sc.render.film_transparent = False
sc.render.image_settings.file_format = "PNG"
for o in sc.objects:
    if o.get("v12_vcone"):
        o.hide_render = True          # stylized light shafts are hidden in BOTH engines for parity
rain = {}
for f in frames:
    sc.frame_set(f)
    for tr in M["faces"].values():
        k = [x for x in tr["keys"] if x[0] <= f][-1]
        set_face_cell(bpy.data.objects[tr["mesh"]], round(k[1] * ATLAS_COLS), round(k[2] * ATLAS_ROWS))
    rain[f] = {o.name: round(o.matrix_world.translation.z, 4) for o in sc.objects if o.get("v12_rain")}
    sc.render.filepath = str(out / f"f{f:04d}.png")
    bpy.ops.render.render(write_still=True)
(out / "rain.json").write_text(json.dumps(rain))
print("CYCLES_OK", sc.cycles.device, len(frames))
