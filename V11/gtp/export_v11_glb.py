"""StudVerse V11.1 glTF-Native Blender 5.2.5 LTS -> glTF 2.0 (.glb) + v11_manifest.json exporter.

CLI (run inside Blender):
    blender -b ep.blend --python tools/export_v11_glb.py -- \
        --out_dir stories/ep.../v11_export \
        --compiled stories/ep.../compiled.json

V11.1 upgrades:
  1. Single unified scene animation clip (`export_animation_mode='SCENE'`,
     `export_anim_scene_split_object=False`) instead of hundreds of conflicting
     per-object clips.
  2. World-space baking of `TRACK_TO`, `FOLLOW_PATH`, `CHILD_OF`, and
     `COPY_TRANSFORMS` constraints on cameras and rig roots prior to export
     (restored cleanly afterward) so Three.js cameras never flip backward.
  3. Strips Blender studio lights by default (`--strip_lights` default True,
     optional `--keep_lights`) so Three.js V11.1 owns a single calibrated lighting rig.
  4. Normalizes `hdri_path` to clean repo-relative forward-slash paths
     (e.g. `assets/hdri/the_sky_is_on_fire_2k.exr`, never raw `C:\\...\\..\\..`)
     and exports `env_intensity`, `exposure_ev`, `key_light`, `face_tracks`
     (targeting `FaceDecalMat_*`), and `camera_cuts`.
"""
import argparse
import json
import math
import os
import posixpath
import re
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

try:
    from bpy_extras import anim_utils
except ImportError:
    anim_utils = None

REPO_ROOT = Path(__file__).resolve().parent.parent
BAKE_CONSTRAINT_TYPES = {"TRACK_TO", "FOLLOW_PATH", "CHILD_OF", "COPY_TRANSFORMS"}


# ---------------------------------------------------------------------------
# Blender 5.2 LTS + legacy action/fcurve helpers
# ---------------------------------------------------------------------------
def _iter_fcurves(action, id_owner=None):
    """Return all fcurves for an action in Blender 5.x (slotted channelbags) or 4.x."""
    if action is None:
        return []
    if hasattr(action, "slots") and anim_utils is not None:
        fcs = []
        seen = set()
        slots = []
        if id_owner is not None:
            ad = getattr(id_owner, "animation_data", None)
            if ad is not None and getattr(ad, "action_slot", None) is not None:
                slots.append(ad.action_slot)
        for s in action.slots:
            if s not in slots:
                slots.append(s)
        for slot in slots:
            try:
                cb = anim_utils.action_ensure_channelbag_for_slot(action, slot)
                if cb is not None:
                    for fc in cb.fcurves:
                        key = (fc.data_path, fc.array_index)
                        if key not in seen:
                            seen.add(key)
                            fcs.append(fc)
            except Exception:
                continue
        if fcs:
            return fcs
    if hasattr(action, "fcurves"):
        return list(action.fcurves)
    return []


def _iter_all_actions(id_owner):
    """Yield (action, frame_offset) for active action and all NLA strips on id_owner."""
    ad = getattr(id_owner, "animation_data", None)
    if ad is None:
        return
    if ad.action is not None:
        yield ad.action, 0.0
    for track in getattr(ad, "nla_tracks", ()):
        if getattr(track, "mute", False):
            continue
        for strip in getattr(track, "strips", ()):
            if getattr(strip, "mute", False):
                continue
            act = getattr(strip, "action", None)
            if act is not None:
                offset = float(strip.frame_start) - float(strip.action_frame_start)
                yield act, offset


def _rgb_to_hex(rgb):
    r = max(0, min(255, int(round(float(rgb[0]) * 255.0))))
    g = max(0, min(255, int(round(float(rgb[1]) * 255.0))))
    b = max(0, min(255, int(round(float(rgb[2]) * 255.0))))
    return f"#{r:02x}{g:02x}{b:02x}"


def _vec3(v):
    return [round(float(v[0]), 4), round(float(v[1]), 4), round(float(v[2]), 4)]


def normalize_repo_rel_path(raw_path, repo_root=None):
    """Normalize any Blender/Windows/relative path to clean repo-relative forward slashes.

    Examples:
      C:\\proj\\stories\\ep021\\..\\..\\assets\\hdri\\the_sky_is_on_fire_2k.exr
        -> assets/hdri/the_sky_is_on_fire_2k.exr
      //../../assets/hdri/golden_sunset.exr
        -> assets/hdri/golden_sunset.exr
    """
    if not raw_path or not isinstance(raw_path, str):
        return ""
    s = raw_path.strip()
    if not s:
        return ""
    if s.startswith("//"):
        try:
            s = bpy.path.abspath(s)
        except Exception:
            s = s[2:]

    # Convert Windows separators to forward slashes and collapse '..' segments
    s = s.replace("\\", "/")
    # Preserve drive letter only temporarily while collapsing '..'
    drive = ""
    if len(s) >= 2 and s[1] == ":":
        drive = s[:2]
        s = s[2:]
    collapsed = posixpath.normpath(s)
    if collapsed == ".":
        return ""

    # Prefer extracting from 'assets/' onward so paths are always portable
    lower = collapsed.lower()
    idx = lower.rfind("/assets/")
    if idx >= 0:
        return collapsed[idx + 1:]
    if lower.startswith("assets/"):
        return collapsed

    # Otherwise try relative to repo_root
    root = Path(repo_root or REPO_ROOT).resolve()
    full_candidate = Path(drive + collapsed) if drive else Path(collapsed)
    try:
        rel = full_candidate.resolve().relative_to(root)
        return str(rel).replace("\\", "/")
    except Exception:
        pass

    # Strip any remaining drive letters or leading ../
    cleaned = re.sub(r"^(?:\.\./)+", "", collapsed.lstrip("/"))
    return cleaned


