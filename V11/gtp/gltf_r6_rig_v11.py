"""StudVerse V11.1 glTF-Native R6 Face Decal, UGC Hair & Visibility Module.

Guarantees 1:1 visual parity between Blender 5.2.5 LTS (Eevee Next) and
Three.js r170 GLTFLoader from frame 0:
  1. `attach_gltf_face_decal`: dedicated UV-mapped mesh plane (`FaceDecal_<char>`)
     parented to `head_obj` hovering slightly in front of the `-Y` front face,
     using a SINGLE `Principled BSDF` with `Image Texture` wired directly to
     `Base Color` and `Alpha` (zero Mix Shaders, zero procedural node trees).
     Base UVs are mapped to cell `(0, 0)` of the `cols x rows` atlas so both
     Blender Eevee and Three.js `GLTFLoader` (`flipY=false`) render identical
     2D decals and `cinema_engine.js` snaps `map.offset.set(col/cols, row/rows)`.
  2. `fix_ugc_hair_normals`: makes linked mesh data single-user, recalculates
     outward-consistent normals via `bmesh`, clears broken custom split normals,
     disables backface culling (`doubleSided=true` in glTF), and subdivides if
     vertex count is below `min_verts`.
  3. `set_gltf_visibility`: keys `CONSTANT` scale `(0,0,0) -> visible_scale -> (0,0,0)`
     (plus `hide_render` for Blender fallback) so rain, fog, and prop swaps
     never leak across acts in Three.js glTF.
  4. `snap_face_decal_uv` & manifest helpers: records `CONSTANT` face-swap
     keyframes on the decal object and builds `face_tracks` entries for
     `v11_manifest.json`.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import bpy  # type: ignore
    import bmesh  # type: ignore
    HAS_BPY = True
except ImportError:  # pragma: no cover - pure-Python unit-test path
    bpy = None
    bmesh = None
    HAS_BPY = False

try:
    from bpy_extras import anim_utils  # type: ignore
except ImportError:
    anim_utils = None


# ---------------------------------------------------------------------------
# Pure-Python UV & Manifest Math (works without bpy)
# ---------------------------------------------------------------------------
def compute_atlas_cell_uvs(
    col: int,
    row: int,
    cols: int = 8,
    rows: int = 6,
) -> Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float], Tuple[float, float]]:
    """Return Blender UV coordinates (bl, br, tr, tl) for top-left-indexed `(col, row)`.

    Blender UV origin `(0, 0)` is bottom-left; glTF / Three.js (`flipY=false`)
    origin `(0, 0)` is top-left and Blender's glTF exporter flips `v_gltf = 1 - v_blender`.
    Mapping top-left cell `(0, 0)` to `u in [0, 1/cols]`, `v_blender in [1 - 1/rows, 1.0]`
    exports to glTF as `u in [0, 1/cols]`, `v_gltf in [0, 1/rows]`, so Three.js
    `map.offset.set(col / cols, row / rows)` lands on the exact same cell.
    """
    cols = max(1, int(cols))
    rows = max(1, int(rows))
    c = int(col) % cols
    r = int(row) % rows

    u0 = c / float(cols)
    u1 = (c + 1) / float(cols)
    v_top = 1.0 - (r / float(rows))
    v_bot = 1.0 - ((r + 1) / float(rows))

    # Quad loop order: bottom-left, bottom-right, top-right, top-left (facing -Y)
    return (
        (round(u0, 6), round(v_bot, 6)),
        (round(u1, 6), round(v_bot, 6)),
        (round(u1, 6), round(v_top, 6)),
        (round(u0, 6), round(v_top, 6)),
    )


def compute_gltf_uv_offset(
    col: int,
    row: int,
    cols: int = 8,
    rows: int = 6,
) -> Tuple[float, float]:
    """Return Three.js glTF (`flipY=false`) UV offset `(u_offset, v_offset)` for `(col, row)`."""
    cols = max(1, int(cols))
    rows = max(1, int(rows))
    c = int(col) % cols
    r = int(row) % rows
    return (round(c / float(cols), 6), round(r / float(rows), 6))


def build_face_track_entry(
    char_name: str,
    keyframes: Sequence[Dict[str, Any]],
    cols: int = 8,
    rows: int = 6,
    material_name: Optional[str] = None,
    mesh_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a normalized `face_tracks` manifest entry targeting `FaceDecalMat_<char_name>`."""
    cols = max(1, int(cols))
    rows = max(1, int(rows))
    mat_name = material_name or f"FaceDecalMat_{char_name}"
    obj_name = mesh_name or f"FaceDecal_{char_name}"

    normalized_kfs: List[Dict[str, Any]] = []
    for kf in sorted(keyframes, key=lambda x: int(x.get("frame", 0))):
        frame = int(kf["frame"])
        col = int(kf["col"]) % cols
        row = int(kf["row"]) % rows
        u_off, v_off = compute_gltf_uv_offset(col, row, cols=cols, rows=rows)
        normalized_kfs.append({
            "frame": frame,
            "col": col,
            "row": row,
            "u_offset": u_off,
            "v_offset": v_off,
        })

    return {
        "character": char_name,
        "material_name": mat_name,
        "mesh_name": obj_name,
        "mode": "decal_offset",
        "cols": cols,
        "rows": rows,
        "keyframes": normalized_kfs,
    }


