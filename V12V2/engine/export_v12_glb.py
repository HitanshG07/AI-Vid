"""GLB + manifest export. Resets every FaceDecal to atlas cell (0,0), exports one SCENE clip (cameras stripped,
lights kept as KHR_lights_punctual), enforces the 25 MB guard, writes manifest.json for render_v12.mjs."""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy  # type: ignore
from mathutils import Euler, Quaternion  # type: ignore

from . import camera_presets as cp
from .blender_compat import gltf_export
from .gltf_r6_rig_v12 import ATLAS_COLS, ATLAS_ROWS, gltf_uv_offset, set_face_cell

GLB_LIMIT = 25 * 1024 * 1024


def to_three(v):
    return [round(v[0], 5), round(v[2], 5), round(-v[1], 5)]


def quat_three(q):
    """Blender camera world quaternion -> three.js [x, y, z, w]. Camera-local axes are the same convention in both
    (look -Z, up +Y), so only the world basis changes: q_t = q_C * q_b with C = -90 deg about X (Z-up -> Y-up)."""
    t = Quaternion((1, 0, 0), -math.pi / 2) @ q
    return [round(t.x, 6), round(t.y, 6), round(t.z, 6), round(t.w, 6)]


def camera_track(ctx):
    out = []
    for f in range(ctx.timeline.total_frames):
        c = ctx.cam["track"][f]
        q = Euler(cp.look_rotation(c["pos"], c["aim"], c["roll"])).to_quaternion()
        out.append(to_three(c["pos"]) + quat_three(q) + [round(cp.vfov_deg(c["focal"]), 4), round(c["focus"], 3),
                                                       c["fstop"] or 0])
    return out


def export(ctx, glb_path: Path, manifest_path: Path, audio=None):
    for o in bpy.data.objects:
        if o.name.startswith("FaceDecal_"):
            set_face_cell(o, 0, 0)                                  # UV reset before export
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 0, ctx.timeline.total_frames - 1
    scene.frame_set(0)
    glb_path.parent.mkdir(parents=True, exist_ok=True)
    gltf_export(glb_path)
    size = glb_path.stat().st_size
    tl = ctx.timeline
    faces = {}
    for name, tr in ctx.rigs["face_tracks"].items():
        faces[name] = {"mesh": tr["mesh"], "material": tr["material"],
                       "keys": [[k[0], *gltf_uv_offset(k[1], k[2]), k[3]] for k in tr["keys"]]}
    m = {
        "format": "studverse_v12v2", "episode": ctx.story["episode_id"], "fps": tl.fps,
        "total_frames": tl.total_frames, "duration": round(tl.duration, 3), "resolution": [1080, 1920],
        "glb": glb_path.name, "glb_bytes": size,
        "atlas": {"cols": ATLAS_COLS, "rows": ATLAS_ROWS},
        "camera": {"layout": "px py pz qx qy qz qw vfov_deg focus_dist fstop", "frames": camera_track(ctx)},
        "shots": [{"id": s.id, "f0": s.f0, "f1": s.f1, "preset": s.spec.get("preset", "world"), "subject": s.spec["subject"],
                   "narration": s.narration, "occlusion": ctx.cam["occlusion"].get(s.id),
                   "move": s.spec.get("move", "push_in"),
                   "transition": s.spec.get("transition_in"), "grade": s.spec.get("grade", "none"),
                   "fog": s.spec.get("fog")} for s in tl.shots],
        "words": [[w.text, w.start, w.end] for w in tl.words],
        "faces": faces,
        "footfalls": ctx.rigs.get("footfalls", {}),
        "ground_z": ctx.rigs["ground_z"],
        "lamps": [to_three(p) for p in ctx.set.get("lamps", [])],
        "env": ctx.set["env"],
        "shadow_lights": [n for n in ctx.set["lights"] if bpy.data.objects[n].get("v12_shadow")],
        "post": ctx.story.get("post", {"bloom": {"strength": 0.22, "radius": 0.4, "threshold": 0.9},
                                       "grade": {"sat": 1.25, "con": 1.26, "pivot": 0.16, "split": 0.6},
                                       "vignette": 0.28, "grain": 0.0}),
        "audio": audio,
    }
    manifest_path.write_text(json.dumps(m), encoding="utf-8")
    return {"glb_bytes": size, "ok": size <= GLB_LIMIT}