# ---------------------------------------------------------------------------
# 1. Pre-export headless bmesh box / triplanar UV generator
# ---------------------------------------------------------------------------
def _find_box_image_nodes(mat):
    """Return list of ShaderNodeTexImage nodes with projection == 'BOX' in mat."""
    if not mat or not mat.use_nodes or not mat.node_tree:
        return []
    return [
        n for n in mat.node_tree.nodes
        if n.type == "TEX_IMAGE" and getattr(n, "projection", "FLAT") == "BOX"
    ]


def _extract_mapping_scale(img_node):
    """Inspect upstream ShaderNodeMapping for UV scale (defaults to 1, 1, 1)."""
    vec_in = img_node.inputs.get("Vector")
    if vec_in and vec_in.is_linked:
        src_node = vec_in.links[0].from_node
        if src_node.type == "MAPPING":
            sc = src_node.inputs.get("Scale")
            if sc is not None:
                v = sc.default_value
                return (
                    float(v[0]) if abs(v[0]) > 1e-6 else 1.0,
                    float(v[1]) if abs(v[1]) > 1e-6 else 1.0,
                    float(v[2]) if abs(v[2]) > 1e-6 else 1.0,
                )
    return (1.0, 1.0, 1.0)


def _rewire_box_material_to_uv(mat):
    """Convert BOX-projected image textures to FLAT UV projection for glTF 2.0."""
    box_nodes = _find_box_image_nodes(mat)
    if not box_nodes:
        return 0
    nt = mat.node_tree
    uv_coord = next((n for n in nt.nodes if n.type == "TEX_COORD"), None)
    if uv_coord is None:
        uv_coord = nt.nodes.new("ShaderNodeTexCoord")

    converted = 0
    for img_node in box_nodes:
        img_node.projection = "FLAT"
        vec_in = img_node.inputs.get("Vector")
        if vec_in is not None:
            if vec_in.is_linked:
                src_node = vec_in.links[0].from_node
                if src_node.type == "MAPPING":
                    m_in = src_node.inputs.get("Vector")
                    if m_in is not None:
                        for lk in list(m_in.links):
                            nt.links.remove(lk)
                        nt.links.new(uv_coord.outputs["UV"], m_in)
                    sc = src_node.inputs.get("Scale")
                    if sc is not None:
                        sc.default_value = (1.0, 1.0, 1.0)
                else:
                    for lk in list(vec_in.links):
                        nt.links.remove(lk)
                    nt.links.new(uv_coord.outputs["UV"], vec_in)
            else:
                nt.links.new(uv_coord.outputs["UV"], vec_in)
        converted += 1
    return converted


def _generate_triplanar_uvs_bmesh(obj, uv_scale=(1.0, 1.0, 1.0)):
    """Headless bmesh cube/triplanar UV projection (no Edit Mode or viewport required)."""
    mesh = obj.data
    if mesh is None or len(mesh.polygons) == 0:
        return False

    sx = abs(float(obj.scale.x)) * float(uv_scale[0])
    sy = abs(float(obj.scale.y)) * float(uv_scale[1])
    sz = abs(float(obj.scale.z)) * float(uv_scale[2])
    sx = sx if sx >= 1e-6 else 1.0
    sy = sy if sy >= 1e-6 else 1.0
    sz = sz if sz >= 1e-6 else 1.0

    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.verify()

        for face in bm.faces:
            n = face.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            if ax >= ay and ax >= az:
                for loop in face.loops:
                    co = loop.vert.co
                    loop[uv_layer].uv = (co.y * sy, co.z * sz)
            elif ay >= ax and ay >= az:
                for loop in face.loops:
                    co = loop.vert.co
                    loop[uv_layer].uv = (co.x * sx, co.z * sz)
            else:
                for loop in face.loops:
                    co = loop.vert.co
                    loop[uv_layer].uv = (co.x * sx, co.y * sy)

        bm.to_mesh(mesh)
        mesh.update()
        return True
    finally:
        bm.free()