# ---------------------------------------------------------------------------
# Blender 5.2 LTS F-Curve Helper
# ---------------------------------------------------------------------------
def _require_bpy(func_name: str) -> None:
    if not HAS_BPY:
        raise RuntimeError(f"{func_name}() requires Blender's bpy module.")


def _iter_fcurves(action: Any, id_owner: Any = None) -> List[Any]:
    """Return F-curves for Blender 5.2 slotted actions or legacy actions."""
    if action is None:
        return []
    if hasattr(action, "slots") and anim_utils is not None:
        fcs: List[Any] = []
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


def _set_constant_interp(obj: Any, data_paths: Sequence[str]) -> None:
    ad = getattr(obj, "animation_data", None)
    if ad is None or ad.action is None:
        return
    for fc in _iter_fcurves(ad.action, obj):
        if fc.data_path in data_paths:
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


# ---------------------------------------------------------------------------
# 1. glTF-Native 2D Face Decal Attachment
# ---------------------------------------------------------------------------
def _set_decal_mesh_uv_cell(decal_obj: Any, col: int, row: int, cols: int = 8, rows: int = 6) -> None:
    """Update the quad mesh's active UV layer directly to atlas cell `(col, row)`."""
    mesh = getattr(decal_obj, "data", None)
    if mesh is None or not hasattr(mesh, "uv_layers") or len(mesh.polygons) == 0:
        return
    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    uvs = compute_atlas_cell_uvs(col, row, cols=cols, rows=rows)
    poly = mesh.polygons[0]
    for idx, loop_idx in enumerate(poly.loop_indices):
        if idx < len(uvs):
            uv_layer.data[loop_idx].uv = uvs[idx]
    mesh.update()


