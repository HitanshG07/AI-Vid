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


def _dedup_glb_anims(glb_path: Path) -> int:
    """Losslessly remove redundant consecutive identical animation samples from a SCENE-sampled GLB."""
    import struct
    import numpy as np
    raw = glb_path.read_bytes()
    magic, ver, _ = struct.unpack("<III", raw[:12])
    jlen, jtype = struct.unpack("<II", raw[12:20])
    g = json.loads(raw[20:20 + jlen])
    if not g.get("animations"):
        return len(raw)
    blen, btype = struct.unpack("<II", raw[20 + jlen:28 + jlen])
    bin_in = raw[28 + jlen:28 + jlen + blen]
    bvs, accs = g["bufferViews"], g["accessors"]
    anim = g["animations"][0]

    # Collect bufferViews used exclusively by animation samplers
    anim_accs = {s["input"] for s in anim["samplers"]} | {s["output"] for s in anim["samplers"]}
    anim_bvs = {accs[ai]["bufferView"] for ai in anim_accs}
    other_accs = [ai for ai, a in enumerate(accs) if ai not in anim_accs and "bufferView" in a]
    if any(accs[ai]["bufferView"] in anim_bvs for ai in other_accs):
        return len(raw)

    # Rebuild BIN: keep non-anim bufferViews intact, replace anim bufferViews with deduplicated data
    bv_map = {}
    new_bvs = []
    chunks = []
    cur_off = 0

    def add_chunk(data: bytes) -> int:
        nonlocal cur_off
        idx = len(new_bvs)
        pad = (-len(data)) % 4
        chunks.append(data + b"\x00" * pad)
        new_bvs.append({"buffer": 0, "byteOffset": cur_off, "byteLength": len(data)})
        cur_off += len(data) + pad
        return idx

    for idx, bv in enumerate(bvs):
        if idx in anim_bvs:
            continue
        o0 = bv.get("byteOffset", 0)
        d = bin_in[o0:o0 + bv["byteLength"]]
        nb = add_chunk(d)
        if "target" in bv:
            new_bvs[nb]["target"] = bv["target"]
        if "byteStride" in bv:
            new_bvs[nb]["byteStride"] = bv["byteStride"]
        bv_map[idx] = nb

    for ai, acc in enumerate(accs):
        if ai not in anim_accs and "bufferView" in acc:
            acc["bufferView"] = bv_map[acc["bufferView"]]

    # Deduplicate each sampler's (input, output)
    new_accs = [a for ai, a in enumerate(accs) if ai not in anim_accs]
    acc_remap = {ai: ni for ni, ai in enumerate(i for i in range(len(accs)) if i not in anim_accs)}
    comps_map = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    for s in anim["samplers"]:
        ia, oa = accs[s["input"]], accs[s["output"]]
        ibv, obv = bvs[ia["bufferView"]], bvs[oa["bufferView"]]
        t_arr = np.frombuffer(bin_in, dtype=np.float32, count=ia["count"],
                              offset=ibv.get("byteOffset", 0) + ia.get("byteOffset", 0))
        oc = comps_map[oa["type"]]
        v_arr = np.frombuffer(bin_in, dtype=np.float32, count=oa["count"] * oc,
                              offset=obv.get("byteOffset", 0) + oa.get("byteOffset", 0)).reshape(oa["count"], oc)
        n = len(v_arr)
        if n > 2:
            diff = np.any(np.abs(v_arr[1:] - v_arr[:-1]) > 1e-6, axis=1)
            keep = np.zeros(n, dtype=bool)
            keep[0] = True
            keep[-1] = True
            keep[1:] |= diff
            keep[:-1] |= diff
            t_out = np.ascontiguousarray(t_arr[keep], dtype=np.float32)
            v_out = np.ascontiguousarray(v_arr[keep], dtype=np.float32)
        else:
            t_out, v_out = t_arr, v_arr
        ibv_new = add_chunk(t_out.tobytes())
        obv_new = add_chunk(v_out.tobytes())
        s["input"] = len(new_accs)
        new_accs.append({"bufferView": ibv_new, "componentType": 5126, "count": len(t_out), "type": "SCALAR",
                         "min": [float(t_out[0])], "max": [float(t_out[-1])]})
        s["output"] = len(new_accs)
        new_accs.append({"bufferView": obv_new, "componentType": 5126, "count": len(v_out), "type": oa["type"]})

    # Remap mesh / skin accessors
    for m in g.get("meshes", []):
        for p in m.get("primitives", []):
            if "indices" in p:
                p["indices"] = acc_remap[p["indices"]]
            for k in list(p.get("attributes", {})):
                p["attributes"][k] = acc_remap[p["attributes"][k]]
    for sk in g.get("skins", []):
        if "inverseBindMatrices" in sk:
            sk["inverseBindMatrices"] = acc_remap[sk["inverseBindMatrices"]]

    g["bufferViews"] = new_bvs
    g["accessors"] = new_accs
    bin_bytes = b"".join(chunks)
    g["buffers"] = [{"byteLength": len(bin_bytes)}]
    j_bytes = json.dumps(g, separators=(",", ":")).encode("utf-8")
    j_pad = (-len(j_bytes)) % 4
    j_bytes += b" " * j_pad
    total_len = 12 + 8 + len(j_bytes) + 8 + len(bin_bytes)
    out = struct.pack("<III", magic, ver, total_len) + struct.pack("<II", len(j_bytes), jtype) + j_bytes + \
        struct.pack("<II", len(bin_bytes), btype) + bin_bytes
    glb_path.write_bytes(out)
    return len(out)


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
    if size > 20_000_000:
        size = _dedup_glb_anims(glb_path)
    if size > GLB_LIMIT:
        gltf_export(glb_path, export_draco_mesh_compression_enable=True)
        size = _dedup_glb_anims(glb_path)
    tl = ctx.timeline
    faces = {}
    for name, tr in ctx.rigs["face_tracks"].items():
        faces[name] = {"mesh": tr["mesh"], "material": tr["material"],
                       "keys": [[k[0], *gltf_uv_offset(k[1], k[2]), k[3]] for k in tr["keys"]]}
    vfx_cues = []
    for s in tl.shots:
        vc = s.spec.get("vfx_cue")
        if not vc:
            continue
        k = s.spec.get("kit") or ctx.story["set"]["kit"]
        ox, oy, _oz = ctx.set.get("kit_offsets", {}).get(k, (0.0, 0.0, 0.0))
        entry = dict(vc)
        entry["shot"] = s.id
        entry["f0"] = s.f0
        entry["f1"] = s.f1
        if "hit_word" in entry:
            hw = int(entry["hit_word"])
            entry["hit_frame"] = max(s.f0, min(s.f1, int(round(tl.words[hw].start * tl.fps))))
        elif "hit_frac" in entry:
            entry["hit_frame"] = s.f0 + int(round((s.f1 - s.f0) * float(entry["hit_frac"])))
        elif "hit_frame" not in entry:
            entry["hit_frame"] = s.f0 + int(round((s.f1 - s.f0) * 0.42))
        if "target_pos" in entry:
            tp = entry["target_pos"]
            entry["target_pos"] = to_three((tp[0] + ox, tp[1] + oy, tp[2]))
        vfx_cues.append(entry)

    kits_manifest = None
    if len(ctx.set.get("kits", {})) > 1:
        kits_manifest = {
            kname: {
                "env": kdata["env"],
                "lights": kdata["lights"],
                "lamps": [to_three(p) for p in kdata.get("lamps", [])],
                "shadow_lights": [n for n in kdata["lights"] if bpy.data.objects[n].get("v12_shadow")],
            }
            for kname, kdata in ctx.set["kits"].items()
        }

    m = {
        "format": "studverse_v12v2", "episode": ctx.story["episode_id"], "fps": tl.fps,
        "total_frames": tl.total_frames, "duration": round(tl.duration, 3), "resolution": [1080, 1920],
        "glb": glb_path.name, "glb_bytes": size,
        "atlas": {"cols": ATLAS_COLS, "rows": ATLAS_ROWS},
        "camera": {"layout": "px py pz qx qy qz qw vfov_deg focus_dist fstop", "frames": camera_track(ctx)},
        "shots": [{"id": s.id, "f0": s.f0, "f1": s.f1, "preset": s.spec.get("preset", "world"), "subject": s.spec["subject"],
                   "kit": s.spec.get("kit") or ctx.story["set"]["kit"],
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
    if kits_manifest:
        m["kits"] = kits_manifest
    if vfx_cues:
        m["vfx_cues"] = vfx_cues
    manifest_path.write_text(json.dumps(m), encoding="utf-8")
    return {"glb_bytes": size, "ok": size <= GLB_LIMIT}