def fix_box_projected_uvs(scene, default_uv_scale=1.0):
    """Scan all scene mesh objects for BOX-projected image textures and bake triplanar UVs."""
    fixed_objects = 0
    converted_nodes = 0
    box_mats = set()
    processed_meshes = {}

    for obj in scene.objects:
        if obj.type != "MESH" or obj.data is None:
            continue
        obj_box_scales = []
        for slot in obj.material_slots:
            mat = slot.material
            nodes = _find_box_image_nodes(mat)
            if nodes:
                box_mats.add(mat)
                obj_box_scales.append(_extract_mapping_scale(nodes[0]))

        if not obj_box_scales:
            continue

        scale_sig = (round(obj.scale.x, 3), round(obj.scale.y, 3), round(obj.scale.z, 3))
        if obj.data.name in processed_meshes and processed_meshes[obj.data.name] != scale_sig:
            obj.data = obj.data.copy()

        if obj.data.name not in processed_meshes:
            base_scale = obj_box_scales[0]
            uv_scale = (
                base_scale[0] * default_uv_scale,
                base_scale[1] * default_uv_scale,
                base_scale[2] * default_uv_scale,
            )
            if _generate_triplanar_uvs_bmesh(obj, uv_scale=uv_scale):
                processed_meshes[obj.data.name] = scale_sig
                fixed_objects += 1

    for mat in box_mats:
        converted_nodes += _rewire_box_material_to_uv(mat)

    return {
        "fixed_mesh_objects": fixed_objects,
        "converted_materials": len(box_mats),
        "converted_image_nodes": converted_nodes,
    }


# ---------------------------------------------------------------------------
# 2. Pre-export Constraint Baker (TRACK_TO, FOLLOW_PATH, CHILD_OF, COPY_TRANSFORMS)
# ---------------------------------------------------------------------------
def _has_export_constraints(obj):
    return any(
        (not getattr(c, "mute", False)) and c.type in BAKE_CONSTRAINT_TYPES
        for c in getattr(obj, "constraints", ())
    )


def bake_constraints_for_export(scene, f_start=None, f_end=None):
    """Bake TRACK_TO / FOLLOW_PATH / CHILD_OF / COPY_TRANSFORMS on cameras & rig roots.

    Evaluates world-space transforms across [f_start, f_end], mutes those constraints,
    and writes clean world-space (or parent-local) keyframes so Three.js matches
    Blender 1:1 (fixing backward camera flips and constrained rig root drift).
    Returns a restore handle list to pass to `restore_baked_constraints()`.
    """
    f0 = int(scene.frame_start if f_start is None else f_start)
    f1 = int(scene.frame_end if f_end is None else f_end)
    depsgraph = bpy.context.evaluated_depsgraph_get()

    targets = [
        obj for obj in scene.objects
        if (obj.type in ("CAMERA", "ARMATURE", "EMPTY") or obj.parent is None)
        and _has_export_constraints(obj)
    ]
    if not targets:
        return []

    # Sample evaluated world matrices for every target across the full timeline
    sampled = {obj.name: [] for obj in targets}
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        depsgraph.update()
        for obj in targets:
            eval_obj = obj.evaluated_get(depsgraph)
            mw = eval_obj.matrix_world.copy()
            parent_inv = None
            if obj.parent is not None:
                p_eval = obj.parent.evaluated_get(depsgraph)
                parent_inv = p_eval.matrix_world.inverted_safe()
            sampled[obj.name].append((f, mw, parent_inv))

    restore_records = []
    for obj in targets:
        orig_rot_mode = obj.rotation_mode
        orig_action = obj.animation_data.action if obj.animation_data else None
        muted_constraints = []
        for c in obj.constraints:
            if not c.mute and c.type in BAKE_CONSTRAINT_TYPES:
                c.mute = True
                muted_constraints.append(c)

        # Create a dedicated temporary baked action so original authoring action is preserved
        if obj.animation_data is None:
            obj.animation_data_create()
        baked_action = bpy.data.actions.new(name=f"__V11_Baked_{obj.name}")
        obj.animation_data.action = baked_action
        obj.rotation_mode = "QUATERNION"

        prev_quat = None
        for f, mw, parent_inv in sampled[obj.name]:
            local_mat = (parent_inv @ mw) if parent_inv is not None else mw
            loc, quat, sca = local_mat.decompose()
            if prev_quat is not None and prev_quat.dot(quat) < 0.0:
                quat = -quat
            prev_quat = quat.copy()

            obj.location = loc
            obj.rotation_quaternion = quat
            obj.scale = sca
            obj.keyframe_insert(data_path="location", frame=f)
            obj.keyframe_insert(data_path="rotation_quaternion", frame=f)
            obj.keyframe_insert(data_path="scale", frame=f)

        restore_records.append({
            "obj": obj,
            "orig_action": orig_action,
            "baked_action": baked_action,
            "orig_rot_mode": orig_rot_mode,
            "muted_constraints": muted_constraints,
        })

    return restore_records


def restore_baked_constraints(restore_records):
    """Restore original constraints and actions after GLB export completes."""
    for rec in restore_records or ():
        obj = rec["obj"]
        for c in rec["muted_constraints"]:
            c.mute = False
        if obj.animation_data is not None:
            obj.animation_data.action = rec["orig_action"]
        obj.rotation_mode = rec["orig_rot_mode"]
        baked = rec.get("baked_action")
        if baked is not None and baked.users == 0:
            try:
                bpy.data.actions.remove(baked)
            except Exception:
                pass