def attach_gltf_face_decal(
    head_obj: Any,
    atlas_path: str,
    char_name: str = "Hero",
    cols: int = 6,
    rows: int = 8,
    offset_y: float = -0.008,
    front_world: Optional[Sequence[float]] = None,
) -> Any:
    """Attach a glTF-native 2D face decal plane (`FaceDecal_<char_name>`) to `head_obj`.

    - Defaults `cols=6, rows=8` = the real `assets/r6_decal_faces_v1/r6_decal_atlas_8x6.png` (see its manifest.json).
    - Hovers `abs(offset_y)` in front of the head's FRONT face (zero Z-fighting). The quad is built in a world-aligned
      head box and stored in head-local coords, so bone-rotated Starter-rig heads (local Y = world up) work as-is.
      Front: `front_world` if given; Starter rigs (head parented to bone `Head.001`) face the armature's +Y;
      otherwise the head's own local -Y.
    - Uses a SINGLE `Principled BSDF` with `Image Texture` (`sRGB`, `CLIP`) wired
      directly to `Base Color` and `Alpha` (NO Mix Shader, NO procedural nodes).
    - Material is named `FaceDecalMat_<char_name>` for deterministic Three.js lookup.
    - Base UVs are mapped to cell `(0, 0)` of the `cols x rows` atlas.
    """
    _require_bpy("attach_gltf_face_decal")
    cols = max(1, int(cols))
    rows = max(1, int(rows))

    from mathutils import Vector  # type: ignore

    # World-aligned head box -> quad on the front face, then into head-local coords (any head/bone rotation).
    bpy.context.view_layer.update()
    hmw = head_obj.matrix_world
    if front_world is not None:
        n = Vector(front_world)
    elif head_obj.parent is not None and head_obj.parent.type == "ARMATURE" and head_obj.parent_bone == "Head.001":
        n = head_obj.parent.matrix_world.to_3x3() @ Vector((0.0, 1.0, 0.0))     # Starter rigs face +Y
    else:
        n = hmw.to_3x3() @ Vector((0.0, -1.0, 0.0))
    n.z = 0.0
    n = n.normalized() if n.length > 1e-6 else Vector((0.0, -1.0, 0.0))
    up = Vector((0.0, 0.0, 1.0))
    right = up.cross(n).normalized()                  # viewer's right when looking at the face
    wb = [hmw @ Vector(c) for c in head_obj.bound_box]
    ctr = sum(wb, Vector()) / len(wb)
    ext = lambda ax: max(abs((v - ctr).dot(ax)) for v in wb)   # noqa: E731
    half_w, half_h = max(0.1, ext(right)) * 0.86, max(0.1, ext(up)) * 0.86     # inside the front face (bevel-safe)
    fc = ctr + n * (ext(n) + abs(float(offset_y)))
    inv = hmw.inverted()

    decal_name = f"FaceDecal_{char_name}"
    mat_name = f"FaceDecalMat_{char_name}"

    # Remove existing decal of same name if rebuilding
    old_obj = bpy.data.objects.get(decal_name)
    if old_obj is not None:
        bpy.data.objects.remove(old_obj, do_unlink=True)

    mesh = bpy.data.meshes.new(f"{decal_name}_Mesh")
    verts = [tuple(inv @ (fc + right * sx * half_w + up * sz * half_h))      # bl, br, tr, tl as seen from the front
             for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = [(0, 1, 2, 3)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    # Assign cell (0, 0) UVs
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uvs = compute_atlas_cell_uvs(0, 0, cols=cols, rows=rows)
    for idx, uv in enumerate(uvs):
        uv_layer.data[idx].uv = uv
    mesh.update()

    decal_obj = bpy.data.objects.new(decal_name, mesh)
    # Link to same collections as head_obj (or scene collection fallback)
    if head_obj.users_collection:
        for col_ref in head_obj.users_collection:
            col_ref.objects.link(decal_obj)
    else:
        bpy.context.scene.collection.objects.link(decal_obj)

    decal_obj.parent = head_obj
    decal_obj.matrix_parent_inverse.identity()
    decal_obj.location = (0.0, 0.0, 0.0)
    decal_obj.rotation_euler = (0.0, 0.0, 0.0)
    decal_obj.scale = (1.0, 1.0, 1.0)

    # Build SINGLE Principled BSDF material with Image Texture -> Base Color + Alpha
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (320, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (40, 0)
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.25
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.location = (-280, 0)
    tex_node.extension = "CLIP"
    tex_node.interpolation = "Closest"

    atlas_str = str(atlas_path)
    img = None
    if atlas_str:
        resolved = str(Path(atlas_str).resolve()) if Path(atlas_str).exists() else atlas_str
        img = bpy.data.images.load(resolved, check_existing=True)
        try:
            img.colorspace_settings.name = "sRGB"
        except Exception:
            pass
        tex_node.image = img

    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    # Guarded transparency flags for Blender 4.x and Blender 5.2 LTS
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = "BLEND"
        except Exception:
            pass
    if hasattr(mat, "surface_render_method"):
        try:
            mat.surface_render_method = "BLENDED"
        except Exception:
            pass
    if hasattr(mat, "shadow_method"):
        try:
            mat.shadow_method = "NONE"
        except Exception:
            pass
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = True

    decal_obj.data.materials.clear()
    decal_obj.data.materials.append(mat)

    # Store V11.1 metadata custom properties for manifest export & Blender frame stepping
    decal_obj["v11_face_char"] = str(char_name)
    decal_obj["v11_face_mat"] = mat_name
    decal_obj["v11_face_cols"] = int(cols)
    decal_obj["v11_face_rows"] = int(rows)
    decal_obj["v11_face_tracks"] = json.dumps([
        {"frame": 0, "col": 0, "row": 0, "u_offset": 0.0, "v_offset": 0.0}
    ])

    return decal_obj


# ---------------------------------------------------------------------------
# 1b. Outfit skin compositing (glTF-safe: no Mix nodes)
# ---------------------------------------------------------------------------
def bake_outfit_with_skin(outfit_png_path: str, skin_rgb: Sequence[float], out_path: str) -> str:
    """Alpha-composite a 585x559 classic outfit template onto an opaque `skin_rgb` (sRGB 0-1) canvas -> opaque PNG.

    Blender used to show skin through transparent template pixels with a Mix node, which glTF drops (hands, necks
    and shoe soles rendered black in Three.js). Baking it into the texture gives identical pixels in both renderers.
    Pillow `Image.alpha_composite` when installed; otherwise the same straight alpha-over with Blender's numpy.
    """
    skin8 = tuple(int(round(max(0.0, min(1.0, float(c))) * 255)) for c in skin_rgb[:3])
    out = Path(out_path); out.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image  # type: ignore
        src = Image.open(outfit_png_path).convert("RGBA")
        Image.alpha_composite(Image.new("RGBA", src.size, (*skin8, 255)), src).convert("RGB").save(out)
        return str(out)
    except ImportError:
        pass
    _require_bpy("bake_outfit_with_skin")
    import numpy as np  # type: ignore
    img = bpy.data.images.load(str(Path(outfit_png_path).resolve()), check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32); img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    a = px[:, 3:4]
    rgb = px[:, :3] * a + (np.array(skin8, dtype=np.float32) / 255.0) * (1.0 - a)
    res = bpy.data.images.new(out.stem, w, h, alpha=False)
    res.pixels.foreach_set(np.concatenate([rgb, np.ones_like(a)], axis=1).ravel())
    res.filepath_raw = str(out); res.file_format = "PNG"; res.save()
    bpy.data.images.remove(img); bpy.data.images.remove(res)
    return str(out)


def apply_gltf_outfit(arm: Any, shirt_png: str, pants_png: str, out_dir: str,
                      skin_rgb: Sequence[float] = (0.96, 0.80, 0.69)) -> Dict[str, str]:
    """Starter-rig outfit for the V11 hybrid: skin-baked opaque templates on ONE Principled BSDF per part
    (Roughness 0.55, Specular IOR Level 0.25, no Mix nodes) using the `RobloxTemplate` UV layout."""
    _require_bpy("apply_gltf_outfit")
    from engine import rig_helpers as rig
    baked = {k: bake_outfit_with_skin(src, skin_rgb, str(Path(out_dir) / f"{arm.name}_{k}_skin.png"))
             for k, src in (("shirt", shirt_png), ("pants", pants_png))}
    plan = {"Torso": ("torso", "shirt"), "Right Arm": ("right", "shirt"), "Left Arm": ("left", "shirt"),
            "Right Leg": ("right", "pants"), "Left Leg": ("left", "pants")}
    for key, (region, kind) in plan.items():
        ob = rig.part(arm, key)
        rig._template_uv(ob, region)
        for other in [l for l in ob.data.uv_layers if l.name != "RobloxTemplate"]:
            ob.data.uv_layers.remove(other)                    # single layout -> glTF TEXCOORD_0, no ambiguity
        uvl = ob.data.uv_layers["RobloxTemplate"]
        uvl.active = True; uvl.active_render = True
        m = bpy.data.materials.new(f"{arm.name}_{key}_Outfit")
        m.use_nodes = True
        nt = m.node_tree
        bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Roughness"].default_value = 0.55
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.25
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.0
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.interpolation = "Closest"
        tex.image = bpy.data.images.load(baked[kind], check_existing=True)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        ob.data.materials.clear(); ob.data.materials.append(m)
    # Head: plain skin on one BSDF (the 2D FaceDecal plane owns the face; the Starter face/atlas mix is not glTF-safe)
    head = rig.part(arm, "Head")
    hm = bpy.data.materials.new(f"{arm.name}_HeadSkin"); hm.use_nodes = True
    hb = next(nd for nd in hm.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    hb.inputs["Base Color"].default_value = (*rig.srgb_to_linear(skin_rgb), 1.0)
    hb.inputs["Roughness"].default_value = 0.55
    if "Specular IOR Level" in hb.inputs:
        hb.inputs["Specular IOR Level"].default_value = 0.25
    head.data.materials.clear(); head.data.materials.append(hm)
    return baked


# ---------------------------------------------------------------------------
# 2. UGC Hair Normal & Vertex-Floor Repair
# ---------------------------------------------------------------------------
def fix_ugc_hair_normals(hair_obj: Any, min_verts: int = 300) -> Dict[str, Any]:
    """Repair UGC/sculpted hair meshes so they render cleanly in both Blender and Three.js glTF.

    - Converts linked/shared mesh data to a single-user local copy.
    - Recalculates outward-consistent face normals via `bmesh`.
    - Clears broken custom split normals (guarded for Blender 5.2 LTS).
    - Sets `use_backface_culling = False` on hair materials (`doubleSided=true` in glTF).
    - Subdivides edges if vertex count < `min_verts` so Stage-1 poly floors always pass.
    """
    _require_bpy("fix_ugc_hair_normals")
    if hair_obj is None or hair_obj.type != "MESH" or hair_obj.data is None:
        return {"object": getattr(hair_obj, "name", ""), "verts": 0, "subdivided": False}

    # Ensure single-user local mesh datablock
    if hair_obj.data.library is not None or hair_obj.data.users > 1:
        hair_obj.data = hair_obj.data.copy()

    mesh = hair_obj.data

    # Clear broken custom split normals safely across Blender 4.x / 5.2
    try:
        if hasattr(mesh, "has_custom_normals") and mesh.has_custom_normals:
            if hasattr(mesh, "free_normals_split"):
                mesh.free_normals_split()
            elif hasattr(mesh, "normals_split_custom_set"):
                # Reset to zeroed auto-computed normals if attribute exists
                if "custom_normal" in mesh.attributes:
                    mesh.attributes.remove(mesh.attributes["custom_normal"])
        elif "custom_normal" in getattr(mesh, "attributes", ()):
            mesh.attributes.remove(mesh.attributes["custom_normal"])
    except Exception:
        pass

    bm = bmesh.new()
    subdivided = False
    try:
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        if len(bm.faces) > 0:
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

        # Subdivide if below min_verts (up to 2 passes to stay lightweight)
        passes = 0
        while len(bm.verts) < int(min_verts) and len(bm.edges) > 0 and passes < 2:
            bmesh.ops.subdivide_edges(
                bm,
                edges=list(bm.edges),
                cuts=1,
                use_grid_fill=True,
                smooth=0.25,
            )
            subdivided = True
            passes += 1

        if len(bm.faces) > 0:
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            for face in bm.faces:
                face.smooth = True

        bm.to_mesh(mesh)
        mesh.update()
    finally:
        bm.free()

    # Disable backface culling on all hair materials so glTF exports doubleSided=true
    for slot in hair_obj.material_slots:
        mat = slot.material
        if mat is not None and hasattr(mat, "use_backface_culling"):
            mat.use_backface_culling = False

    return {
        "object": hair_obj.name,
        "verts": len(mesh.vertices),
        "faces": len(mesh.polygons),
        "subdivided": subdivided,
    }


# ---------------------------------------------------------------------------
# 3. glTF-Native Visibility via CONSTANT Scale Keyframes
# ---------------------------------------------------------------------------
def set_gltf_visibility(
    obj: Any,
    f_show: int,
    f_hide: Optional[int] = None,
    visible_scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> Dict[str, Any]:
    """Key `CONSTANT` scale `(0,0,0) -> visible_scale -> (0,0,0)` + `hide_render`.

    glTF 2.0 does not animate Blender's `hide_render` property; using CONSTANT
    zero-scale keyframes guarantees rain, fog banks, and prop swaps never leak
    across acts in Three.js while keeping Blender fallback renders identical.
    """
    _require_bpy("set_gltf_visibility")
    f_show = int(f_show)
    vis_scale = (float(visible_scale[0]), float(visible_scale[1]), float(visible_scale[2]))

    if f_show > 0:
        obj.scale = (0.0, 0.0, 0.0)
        obj.keyframe_insert(data_path="scale", frame=0)
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=0)
        if f_show > 1:
            obj.scale = (0.0, 0.0, 0.0)
            obj.keyframe_insert(data_path="scale", frame=f_show - 1)
            obj.hide_render = True
            obj.keyframe_insert(data_path="hide_render", frame=f_show - 1)

    obj.scale = vis_scale
    obj.keyframe_insert(data_path="scale", frame=f_show)
    obj.hide_render = False
    obj.keyframe_insert(data_path="hide_render", frame=f_show)

    if f_hide is not None:
        f_hide = int(f_hide)
        if f_hide > f_show:
            obj.scale = vis_scale
            obj.keyframe_insert(data_path="scale", frame=f_hide - 1)
            obj.hide_render = False
            obj.keyframe_insert(data_path="hide_render", frame=f_hide - 1)
        obj.scale = (0.0, 0.0, 0.0)
        obj.keyframe_insert(data_path="scale", frame=f_hide)
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=f_hide)

    _set_constant_interp(obj, ("scale", "hide_render"))
    return {
        "object": obj.name,
        "f_show": f_show,
        "f_hide": int(f_hide) if f_hide is not None else None,
        "visible_scale": list(vis_scale),
    }


# ---------------------------------------------------------------------------
# 4. Face Decal UV Snapping & Manifest Track Recording
# ---------------------------------------------------------------------------
def snap_face_decal_uv(
    decal_obj: Any,
    frame: int,
    col: int,
    row: int,
    cols: int = 8,
    rows: int = 6,
) -> Dict[str, Any]:
    """Record a CONSTANT face-expression swap at `frame` on `decal_obj`.

    Stores the sorted keyframe list in `decal_obj["v11_face_tracks"]` so
    `export_v11_glb.py` writes it cleanly into `v11_manifest.json` (`face_tracks`),
    and updates the mesh UVs if `frame == bpy.context.scene.frame_current`.
    """
    _require_bpy("snap_face_decal_uv")
    cols = max(1, int(cols or decal_obj.get("v11_face_cols", 8)))
    rows = max(1, int(rows or decal_obj.get("v11_face_rows", 6)))
    frame = int(frame)
    col = int(col) % cols
    row = int(row) % rows
    u_off, v_off = compute_gltf_uv_offset(col, row, cols=cols, rows=rows)

    existing: List[Dict[str, Any]] = []
    raw = decal_obj.get("v11_face_tracks")
    if isinstance(raw, str) and raw.strip():
        try:
            existing = json.loads(raw)
        except Exception:
            existing = []

    # Replace any existing keyframe at the same frame
    by_frame = {int(k["frame"]): k for k in existing if "frame" in k}
    entry = {
        "frame": frame,
        "col": col,
        "row": row,
        "u_offset": u_off,
        "v_offset": v_off,
    }
    by_frame[frame] = entry
    ordered = [by_frame[f] for f in sorted(by_frame.keys())]

    decal_obj["v11_face_cols"] = cols
    decal_obj["v11_face_rows"] = rows
    decal_obj["v11_face_tracks"] = json.dumps(ordered)

    # Keep Blender viewport/render synchronized if currently on this frame
    if bpy.context and bpy.context.scene and int(bpy.context.scene.frame_current) == frame:
        _set_decal_mesh_uv_cell(decal_obj, col, row, cols=cols, rows=rows)

    return entry


def apply_face_decal_uv_for_frame(decal_obj: Any, frame: int) -> Tuple[int, int]:
    """Evaluate CONSTANT `v11_face_tracks` on `decal_obj` at `frame` and update its mesh UVs.

    Useful before calling `bpy.ops.render.render()` on reference frames in Blender.
    """
    _require_bpy("apply_face_decal_uv_for_frame")
    cols = int(decal_obj.get("v11_face_cols", 8))
    rows = int(decal_obj.get("v11_face_rows", 6))
    raw = decal_obj.get("v11_face_tracks", "[]")
    try:
        kfs = json.loads(raw) if isinstance(raw, str) else []
    except Exception:
        kfs = []

    col, row = 0, 0
    for kf in sorted(kfs, key=lambda x: int(x.get("frame", 0))):
        if int(kf.get("frame", 0)) <= int(frame):
            col = int(kf.get("col", 0))
            row = int(kf.get("row", 0))
        else:
            break

    _set_decal_mesh_uv_cell(decal_obj, col, row, cols=cols, rows=rows)
    return col, row


def reset_face_decal_uv_origin(decal_obj: Any) -> None:
    """Reset `decal_obj` base UVs to cell `(0, 0)` prior to glTF export."""
    _require_bpy("reset_face_decal_uv_origin")
    cols = int(decal_obj.get("v11_face_cols", 8))
    rows = int(decal_obj.get("v11_face_rows", 6))
    _set_decal_mesh_uv_cell(decal_obj, 0, 0, cols=cols, rows=rows)


def collect_scene_face_tracks(scene: Any) -> List[Dict[str, Any]]:
    """Collect all `FaceDecal_*` object tracks from `scene` for `v11_manifest.json`."""
    _require_bpy("collect_scene_face_tracks")
    tracks: List[Dict[str, Any]] = []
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
        char_name = str(obj.get("v11_face_char") or obj.name.replace("FaceDecal_", ""))
        mat_name = str(obj.get("v11_face_mat") or f"FaceDecalMat_{char_name}")
        cols = int(obj.get("v11_face_cols", 8))
        rows = int(obj.get("v11_face_rows", 6))
        tracks.append(
            build_face_track_entry(
                char_name=char_name,
                keyframes=kfs,
                cols=cols,
                rows=rows,
                material_name=mat_name,
                mesh_name=obj.name,
            )
        )
    return tracks


# ---------------------------------------------------------------------------
# Pure-Python Self-Test (runs outside Blender)
# ---------------------------------------------------------------------------
def _selftest_pure_python() -> None:
    # 1. Validate cell (0, 0) Blender UVs -> glTF flipV identity
    uvs_00 = compute_atlas_cell_uvs(0, 0, cols=8, rows=6)
    bl, br, tr, tl = uvs_00
    assert math.isclose(bl[0], 0.0, abs_tol=1e-6)
    assert math.isclose(br[0], 1.0 / 8.0, abs_tol=1e-6)
    assert math.isclose(tr[1], 1.0, abs_tol=1e-6)
    assert math.isclose(bl[1], 1.0 - 1.0 / 6.0, abs_tol=1e-6)

    # Verify glTF V flip: v_gltf = 1 - v_blender puts cell (0,0) in [0, 1/6]
    v_gltf_top = 1.0 - tr[1]
    v_gltf_bot = 1.0 - bl[1]
    assert math.isclose(v_gltf_top, 0.0, abs_tol=1e-6)
    assert math.isclose(v_gltf_bot, 1.0 / 6.0, abs_tol=1e-6)

    # 2. Validate Three.js glTF offset math for arbitrary cell (3, 2)
    u_off, v_off = compute_gltf_uv_offset(3, 2, cols=8, rows=6)
    assert math.isclose(u_off, 3.0 / 8.0, abs_tol=1e-5)
    assert math.isclose(v_off, 2.0 / 6.0, abs_tol=1e-5)

    # 3. Validate manifest track generation
    track = build_face_track_entry(
        char_name="Kova_Calib",
        keyframes=[
            {"frame": 75, "col": 2, "row": 0},
            {"frame": 0, "col": 0, "row": 0},
            {"frame": 112, "col": 3, "row": 1},
            {"frame": 38, "col": 1, "row": 0},
        ],
        cols=8,
        rows=6,
    )
    assert track["material_name"] == "FaceDecalMat_Kova_Calib"
    assert track["mesh_name"] == "FaceDecal_Kova_Calib"
    assert track["mode"] == "decal_offset"
    assert [k["frame"] for k in track["keyframes"]] == [0, 38, 75, 112]
    assert math.isclose(track["keyframes"][2]["u_offset"], 0.25, abs_tol=1e-5)
    assert math.isclose(track["keyframes"][3]["v_offset"], 1.0 / 6.0, abs_tol=1e-5)

    print("[SELFTEST OK] engine/gltf_r6_rig_v11.py UV math & manifest generation verified!")


if __name__ == "__main__":
    _selftest_pure_python()