def reset_scene_face_decals_to_origin(scene):
    """Ensure every V11.1 `FaceDecal_*` quad has base UVs at cell (0, 0) before GLB export."""
    reset_count = 0
    for obj in scene.objects:
        if obj.type != "MESH" or not obj.get("v11_face_tracks"):
            continue
        mesh = obj.data
        if mesh is None or not hasattr(mesh, "uv_layers") or len(mesh.polygons) == 0:
            continue
        cols = max(1, int(obj.get("v11_face_cols", 8)))
        rows = max(1, int(obj.get("v11_face_rows", 6)))
        u1 = 1.0 / float(cols)
        v_bot = 1.0 - 1.0 / float(rows)
        uvs = ((0.0, v_bot), (u1, v_bot), (u1, 1.0), (0.0, 1.0))
        uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
        poly = mesh.polygons[0]
        for idx, loop_idx in enumerate(poly.loop_indices):
            if idx < len(uvs):
                uv_layer.data[loop_idx].uv = uvs[idx]
        mesh.update()
        reset_count += 1
    return reset_count


# ---------------------------------------------------------------------------
# 3. Manifest extraction: camera_cuts, face_tracks, world_tracks, vfx_tracks
# ---------------------------------------------------------------------------
def _load_compiled(compiled_path):
    if not compiled_path:
        return {}
    p = Path(compiled_path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def extract_camera_cuts(scene, compiled):
    """Build ordered list of {start_frame, end_frame, camera_name, lens_mm}."""
    f_start = int(scene.frame_start)
    f_end = int(scene.frame_end)

    cam_markers = sorted(
        [m for m in scene.timeline_markers if getattr(m, "camera", None) is not None],
        key=lambda m: m.frame,
    )

    cuts = []
    if cam_markers:
        for i, marker in enumerate(cam_markers):
            sf = int(marker.frame)
            ef = int(cam_markers[i + 1].frame) - 1 if i + 1 < len(cam_markers) else f_end
            ef = max(sf, ef)
            cam_obj = marker.camera
            scene.frame_set(sf)
            lens_mm = round(float(cam_obj.data.lens), 2) if cam_obj and cam_obj.data else 50.0
            cuts.append({
                "start_frame": sf,
                "end_frame": ef,
                "camera_name": cam_obj.name if cam_obj else (scene.camera.name if scene.camera else "Camera"),
                "lens_mm": lens_mm,
            })

    shots = compiled.get("shots") or []
    if not cuts and shots:
        default_cam = scene.camera.name if scene.camera else "Camera"
        default_lens = round(float(scene.camera.data.lens), 2) if scene.camera and scene.camera.data else 50.0
        for s in shots:
            sf = int(s.get("start", s.get("start_frame", f_start)))
            ef = int(s.get("end", s.get("end_frame", f_end)))
            cam_name = s.get("camera") or s.get("camera_name") or default_cam
            cam_obj = bpy.data.objects.get(cam_name) or scene.camera
            scene.frame_set(sf)
            lens_mm = (
                round(float(cam_obj.data.lens), 2)
                if cam_obj and cam_obj.type == "CAMERA" and cam_obj.data
                else float(s.get("lens_mm", default_lens))
            )
            cuts.append({
                "start_frame": sf,
                "end_frame": ef,
                "camera_name": cam_obj.name if cam_obj else cam_name,
                "lens_mm": lens_mm,
            })
    elif not cuts:
        cam_obj = scene.camera
        lens_mm = round(float(cam_obj.data.lens), 2) if cam_obj and cam_obj.data else 50.0
        cuts.append({
            "start_frame": f_start,
            "end_frame": f_end,
            "camera_name": cam_obj.name if cam_obj else "Camera",
            "lens_mm": lens_mm,
        })

    if shots:
        for cut in cuts:
            mid = (cut["start_frame"] + cut["end_frame"]) // 2
            for s in shots:
                s0 = int(s.get("start", s.get("start_frame", -1)))
                s1 = int(s.get("end", s.get("end_frame", -1)))
                if s0 <= mid <= s1:
                    if "index" in s:
                        cut["shot_index"] = int(s["index"])
                    if "type" in s:
                        cut["shot_type"] = s["type"]
                    break

    return cuts


def _infer_atlas_grid(mat, mapping_node):
    """Infer (cols, rows) of a face decal atlas from Mapping scale or image name."""
    cols, rows = 8, 6
    sc = mapping_node.inputs.get("Scale") if mapping_node else None
    if sc is not None:
        sx, sy = abs(float(sc.default_value[0])), abs(float(sc.default_value[1]))
        if 0.01 < sx <= 1.0:
            c = int(round(1.0 / sx))
            if 1 <= c <= 32:
                cols = c
        if 0.01 < sy <= 1.0:
            r = int(round(1.0 / sy))
            if 1 <= r <= 32:
                rows = r
    name_l = mat.name.lower()
    if "mouth" in name_l or "viseme" in name_l:
        if cols == 8 and rows == 6:
            cols, rows = 9, 3
    elif "eye" in name_l or "brow" in name_l:
        if cols == 8 and rows == 6:
            cols, rows = 4, 2
    return cols, rows


def _character_key_for_material(mat, scene):
    """Map a face material back to its owning character name (fallback: material name)."""
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        if any(slot.material == mat for slot in obj.material_slots):
            cur = obj
            while cur.parent is not None:
                cur = cur.parent
            base = re.sub(r"(_rig|_Rig|_head|_Head|_face|_Face)$", "", cur.name)
            if base:
                return base
    return re.sub(r"^(FaceDecalMat_)", "", re.sub(r"(_FaceAtlas|_Face|_Mat|_Material)$", "", mat.name, flags=re.IGNORECASE)) or mat.name


def extract_face_tracks(scene):
    """Extract V11.1 `FaceDecalMat_*` tracks (and legacy Mapping tracks) for `v11_manifest.json`."""
    tracks = []
    seen_mats = set()

    # 1. V11.1 glTF-native FaceDecal_* objects carrying `v11_face_tracks`
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        raw = obj.get("v11_face_tracks")
        if not raw:
            continue
        try:
            kfs = json.loads(raw) if isinstance(raw, str) else list(raw)
        except Exception:
            continue
        cols = max(1, int(obj.get("v11_face_cols", 8)))
        rows = max(1, int(obj.get("v11_face_rows", 6)))
        char_name = str(obj.get("v11_face_char") or re.sub(r"^FaceDecal_", "", obj.name))
        mat_name = str(
            obj.get("v11_face_mat")
            or (obj.material_slots[0].material.name if obj.material_slots and obj.material_slots[0].material else f"FaceDecalMat_{char_name}")
        )
        normalized_kfs = []
        for kf in sorted(kfs, key=lambda x: int(x.get("frame", 0))):
            col = int(kf.get("col", 0)) % cols
            row = int(kf.get("row", 0)) % rows
            normalized_kfs.append({
                "frame": int(kf.get("frame", 0)),
                "col": col,
                "row": row,
                "u_offset": round(col / float(cols), 6),
                "v_offset": round(row / float(rows), 6),
            })
        tracks.append({
            "character": char_name,
            "material_name": mat_name,
            "mesh_name": obj.name,
            "mode": "decal_offset",
            "cols": cols,
            "rows": rows,
            "keyframes": normalized_kfs,
        })
        seen_mats.add(mat_name)

    # 2. Legacy ShaderNodeMapping fallback for older V10/V11 scenes
    for mat in bpy.data.materials:
        if mat.name in seen_mats or not mat.use_nodes or not mat.node_tree:
            continue
        nt = mat.node_tree
        is_face_mat = any(
            tok in mat.name.lower()
            for tok in ("faceatlas", "face_atlas", "facedecal", "face", "mouth", "viseme", "eyes", "decal")
        )
        mapping_nodes = [n for n in nt.nodes if n.type == "MAPPING"]
        if not mapping_nodes:
            continue

        node_fcs = []
        for act, offset in _iter_all_actions(nt):
            for fc in _iter_fcurves(act, nt):
                node_fcs.append((fc, offset))

        if not node_fcs and not is_face_mat:
            continue

        for mp in mapping_nodes:
            pat = f'nodes["{mp.name}"].inputs["Location"].default_value'
            pat_idx = f'nodes["{mp.name}"].inputs[1].default_value'
            u_fcs, v_fcs = [], []
            has_constant = False
            for fc, offset in node_fcs:
                if fc.data_path not in (pat, pat_idx):
                    continue
                if any(kp.interpolation == "CONSTANT" for kp in fc.keyframe_points):
                    has_constant = True
                if fc.array_index == 0:
                    u_fcs.append((fc, offset))
                elif fc.array_index == 1:
                    v_fcs.append((fc, offset))

            if not (u_fcs or v_fcs):
                continue
            if not is_face_mat and not has_constant:
                continue

            cols, rows = _infer_atlas_grid(mat, mp)
            frames = set()
            for fc, offset in u_fcs + v_fcs:
                for kp in fc.keyframe_points:
                    frames.add(int(round(kp.co.x + offset)))
            if not frames:
                continue

            def _eval_axis(fc_list, frame, default_val):
                for fc, offset in reversed(fc_list):
                    return float(fc.evaluate(frame - offset))
                return float(default_val)

            loc_default = mp.inputs["Location"].default_value
            samples = []
            for f in sorted(frames):
                u_off = _eval_axis(u_fcs, f, loc_default[0])
                v_off = _eval_axis(v_fcs, f, loc_default[1])
                col = int(round(u_off * cols)) % max(1, cols)
                row = int(round(v_off * rows)) % max(1, rows)
                samples.append({
                    "frame": f,
                    "col": col,
                    "row": row,
                    "u_offset": round(u_off, 5),
                    "v_offset": round(v_off, 5),
                })

            char_key = _character_key_for_material(mat, scene)
            tracks.append({
                "character": char_key,
                "material_name": mat.name,
                "cols": cols,
                "rows": rows,
                "keyframes": samples,
            })

    return tracks


def _extract_primary_key_light(scene):
    """Extract calibrated key_light metadata (color, intensity, glTF Y-up direction) from SUN light."""
    default_key = {
        "color": "#ffd59e",
        "intensity": 1.65,
        "direction": [-0.55, -0.78, -0.35],
    }
    sun_obj = next(
        (o for o in scene.objects if o.type == "LIGHT" and o.data and o.data.type == "SUN"),
        None,
    )
    if sun_obj is None:
        return default_key

    # Blender SUN emits along local -Z; convert Blender Z-up -> glTF Y-up: (x, y, z)_bl -> (x, z, -y)_gltf
    world_dir_bl = (sun_obj.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    gltf_dir = Vector((world_dir_bl.x, world_dir_bl.z, -world_dir_bl.y))
    if gltf_dir.length > 1e-5:
        gltf_dir.normalize()
    else:
        gltf_dir = Vector((-0.55, -0.78, -0.35)).normalized()

    # Clamp intensity into Three.js V11.1 calibrated AgX range
    raw_energy = float(getattr(sun_obj.data, "energy", 3.0))
    cal_intensity = round(max(0.8, min(2.4, raw_energy * 0.55)), 3)
    return {
        "color": _rgb_to_hex(sun_obj.data.color),
        "intensity": cal_intensity,
        "direction": _vec3(gltf_dir),
    }


def _sample_world_state(scene, frame):
    """Sample world HDRI, env_intensity, exposure_ev, key_light, fog, and sky gradient."""
    scene.frame_set(frame)
    world = scene.world
    exposure_ev = round(float(scene.view_settings.exposure), 3)
    key_light = _extract_primary_key_light(scene)
    state = {
        "frame": int(frame),
        "hdri_path": "",
        "tint_hex": "#ffffff",
        "exposure_ev": exposure_ev,
        "exposure": exposure_ev,
        "env_intensity": 0.55,
        "bg_strength": 1.0,
        "key_light": key_light,
        "fog_color": "#8090a0",
        "fog_density": 0.0,
        "sky_gradient": [],
    }
    if not world:
        return state

    if not world.use_nodes or not world.node_tree:
        state["tint_hex"] = _rgb_to_hex(world.color)
        state["sky_gradient"] = [state["tint_hex"]]
        return state

    nt = world.node_tree
    for n in nt.nodes:
        if n.type == "TEX_ENVIRONMENT" and n.image is not None:
            raw_path = n.image.filepath_raw or n.image.filepath or n.image.name
            state["hdri_path"] = normalize_repo_rel_path(raw_path)
        elif n.type == "BACKGROUND":
            bg_str = round(float(n.inputs["Strength"].default_value), 4)
            state["bg_strength"] = bg_str
            state["env_intensity"] = bg_str
            col_in = n.inputs["Color"]
            if not col_in.is_linked:
                state["tint_hex"] = _rgb_to_hex(col_in.default_value)
        elif n.type in ("MIX_RGB", "MIX"):
            for inp in n.inputs:
                if inp.type == "RGBA" and not inp.is_linked:
                    state["tint_hex"] = _rgb_to_hex(inp.default_value)
        elif n.type in ("VOLUME_SCATTER", "VOLUME_PRINCIPLED", "VOLUME_ABSORPTION"):
            col_in = n.inputs.get("Color")
            den_in = n.inputs.get("Density")
            if col_in is not None:
                state["fog_color"] = _rgb_to_hex(col_in.default_value)
            if den_in is not None:
                state["fog_density"] = round(float(den_in.default_value), 5)
        elif n.type == "VALTORGB":
            ramp = getattr(n, "color_ramp", None)
            if ramp is not None:
                state["sky_gradient"] = [_rgb_to_hex(el.color) for el in ramp.elements]

    if not state["sky_gradient"]:
        state["sky_gradient"] = [state["tint_hex"], state["fog_color"]]

    return state


def extract_world_tracks(scene, compiled):
    """Build per-act world lighting/HDRI/fog/sky tracks."""
    f_start = int(scene.frame_start)
    f_end = int(scene.frame_end)
    acts = compiled.get("acts") or []
    sample_points = []

    if acts:
        for i, act in enumerate(acts, start=1):
            sf = int(act.get("start_frame", act.get("start", f_start)))
            ef = int(act.get("end_frame", act.get("end", f_end)))
            sample_points.append((act.get("name", f"act_{i}"), sf, ef))
    else:
        world_frames = set()
        if scene.world and scene.world.use_nodes and scene.world.node_tree:
            for act, offset in _iter_all_actions(scene.world.node_tree):
                for fc in _iter_fcurves(act, scene.world.node_tree):
                    for kp in fc.keyframe_points:
                        world_frames.add(int(round(kp.co.x + offset)))
        if len(world_frames) >= 2:
            sorted_wf = sorted(world_frames)
            for idx, sf in enumerate(sorted_wf):
                ef = sorted_wf[idx + 1] - 1 if idx + 1 < len(sorted_wf) else f_end
                sample_points.append((f"act_{idx + 1}", sf, max(sf, ef)))
        else:
            span = max(1, f_end - f_start)
            t1 = f_start + span // 3
            t2 = f_start + (2 * span) // 3
            sample_points = [
                ("act_1", f_start, max(f_start, t1 - 1)),
                ("act_2", t1, max(t1, t2 - 1)),
                ("act_3", t2, f_end),
            ]

    tracks = []
    for name, sf, ef in sample_points:
        mid = max(f_start, min(f_end, (sf + ef) // 2))
        st = _sample_world_state(scene, mid)
        st["act"] = name
        st["start_frame"] = sf
        st["end_frame"] = ef
        tracks.append(st)
    return tracks


def _collect_object_keyframes(obj, path_filter=None):
    """Return sorted list of keyframed frames for obj matching optional data_path substrings."""
    frames = set()
    for act, offset in _iter_all_actions(obj):
        for fc in _iter_fcurves(act, obj):
            if path_filter and not any(tok in fc.data_path for tok in path_filter):
                continue
            for kp in fc.keyframe_points:
                frames.add(int(round(kp.co.x + offset)))
    return sorted(frames)


def extract_vfx_tracks(scene, compiled):
    """Detect scene VFX metadata for Three.js V11.1 renderer."""
    f_start = int(scene.frame_start)
    f_end = int(scene.frame_end)

    lantern_positions = []
    lantern_douse_frames = []
    rain_frames = []
    fog_banks = []
    rainbow_targets = []
    rainbow_frames = []
    hero_puddles = []

    scene.frame_set(f_start)
    for obj in scene.objects:
        nl = obj.name.lower()
        world_loc = obj.matrix_world.translation

        if any(k in nl for k in ("lantern", "ring_light", "floating_light", "ember_ring")):
            lantern_positions.append({
                "name": obj.name,
                "position": _vec3(world_loc),
            })
            kfs = _collect_object_keyframes(obj, ("scale", "hide_render", "energy", "strength", "location"))
            if kfs:
                lantern_douse_frames.extend(kfs)

        if any(k in nl for k in ("rain", "droplet", "storm_sheet")):
            kfs = _collect_object_keyframes(obj, ("hide_render", "scale", "location"))
            if kfs:
                rain_frames.extend(kfs)
            else:
                rain_frames.extend([f_start, f_end])

        if any(k in nl for k in ("fog_wall", "fog_bank", "fogwall", "fogbank", "mist_wall", "mist_bank")):
            kfs = _collect_object_keyframes(obj, ("location", "scale", "hide_render"))
            surge_samples = []
            for f in kfs[:24]:
                scene.frame_set(f)
                surge_samples.append({
                    "frame": int(f),
                    "position": _vec3(obj.matrix_world.translation),
                    "scale": _vec3(obj.scale),
                })
            fog_banks.append({
                "name": obj.name,
                "position": _vec3(world_loc),
                "dimensions": _vec3(obj.dimensions),
                "surge_keyframes": surge_samples,
            })

        if any(k in nl for k in ("rainbow", "prism_beam", "light_shaft", "sun_shaft", "climax_ray")):
            rainbow_targets.append({
                "name": obj.name,
                "position": _vec3(world_loc),
                "scale": _vec3(obj.scale),
            })
            kfs = _collect_object_keyframes(obj, ("scale", "hide_render", "energy", "location"))
            if kfs:
                rainbow_frames.extend(kfs)

        if any(k in nl for k in ("puddle", "mirror_pool", "water_reflect", "hero_water")):
            dims = obj.dimensions
            radius = round(max(float(dims.x), float(dims.y)) * 0.5, 4)
            if radius < 0.05:
                radius = 1.5
            hero_puddles.append({
                "name": obj.name,
                "position": _vec3(world_loc),
                "radius": radius,
                "dimensions": _vec3(dims),
            })

    vfx_meta = compiled.get("vfx") or {}

    douse_window = (
        [int(min(lantern_douse_frames)), int(max(lantern_douse_frames))]
        if lantern_douse_frames
        else vfx_meta.get("lantern_douse_window", [])
    )
    rain_window = (
        [int(min(rain_frames)), int(max(rain_frames))]
        if rain_frames
        else vfx_meta.get("rain_window", [])
    )
    climax_window = (
        [int(min(rainbow_frames)), int(max(rainbow_frames))]
        if rainbow_frames
        else vfx_meta.get("rainbow_climax_window", [])
    )

    return {
        "lantern_ring": {
            "enabled": False,
            "count": len(lantern_positions),
            "instances": lantern_positions,
            "douse_frame_window": douse_window,
        },
        "rain": {
            "active_frame_window": rain_window,
        },
        "fog_banks": fog_banks,
        "rainbow_shafts": {
            "targets": rainbow_targets,
            "climax_frame_window": climax_window,
        },
        "hero_puddles": hero_puddles,
    }


# ---------------------------------------------------------------------------
# 4. glTF 2.0 (.glb) export (Single Unified Scene Clip + Stripped Lights)
# ---------------------------------------------------------------------------
def export_glb(glb_path, export_lights=False):
    """Export the full animated scene to a single binary GLB with 1 merged scene clip."""
    desired_kwargs = {
        "filepath": str(glb_path),
        "export_format": "GLB",
        "export_cameras": True,
        "export_lights": bool(export_lights),
        "export_animations": True,
        "export_animation_mode": "SCENE",
        "export_anim_scene_split_object": False,
        "export_bake_animation": True,
        "export_force_sampling": True,
        "export_materials": "EXPORT",
        "export_texcoords": True,
        "export_normals": True,
        "export_apply": True,          # Starter parts carry Subdivision + WeightedNormal: without this Three.js gets the raw cage
        "export_yup": True,
    }
    try:
        valid_props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
        kwargs = {k: v for k, v in desired_kwargs.items() if k in valid_props}
    except Exception:
        kwargs = desired_kwargs

    bpy.ops.export_scene.gltf(**kwargs)


def export_scene_to_v11(
    scene,
    out_dir,
    compiled_path="",
    glb_name="scene_v11.glb",
    manifest_name="v11_manifest.json",
    uv_scale=1.0,
    strip_lights=True,
):
    """Programmatic entry point used by CLI and calibration/test scripts."""
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    compiled = _load_compiled(compiled_path)

    print("[V11.1_EXPORT] Step 1/4: Fixing BOX-projected UVs headlessly via bmesh...", flush=True)
    uv_stats = fix_box_projected_uvs(scene, default_uv_scale=uv_scale)
    print(f"[V11.1_EXPORT] UV fix stats: {uv_stats}", flush=True)

    print("[V11.1_EXPORT] Step 2/4: Extracting V11.1 manifest metadata...", flush=True)
    orig_frame = scene.frame_current
    world_tracks = extract_world_tracks(scene, compiled)
    first_world = world_tracks[0] if world_tracks else _sample_world_state(scene, int(scene.frame_start))
    manifest = {
        "schema": "studverse_v11_1_manifest",
        "fps": int(scene.render.fps),
        "frame_start": int(scene.frame_start),
        "frame_end": int(scene.frame_end),
        "width": 1080,
        "height": 1920,
        "glb_file": glb_name,
        "lights_stripped": bool(strip_lights),
        "hdri_path": first_world.get("hdri_path", ""),
        "env_intensity": first_world.get("env_intensity", 0.55),
        "exposure_ev": first_world.get("exposure_ev", 0.0),
        "key_light": first_world.get("key_light", _extract_primary_key_light(scene)),
        "uv_fix": uv_stats,
        "camera_cuts": extract_camera_cuts(scene, compiled),
        "face_tracks": extract_face_tracks(scene),
        "world_tracks": world_tracks,
        "vfx_tracks": extract_vfx_tracks(scene, compiled),
    }

    print("[V11.1_EXPORT] Step 3/4: Baking camera & rig constraints + resetting FaceDecal base UVs...", flush=True)
    restore_records = bake_constraints_for_export(scene, scene.frame_start, scene.frame_end)
    decals_reset = reset_scene_face_decals_to_origin(scene)
    print(
        f"[V11.1_EXPORT] Baked constraints on {len(restore_records)} objects; reset {decals_reset} FaceDecal(s) to (0,0)",
        flush=True,
    )

    manifest_path = out_dir / manifest_name
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[V11.1_EXPORT] Wrote manifest: {manifest_path}", flush=True)

    glb_path = out_dir / glb_name
    print(
        f"[V11.1_EXPORT] Step 4/4: Exporting unified single-clip GLB (export_lights={not strip_lights}) -> {glb_path}",
        flush=True,
    )
    try:
        export_glb(glb_path, export_lights=not strip_lights)
    finally:
        restore_baked_constraints(restore_records)
        scene.frame_set(orig_frame)

    print(
        f"[V11.1_EXPORT_OK] glb={glb_path} ({glb_path.stat().st_size if glb_path.exists() else 0} bytes) "
        f"cuts={len(manifest['camera_cuts'])} face_tracks={len(manifest['face_tracks'])} "
        f"world_acts={len(manifest['world_tracks'])}",
        flush=True,
    )
    return manifest, glb_path, manifest_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def parse_args(argv):
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    p = argparse.ArgumentParser(description="Export Blender 5.2.5 LTS scene to StudVerse V11.1 GLB + manifest")
    p.add_argument("--out_dir", required=True, help="Output directory for scene_v11.glb and v11_manifest.json")
    p.add_argument("--compiled", default="", help="Optional path to episode compiled.json")
    p.add_argument("--glb_name", default="scene_v11.glb", help="Output GLB filename")
    p.add_argument("--manifest_name", default="v11_manifest.json", help="Output manifest JSON filename")
    p.add_argument("--uv_scale", type=float, default=1.0, help="Global multiplier for box-projected UV generation")
    p.add_argument(
        "--strip_lights",
        dest="strip_lights",
        action="store_true",
        default=True,
        help="Strip Blender studio lights from GLB so Three.js owns calibrated lighting (default: True)",
    )
    p.add_argument(
        "--keep_lights",
        dest="strip_lights",
        action="store_false",
        help="Keep Blender lights in GLB export (Three.js will still disable GLB suns and cap point/spot lights)",
    )
    return p.parse_args(argv)


def main():
    args = parse_args(sys.argv)
    export_scene_to_v11(
        scene=bpy.context.scene,
        out_dir=args.out_dir,
        compiled_path=args.compiled,
        glb_name=args.glb_name,
        manifest_name=args.manifest_name,
        uv_scale=args.uv_scale,
        strip_lights=args.strip_lights,
    )


if __name__ == "__main__":
    main()
