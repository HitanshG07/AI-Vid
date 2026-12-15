"""
StudVerse V11 Hybrid — Zero-Placeholder Procedural Sculpted Hero Prop Library
Target: Blender 5.2.5 LTS (Eevee Next) + Three.js GLB Export (1 BU = 1 stud, +Y forward)

Eliminates every primitive placeholder prop exposed by the Ep021 audit:
  - build_stylized_cat()      : Smooth sculpted seated cat with flat perch-seat anchor (Z=0)
  - build_delivery_bicycle()  : Multi-part bicycle with separate wheels, crankset & lantern hook
  - build_vintage_train_car() : Detailed carriage with recessed glowing windows, bogies, handrails & tail lights
  - build_station_canopy()    : Grounded vintage platform, cast-iron columns, pitched roof & lamps
  - build_faceted_prism()     : Beveled triangular crystal prism with transmissive glass/dispersion shader
  - build_organic_bonfire()   : Asymmetric charred logs (Poly Haven bark_log PBR) + stone ring + coal bed + ember core

Usage inside Blender scene builders:
    from engine.hero_props_v11 import (
        build_stylized_cat,
        build_delivery_bicycle,
        build_vintage_train_car,
        build_station_canopy,
        build_faceted_prism,
        build_organic_bonfire,
    )
"""

import math
import random
from typing import Optional, Tuple

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

try:
    from engine.pbr_cinema_lib import hex_to_linear_rgba, make_pbr_material
except Exception:
    make_pbr_material = None

    def _srgb_to_linear(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def hex_to_linear_rgba(hex_str: str) -> Tuple[float, float, float, float]:
        h = hex_str.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        return (_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b), 1.0)


# ---------------------------------------------------------------------------
# Internal Helpers (Blender 5.2.5 LTS + glTF-Friendly)
# ---------------------------------------------------------------------------

def _ensure_collection(collection=None):
    return collection if collection is not None else bpy.context.scene.collection


def _link_obj(obj, parent=None, collection=None):
    col = _ensure_collection(collection)
    if obj.name not in col.objects:
        col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def _make_empty(name: str, location=(0.0, 0.0, 0.0), parent=None, collection=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.5
    obj.location = Vector(location)
    return _link_obj(obj, parent=parent, collection=collection)


def _set_smooth(mesh, smooth: bool = True):
    if len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()


def _bm_to_obj(
    name: str,
    bm: bmesh.types.BMesh,
    mat=None,
    location=(0.0, 0.0, 0.0),
    rotation=(0.0, 0.0, 0.0),
    parent=None,
    collection=None,
    smooth: bool = True,
    cast_shadow: bool = True,
):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    _set_smooth(mesh, smooth=smooth)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation, "XYZ")
    if mat is not None:
        obj.data.materials.append(mat)
    if not cast_shadow:
        try:
            obj.visible_shadow = False
        except Exception:
            pass
    return _link_obj(obj, parent=parent, collection=collection)


def _make_principled_mat(
    name: str,
    hex_color: str,
    roughness: float = 0.5,
    metallic: float = 0.0,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.15,
    sheen_weight: float = 0.0,
    emission_hex: Optional[str] = None,
    emission_strength: float = 0.0,
    transmission: float = 0.0,
    ior: float = 1.45,
    alpha: float = 1.0,
):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(hex_color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic

    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen_weight
    if "Transmission Weight" in bsdf.inputs and transmission > 0.0:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission_hex and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = hex_to_linear_rgba(emission_hex)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    else:
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 0.0

    if alpha < 0.999 or transmission > 0.05:
        try:
            mat.surface_render_method = "BLENDED"
        except Exception:
            pass

    return mat


def _add_tube_between(bm: bmesh.types.BMesh, p0: Vector, p1: Vector, r0: float, r1: float, segs: int = 12):
    vec = p1 - p0
    length = vec.length
    if length < 1e-5:
        return
    mid = (p0 + p1) * 0.5
    rot = Vector((0.0, 0.0, 1.0)).rotation_difference(vec.normalized()).to_matrix().to_4x4()
    mat = Matrix.Translation(mid) @ rot
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r0,
        radius2=r1,
        depth=length,
        matrix=mat,
    )


def _add_torus(bm: bmesh.types.BMesh, major_r: float, minor_r: float, major_segs: int = 32, minor_segs: int = 12, axis: str = "X"):
    """Build a clean torus in bmesh centered at origin, lying in YZ plane when axis='X'."""
    rings = []
    for i in range(major_segs):
        theta = (2.0 * math.pi * i) / major_segs
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(minor_segs):
            phi = (2.0 * math.pi * j) / minor_segs
            cp, sp = math.cos(phi), math.sin(phi)
            r = major_r + minor_r * cp
            if axis == "X":
                co = Vector((minor_r * sp, r * ct, r * st))
            elif axis == "Y":
                co = Vector((r * ct, minor_r * sp, r * st))
            else:
                co = Vector((r * ct, r * st, minor_r * sp))
            ring.append(bm.verts.new(co))
        rings.append(ring)

    for i in range(major_segs):
        r_a = rings[i]
        r_b = rings[(i + 1) % major_segs]
        for j in range(minor_segs):
            jn = (j + 1) % minor_segs
            bm.faces.new((r_a[j], r_b[j], r_b[jn], r_a[jn]))


def _add_swept_tube(bm: bmesh.types.BMesh, points, radii, segs: int = 10, cap_ends: bool = True):
    """Sweep a circular cross-section along a polyline of 3D points with per-point radii."""
    if len(points) < 2:
        return
    rings = []
    prev_up = Vector((0.0, 0.0, 1.0))
    for idx, pt in enumerate(points):
        p = Vector(pt)
        if idx == 0:
            tangent = (Vector(points[1]) - p).normalized()
        elif idx == len(points) - 1:
            tangent = (p - Vector(points[idx - 1])).normalized()
        else:
            tangent = (Vector(points[idx + 1]) - Vector(points[idx - 1])).normalized()
        if tangent.length < 1e-6:
            tangent = Vector((0.0, 1.0, 0.0))

        # Parallel transport frame to avoid twists
        side = tangent.cross(prev_up)
        if side.length < 1e-4:
            side = tangent.cross(Vector((1.0, 0.0, 0.0)))
        side.normalize()
        up = side.cross(tangent).normalized()
        prev_up = up

        rad = radii[idx]
        ring = []
        for s in range(segs):
            ang = (2.0 * math.pi * s) / segs
            offset = (side * math.cos(ang) + up * math.sin(ang)) * rad
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)

    for i in range(len(rings) - 1):
        ra, rb = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))

    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


# ---------------------------------------------------------------------------
# 1. Stylized Sculpted Seated Cat (Zero Neon Emit, Flush Z=0 Perch Anchor)
# ---------------------------------------------------------------------------

def build_stylized_cat(
    name: str,
    location=(0.0, 0.0, 0.0),
    scale: float = 1.0,
    fur_hex: str = "#E07A2B",
    collection=None,
):
    """
    Build a smooth sculpted stylized seated cat in native stud scale (~2.1 studs tall at scale=1.0).
    - Local Z=0.0 is a flat perch-seat anchor so the cat sits FLUSH on a lamp hood or flat ledge.
    - Shaded fur PBR with soft sheen and ZERO neon emission.
    - Separate Head and Tail child objects for subtle idle tilt & tail curl animations.
    """
    root = _make_empty(name, location=location, collection=collection)
    root.scale = Vector((scale, scale, scale))
    root["prop_type"] = "stylized_cat_v11"
    root["perch_anchor_z"] = 0.0

    # Shaded matte fur PBR (strictly emit = 0.0)
    mat_fur = _make_principled_mat(
        f"{name}_FurMat", fur_hex, roughness=0.78, metallic=0.0, sheen_weight=0.45, emission_strength=0.0
    )
    mat_bib = _make_principled_mat(
        f"{name}_CreamBibMat", "#F5E9D6", roughness=0.80, metallic=0.0, sheen_weight=0.40, emission_strength=0.0
    )
    mat_ear_inner = _make_principled_mat(
        f"{name}_EarInnerMat", "#E89CA4", roughness=0.68, metallic=0.0, emission_strength=0.0
    )
    mat_nose = _make_principled_mat(
        f"{name}_NoseMat", "#C86B74", roughness=0.42, metallic=0.0, coat_weight=0.25, emission_strength=0.0
    )
    mat_eye = _make_principled_mat(
        f"{name}_EyeMat", "#18241E", roughness=0.08, metallic=0.0, coat_weight=0.85, coat_roughness=0.05
    )
    mat_eye_iris = _make_principled_mat(
        f"{name}_EyeIrisMat", "#5DA64B", roughness=0.14, coat_weight=0.70, emission_strength=0.0
    )
    mat_eye_glint = _make_principled_mat(
        f"{name}_EyeGlintMat", "#FFFFFF", roughness=0.10, emission_strength=0.0
    )
    mat_whisker = _make_principled_mat(
        f"{name}_WhiskerMat", "#EFECE6", roughness=0.45, emission_strength=0.0
    )

    # --- Seated Body + Folded Haunches + Tucked Paws (Flush at Z = 0.0) ---
    bm_body = bmesh.new()
    # Pear-shaped torso with flattened perch underside at Z >= 0.0
    bmesh.ops.create_uvsphere(bm_body, u_segments=24, v_segments=16, radius=1.0)
    for v in bm_body.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Map z from [-1, 1] -> [0.0, 1.38]
        t = (z + 1.0) * 0.5
        width_r = 0.52 * (1.0 - 0.34 * t) + 0.08 * math.sin(t * math.pi)
        depth_r = 0.62 * (1.0 - 0.36 * t) + 0.10 * math.sin(t * math.pi)
        # Slight seated arch (lean chest slightly forward +Y, rump back -Y)
        y_shift = -0.14 * (1.0 - t) + 0.10 * t
        nz = max(0.0, t * 1.36)
        # Flatten bottom 10% into a clean flush perch seat
        if t < 0.09:
            nz = 0.0
        v.co = Vector((x * width_r, y * depth_r + y_shift, nz))

    # Folded haunches (left & right) seated flush on Z = 0.0
    for side in (-1.0, 1.0):
        mat_h = Matrix.Translation((side * 0.36, -0.16, 0.36)) @ Matrix.Diagonal((0.26, 0.42, 0.38, 1.0))
        ret = bmesh.ops.create_uvsphere(bm_body, u_segments=16, v_segments=12, radius=1.0, matrix=mat_h)
        for v in ret["verts"]:
            if v.co.z < 0.0:
                v.co.z = 0.0

    # Tucked front legs + front paws resting flush on Z = 0.0
    for side in (-1.0, 1.0):
        _add_tube_between(
            bm_body,
            Vector((side * 0.19, 0.36, 0.10)),
            Vector((side * 0.21, 0.24, 0.92)),
            r0=0.11,
            r1=0.14,
            segs=12,
        )
        mat_paw = Matrix.Translation((side * 0.19, 0.46, 0.09)) @ Matrix.Diagonal((0.13, 0.18, 0.10, 1.0))
        ret_p = bmesh.ops.create_uvsphere(bm_body, u_segments=14, v_segments=10, radius=1.0, matrix=mat_paw)
        for v in ret_p["verts"]:
            if v.co.z < 0.0:
                v.co.z = 0.0

    _bm_to_obj(f"{name}_Body", bm_body, mat=mat_fur, parent=root, collection=collection, smooth=True)

    # Cream chest bib puff
    bm_bib = bmesh.new()
    mat_b = Matrix.Translation((0.0, 0.34, 0.72)) @ Matrix.Diagonal((0.24, 0.18, 0.34, 1.0))
    bmesh.ops.create_uvsphere(bm_bib, u_segments=16, v_segments=12, radius=1.0, matrix=mat_b)
    _bm_to_obj(f"{name}_ChestBib", bm_bib, mat=mat_bib, parent=root, collection=collection, smooth=True)

    # --- Head Pivot (allows gentle head tilts/turns) ---
    head_pivot = _make_empty(f"{name}_Head", location=(0.0, 0.18, 1.48), parent=root, collection=collection)

    bm_head = bmesh.new()
    # Rounded slightly wide cranium with cheek fullness
    bmesh.ops.create_uvsphere(bm_head, u_segments=24, v_segments=16, radius=1.0)
    for v in bm_head.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        cheek = 1.0 + (0.12 if z < 0.05 else 0.0)
        v.co = Vector((x * 0.44 * cheek, y * 0.40, z * 0.38))

    # Sculpted ears (outer fur)
    for side in (-1.0, 1.0):
        ear_m = (
            Matrix.Translation((side * 0.25, -0.02, 0.36))
            @ Euler((math.radians(-8), side * math.radians(-18), side * math.radians(12)), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((0.15, 0.10, 0.28, 1.0))
        )
        bmesh.ops.create_cone(
            bm_head,
            cap_ends=True,
            cap_tris=False,
            segments=10,
            radius1=1.0,
            radius2=0.18,
            depth=1.0,
            matrix=ear_m,
        )
    _bm_to_obj(f"{name}_HeadMesh", bm_head, mat=mat_fur, parent=head_pivot, collection=collection, smooth=True)

    # Inner pink ear pads
    bm_ear_in = bmesh.new()
    for side in (-1.0, 1.0):
        ear_m = (
            Matrix.Translation((side * 0.25, 0.03, 0.35))
            @ Euler((math.radians(-6), side * math.radians(-18), side * math.radians(12)), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((0.09, 0.05, 0.19, 1.0))
        )
        bmesh.ops.create_cone(
            bm_ear_in, cap_ends=True, cap_tris=False, segments=8, radius1=1.0, radius2=0.15, depth=1.0, matrix=ear_m
        )
    _bm_to_obj(f"{name}_EarInner", bm_ear_in, mat=mat_ear_inner, parent=head_pivot, collection=collection, smooth=True)

    # Snout / muzzle cushions (cream)
    bm_snout = bmesh.new()
    for side in (-1.0, 1.0):
        ms = Matrix.Translation((side * 0.09, 0.36, -0.07)) @ Matrix.Diagonal((0.12, 0.11, 0.09, 1.0))
        bmesh.ops.create_uvsphere(bm_snout, u_segments=12, v_segments=10, radius=1.0, matrix=ms)
    _bm_to_obj(f"{name}_Snout", bm_snout, mat=mat_bib, parent=head_pivot, collection=collection, smooth=True)

    # Tiny triangular nose
    bm_nose = bmesh.new()
    mn = Matrix.Translation((0.0, 0.45, -0.01)) @ Matrix.Diagonal((0.065, 0.05, 0.045, 1.0))
    bmesh.ops.create_uvsphere(bm_nose, u_segments=10, v_segments=8, radius=1.0, matrix=mn)
    _bm_to_obj(f"{name}_Nose", bm_nose, mat=mat_nose, parent=head_pivot, collection=collection, smooth=True)

    # Eyes (iris + pupil + catchlight glint)
    bm_iris, bm_pupil, bm_glint = bmesh.new(), bmesh.new(), bmesh.new()
    for side in (-1.0, 1.0):
        mi = Matrix.Translation((side * 0.17, 0.34, 0.09)) @ Matrix.Diagonal((0.085, 0.055, 0.095, 1.0))
        bmesh.ops.create_uvsphere(bm_iris, u_segments=12, v_segments=10, radius=1.0, matrix=mi)
        mp = Matrix.Translation((side * 0.17, 0.385, 0.09)) @ Matrix.Diagonal((0.042, 0.032, 0.075, 1.0))
        bmesh.ops.create_uvsphere(bm_pupil, u_segments=10, v_segments=8, radius=1.0, matrix=mp)
        mg = Matrix.Translation((side * 0.195, 0.405, 0.125)) @ Matrix.Diagonal((0.022, 0.018, 0.022, 1.0))
        bmesh.ops.create_uvsphere(bm_glint, u_segments=8, v_segments=6, radius=1.0, matrix=mg)
    _bm_to_obj(f"{name}_EyeIris", bm_iris, mat=mat_eye_iris, parent=head_pivot, collection=collection, smooth=True)
    _bm_to_obj(f"{name}_EyePupil", bm_pupil, mat=mat_eye, parent=head_pivot, collection=collection, smooth=True)
    _bm_to_obj(f"{name}_EyeGlint", bm_glint, mat=mat_eye_glint, parent=head_pivot, collection=collection, smooth=True)

    # 6 Tapered Whiskers (3 per cheek)
    bm_whisk = bmesh.new()
    for side in (-1.0, 1.0):
        for w_idx, (dz, dy_end, dz_end) in enumerate(((0.02, 0.05, 0.06), (-0.01, 0.03, 0.0), (-0.04, 0.01, -0.06))):
            p0 = Vector((side * 0.14, 0.40, -0.05 + dz))
            p1 = Vector((side * 0.56, 0.36 + dy_end, -0.05 + dz_end))
            _add_tube_between(bm_whisk, p0, p1, r0=0.012, r1=0.004, segs=6)
    _bm_to_obj(f"{name}_Whiskers", bm_whisk, mat=mat_whisker, parent=head_pivot, collection=collection, smooth=True, cast_shadow=False)

    # --- Curled Tail Wrapping Around Side/Base (Separate Object for Sway) ---
    tail_pivot = _make_empty(f"{name}_Tail", location=(0.0, -0.46, 0.14), parent=root, collection=collection)
    bm_tail = bmesh.new()
    tail_pts = [
        (0.00, 0.00, 0.02),
        (0.24, -0.14, 0.00),
        (0.50, -0.02, -0.02),
        (0.60, 0.24, -0.02),
        (0.52, 0.52, 0.00),
        (0.38, 0.68, 0.06),
        (0.26, 0.74, 0.16),
    ]
    tail_rads = [0.11, 0.10, 0.095, 0.09, 0.082, 0.072, 0.055]
    _add_swept_tube(bm_tail, tail_pts, tail_rads, segs=12, cap_ends=True)
    _bm_to_obj(f"{name}_TailMesh", bm_tail, mat=mat_fur, parent=tail_pivot, collection=collection, smooth=True)

    return root


# ---------------------------------------------------------------------------
# 2. Multi-Part Delivery Bicycle (Separate Wheels, Crankset & Lantern Hook)
# ---------------------------------------------------------------------------

def build_delivery_bicycle(
    name: str,
    location=(0.0, 0.0, 0.0),
    color_hex: str = "#2E6B5E",
    collection=None,
):
    """
    Build a complete multi-part vintage delivery bicycle in native stud scale (+Y forward, Z=0 ground).
    Separate animatable children:
      - {name}_WheelFront : rotates on local X by (-distance / wheel_radius)
      - {name}_WheelRear  : rotates on local X by (-distance / wheel_radius)
      - {name}_Crankset   : rotates on local X for pedaling
      - {name}_LanternHook: pivots on local X for swinging front lantern inertia
    """
    root = _make_empty(name, location=location, collection=collection)

    wheel_r = 1.15
    tire_r = 0.11
    rear_y = -1.90
    front_y = 1.90
    axle_z = wheel_r + tire_r  # 1.26 studs -> tire bottom sits flush at Z = 0.0
    bb_y, bb_z = -0.25, 1.12
    seat_top = Vector((0.0, -0.82, 2.82))
    head_bot = Vector((0.0, 1.38, 2.48))
    head_top = Vector((0.0, 1.22, 3.12))

    root["prop_type"] = "delivery_bicycle_v11"
    root["wheel_radius"] = axle_z
    root["front_wheel_name"] = f"{name}_WheelFront"
    root["rear_wheel_name"] = f"{name}_WheelRear"
    root["crankset_name"] = f"{name}_Crankset"
    root["lantern_hook_name"] = f"{name}_LanternHook"

    mat_frame = _make_principled_mat(
        f"{name}_FrameMat", color_hex, roughness=0.28, metallic=0.35, coat_weight=0.65, coat_roughness=0.10
    )
    mat_rubber = _make_principled_mat(f"{name}_RubberMat", "#1D1E22", roughness=0.84, metallic=0.0)
    mat_chrome = _make_principled_mat(f"{name}_ChromeMat", "#D8DEE4", roughness=0.20, metallic=0.92)
    mat_leather = _make_principled_mat(f"{name}_LeatherMat", "#6B3E26", roughness=0.54, metallic=0.0, coat_weight=0.15)
    mat_brass = _make_principled_mat(f"{name}_BrassMat", "#C89B3C", roughness=0.28, metallic=0.88)

    def _build_wheel(w_name: str, y_pos: float):
        w_root = _make_empty(w_name, location=(0.0, y_pos, axle_z), parent=root, collection=collection)
        # Tire
        bm_t = bmesh.new()
        _add_torus(bm_t, major_r=wheel_r, minor_r=tire_r, major_segs=32, minor_segs=12, axis="X")
        _bm_to_obj(f"{w_name}_Tire", bm_t, mat=mat_rubber, parent=w_root, collection=collection, smooth=True)
        # Metallic Rim + Hub + 12 Spokes
        bm_m = bmesh.new()
        _add_torus(bm_m, major_r=wheel_r - tire_r * 0.72, minor_r=0.055, major_segs=32, minor_segs=8, axis="X")
        _add_tube_between(bm_m, Vector((-0.18, 0.0, 0.0)), Vector((0.18, 0.0, 0.0)), 0.11, 0.11, segs=12)
        num_spokes = 12
        for i in range(num_spokes):
            ang = (2.0 * math.pi * i) / num_spokes
            side_x = 0.09 if (i % 2 == 0) else -0.09
            p_hub = Vector((side_x, 0.0, 0.0))
            p_rim = Vector((0.0, math.cos(ang) * (wheel_r - 0.10), math.sin(ang) * (wheel_r - 0.10)))
            _add_tube_between(bm_m, p_hub, p_rim, 0.014, 0.014, segs=6)
        _bm_to_obj(f"{w_name}_RimSpokes", bm_m, mat=mat_chrome, parent=w_root, collection=collection, smooth=True)
        return w_root

    _build_wheel(f"{name}_WheelFront", front_y)
    _build_wheel(f"{name}_WheelRear", rear_y)

    # --- Diamond Frame + Rear Stays + Front Fork ---
    bm_frame = bmesh.new()
    bb = Vector((0.0, bb_y, bb_z))
    # Main diamond triangle
    _add_tube_between(bm_frame, bb, seat_top, 0.075, 0.070, 12)       # Seat tube
    _add_tube_between(bm_frame, bb, head_bot, 0.082, 0.080, 12)       # Down tube
    _add_tube_between(bm_frame, seat_top, head_top, 0.070, 0.070, 12) # Top tube
    _add_tube_between(bm_frame, head_bot, head_top, 0.095, 0.095, 12) # Head tube
    # Bottom bracket shell
    _add_tube_between(bm_frame, Vector((-0.16, bb_y, bb_z)), Vector((0.16, bb_y, bb_z)), 0.12, 0.12, 12)

    # Rear chainstays + seatstays + front fork blades
    for side in (-1.0, 1.0):
        rear_drop = Vector((side * 0.16, rear_y, axle_z))
        front_drop = Vector((side * 0.16, front_y, axle_z))
        _add_tube_between(bm_frame, Vector((side * 0.09, bb_y, bb_z)), rear_drop, 0.052, 0.042, 10)
        _add_tube_between(bm_frame, Vector((side * 0.07, seat_top.y, seat_top.z - 0.10)), rear_drop, 0.048, 0.040, 10)
        _add_tube_between(bm_frame, Vector((side * 0.08, head_bot.y, head_bot.z)), front_drop, 0.060, 0.044, 10)

    # Front mudguard arc & rear mudguard arc
    for y_c, a_start, a_end in ((rear_y, 30, 155), (front_y, 45, 165)):
        pts = []
        r_fender = wheel_r + tire_r + 0.07
        for step in range(11):
            ang = math.radians(a_start + (a_end - a_start) * (step / 10.0))
            pts.append((0.0, y_c + math.cos(ang) * r_fender, axle_z + math.sin(ang) * r_fender))
        _add_swept_tube(bm_frame, pts, [0.075] * len(pts), segs=8, cap_ends=True)

    _bm_to_obj(f"{name}_Frame", bm_frame, mat=mat_frame, parent=root, collection=collection, smooth=True)

    # --- Stem, Swept Handlebars, Seatpost, Front Delivery Rack ---
    bm_chrome = bmesh.new()
    stem_top = Vector((0.0, 1.15, 3.55))
    _add_tube_between(bm_chrome, head_top, stem_top, 0.060, 0.055, 10)
    # Swept-back cruiser handlebars
    hb_pts = [
        (-0.98, 0.78, 3.60),
        (-0.78, 1.08, 3.64),
        (-0.35, 1.22, 3.60),
        (0.00, 1.18, 3.56),
        (0.35, 1.22, 3.60),
        (0.78, 1.08, 3.64),
        (0.98, 0.78, 3.60),
    ]
    _add_swept_tube(bm_chrome, hb_pts, [0.048] * len(hb_pts), segs=10, cap_ends=True)
    # Seatpost
    seat_post_top = Vector((0.0, -0.94, 3.22))
    _add_tube_between(bm_chrome, seat_top, seat_post_top, 0.055, 0.052, 10)
    # Front delivery rack frame above front wheel
    rack_z = axle_z + wheel_r + 0.30
    r_fl = Vector((-0.44, front_y + 0.35, rack_z))
    r_fr = Vector((0.44, front_y + 0.35, rack_z))
    r_bl = Vector((-0.44, front_y - 0.35, rack_z))
    r_br = Vector((0.44, front_y - 0.35, rack_z))
    for a, b in ((r_fl, r_fr), (r_fr, r_br), (r_br, r_bl), (r_bl, r_fl)):
        _add_tube_between(bm_chrome, a, b, 0.032, 0.032, 8)
    for side, corner in ((-1.0, r_fl), (1.0, r_fr)):
        _add_tube_between(bm_chrome, Vector((side * 0.16, front_y, axle_z)), corner, 0.028, 0.028, 8)
    _bm_to_obj(f"{name}_HandlebarsAndRack", bm_chrome, mat=mat_chrome, parent=root, collection=collection, smooth=True)

    # Handlebar rubber grips
    bm_grips = bmesh.new()
    for side in (-1.0, 1.0):
        _add_tube_between(
            bm_grips,
            Vector((side * 0.80, 1.04, 3.63)),
            Vector((side * 1.01, 0.74, 3.59)),
            0.068,
            0.072,
            10,
        )
    _bm_to_obj(f"{name}_Grips", bm_grips, mat=mat_rubber, parent=root, collection=collection, smooth=True)

    # Leather Saddle
    bm_saddle = bmesh.new()
    ms = Matrix.Translation((0.0, -0.96, 3.30)) @ Matrix.Diagonal((0.36, 0.56, 0.14, 1.0))
    bmesh.ops.create_uvsphere(bm_saddle, u_segments=16, v_segments=10, radius=1.0, matrix=ms)
    for v in bm_saddle.verts:
        if v.co.y > -0.82:
            # Narrow front nose of saddle
            v.co.x *= 0.45
    _bm_to_obj(f"{name}_Saddle", bm_saddle, mat=mat_leather, parent=root, collection=collection, smooth=True)

    # --- Separate Crankset + Pedals (Distance-Driven Rotation Pivot) ---
    crank_root = _make_empty(f"{name}_Crankset", location=(0.0, bb_y, bb_z), parent=root, collection=collection)
    bm_crank = bmesh.new()
    # Chainring disc
    m_ring = Matrix.Translation((0.18, 0.0, 0.0)) @ Euler((0.0, math.radians(90), 0.0), "XYZ").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm_crank, cap_ends=True, segments=20, radius1=0.34, radius2=0.34, depth=0.04, matrix=m_ring)
    # Left & Right Crank Arms (180 degrees apart)
    _add_tube_between(bm_crank, Vector((0.20, 0.0, 0.0)), Vector((0.20, 0.0, -0.46)), 0.042, 0.036, 8)
    _add_tube_between(bm_crank, Vector((-0.20, 0.0, 0.0)), Vector((-0.20, 0.0, 0.46)), 0.042, 0.036, 8)
    _bm_to_obj(f"{name}_CrankArms", bm_crank, mat=mat_chrome, parent=crank_root, collection=collection, smooth=True)

    bm_pedals = bmesh.new()
    for sx, sz in ((0.34, -0.46), (-0.34, 0.46)):
        mp = Matrix.Translation((sx, 0.0, sz)) @ Matrix.Diagonal((0.24, 0.18, 0.06, 1.0))
        bmesh.ops.create_cube(bm_pedals, size=1.0, matrix=mp)
    _bm_to_obj(f"{name}_Pedals", bm_pedals, mat=mat_rubber, parent=crank_root, collection=collection, smooth=False)

    # --- Separate Swinging Front Lantern Hook ---
    hook_root = _make_empty(
        f"{name}_LanternHook",
        location=(0.0, front_y + 0.42, rack_z + 0.08),
        parent=root,
        collection=collection,
    )
    bm_hook = bmesh.new()
    hook_pts = [
        (0.0, -0.06, 0.00),
        (0.0, 0.06, 0.08),
        (0.0, 0.16, 0.02),
        (0.0, 0.16, -0.14),
        (0.0, 0.08, -0.22),
        (0.0, 0.00, -0.16),
    ]
    _add_swept_tube(bm_hook, hook_pts, [0.026] * len(hook_pts), segs=8, cap_ends=True)
    _bm_to_obj(f"{name}_LanternHookMesh", bm_hook, mat=mat_brass, parent=hook_root, collection=collection, smooth=True)

    return root


# ---------------------------------------------------------------------------
# 3. Vintage Train Carriage + Station Canopy Helper
# ---------------------------------------------------------------------------

def build_station_canopy(
    name: str,
    location=(0.0, 0.0, 0.0),
    length: float = 34.0,
    width: float = 10.0,
    collection=None,
):
    """
    Build a grounded vintage train station platform + cast-iron canopy + warm lamps + waiting bench
    so train shots never float in an empty void. Platform deck top is at Z = 1.6 studs.
    """
    root = _make_empty(name, location=location, collection=collection)
    root["prop_type"] = "station_canopy_v11"
    root["platform_top_z"] = 1.6

    mat_stone = None
    mat_roof = None
    if make_pbr_material is not None:
        try:
            mat_stone = make_pbr_material(f"{name}_PlatformCobble", "cobblestone", uv_scale=0.18, roughness_mult=0.95)
            mat_roof = make_pbr_material(f"{name}_CanopyRoof", "roof_tiles", uv_scale=0.22, tint_hex="#3A424A", tint_mix=0.45)
        except Exception:
            mat_stone = None
            mat_roof = None

    if mat_stone is None:
        mat_stone = _make_principled_mat(f"{name}_PlatformStone", "#7D766D", roughness=0.82)
    if mat_roof is None:
        mat_roof = _make_principled_mat(f"{name}_CanopySlate", "#3C464F", roughness=0.68)

    mat_trim = _make_principled_mat(f"{name}_YellowSafetyEdge", "#D9A436", roughness=0.58)
    mat_iron = _make_principled_mat(f"{name}_CastIron", "#242A2E", roughness=0.42, metallic=0.82)
    mat_timber = _make_principled_mat(f"{name}_Timber", "#5C3D28", roughness=0.72)
    mat_lamp_glow = _make_principled_mat(
        f"{name}_PlatformLampGlow", "#FFE0A3", roughness=0.20, emission_hex="#FFC966", emission_strength=4.5
    )

    # Platform slab (Z = 0.0 .. 1.6)
    bm_plat = bmesh.new()
    m_p = Matrix.Translation((0.0, 0.0, 0.8)) @ Matrix.Diagonal((width, length, 1.6, 1.0))
    bmesh.ops.create_cube(bm_plat, size=1.0, matrix=m_p)
    _bm_to_obj(f"{name}_Platform", bm_plat, mat=mat_stone, parent=root, collection=collection, smooth=False)

    # Safety edge coping along track side (-X edge)
    bm_edge = bmesh.new()
    m_e = Matrix.Translation((-width * 0.5 + 0.35, 0.0, 1.63)) @ Matrix.Diagonal((0.70, length, 0.08, 1.0))
    bmesh.ops.create_cube(bm_edge, size=1.0, matrix=m_e)
    _bm_to_obj(f"{name}_SafetyEdge", bm_edge, mat=mat_trim, parent=root, collection=collection, smooth=False)

    # Cast-iron support columns with brackets + overhead beams
    bm_iron = bmesh.new()
    col_z_base = 1.6
    col_h = 8.4
    num_cols = max(3, int(length // 10) + 1)
    ys = [(-length * 0.42) + (length * 0.84) * (i / (num_cols - 1)) for i in range(num_cols)]
    for cy in ys:
        _add_tube_between(bm_iron, Vector((0.0, cy, col_z_base)), Vector((0.0, cy, col_z_base + col_h)), 0.32, 0.24, 12)
        # Base plinth
        _add_tube_between(bm_iron, Vector((0.0, cy, col_z_base)), Vector((0.0, cy, col_z_base + 0.7)), 0.48, 0.38, 10)
        # Diagonal canopy brackets
        for sx in (-1.0, 1.0):
            _add_tube_between(
                bm_iron,
                Vector((0.0, cy, col_z_base + col_h - 1.8)),
                Vector((sx * (width * 0.45), cy, col_z_base + col_h)),
                0.10,
                0.10,
                8,
            )
            _add_tube_between(
                bm_iron,
                Vector((0.0, cy, col_z_base + col_h)),
                Vector((sx * (width * 0.50), cy, col_z_base + col_h)),
                0.12,
                0.10,
                8,
            )
    # Longitudinal purlins
    for sx in (-0.42, 0.0, 0.42):
        _add_tube_between(
            bm_iron,
            Vector((sx * width, -length * 0.5, col_z_base + col_h)),
            Vector((sx * width, length * 0.5, col_z_base + col_h)),
            0.12,
            0.12,
            8,
        )
    _bm_to_obj(f"{name}_Ironwork", bm_iron, mat=mat_iron, parent=root, collection=collection, smooth=True)

    # Pitched canopy roof (two angled slopes)
    bm_roof = bmesh.new()
    roof_z = col_z_base + col_h + 0.65
    half_span = width * 0.58
    for sx in (-1.0, 1.0):
        m_r = (
            Matrix.Translation((sx * half_span * 0.48, 0.0, roof_z))
            @ Euler((0.0, sx * math.radians(14), 0.0), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((half_span, length + 1.2, 0.28, 1.0))
        )
        bmesh.ops.create_cube(bm_roof, size=1.0, matrix=m_r)
    _bm_to_obj(f"{name}_Roof", bm_roof, mat=mat_roof, parent=root, collection=collection, smooth=False)

    # Warm hanging platform lamps
    bm_lamps = bmesh.new()
    for cy in ys:
        m_l = Matrix.Translation((-width * 0.25, cy, col_z_base + col_h - 0.9))
        bmesh.ops.create_uvsphere(bm_lamps, u_segments=12, v_segments=8, radius=0.38, matrix=m_l)
    _bm_to_obj(f"{name}_Lamps", bm_lamps, mat=mat_lamp_glow, parent=root, collection=collection, smooth=True, cast_shadow=False)

    # Timber waiting bench on platform
    bm_bench = bmesh.new()
    m_seat = Matrix.Translation((width * 0.22, 0.0, col_z_base + 1.05)) @ Matrix.Diagonal((1.4, 5.4, 0.18, 1.0))
    m_back = (
        Matrix.Translation((width * 0.22 + 0.58, 0.0, col_z_base + 1.85))
        @ Euler((0.0, math.radians(-10), 0.0), "XYZ").to_matrix().to_4x4()
        @ Matrix.Diagonal((0.18, 5.4, 1.25, 1.0))
    )
    bmesh.ops.create_cube(bm_bench, size=1.0, matrix=m_seat)
    bmesh.ops.create_cube(bm_bench, size=1.0, matrix=m_back)
    _bm_to_obj(f"{name}_Bench", bm_bench, mat=mat_timber, parent=root, collection=collection, smooth=False)

    return root


def build_vintage_train_car(
    name: str,
    location=(0.0, 0.0, 0.0),
    color_hex: str = "#9E2A22",
    with_rails: bool = True,
    with_station_canopy: bool = False,
    collection=None,
):
    """
    Build a detailed multi-part vintage passenger train carriage (+Y forward, rails on Z=0.0):
      - Curved arched roof with roof vents
      - Recessed framed windows with mullions & warm glowing interior panels
      - Twin 4-wheel steel bogies resting on steel rails + wooden sleepers
      - End doors, brass handrails, iron couplers & buffers, dual ruby red tail-light housings
      - Optional adjacent station canopy platform (with_station_canopy=True)
    """
    root = _make_empty(name, location=location, collection=collection)
    root["prop_type"] = "vintage_train_car_v11"

    car_len = 19.0
    car_w = 6.2
    floor_z = 2.15
    wall_h = 4.65
    roof_base_z = floor_z + wall_h  # 6.80

    mat_body = _make_principled_mat(
        f"{name}_BodyEnamel", color_hex, roughness=0.34, metallic=0.18, coat_weight=0.55, coat_roughness=0.14
    )
    mat_cream = _make_principled_mat(
        f"{name}_CreamTrim", "#EFE4CE", roughness=0.40, metallic=0.05, coat_weight=0.25
    )
    mat_roof = _make_principled_mat(f"{name}_RoofSteel", "#2F353B", roughness=0.62, metallic=0.45)
    mat_steel = _make_principled_mat(f"{name}_DarkSteel", "#202428", roughness=0.45, metallic=0.85)
    mat_brass = _make_principled_mat(f"{name}_Brass", "#D1A33E", roughness=0.26, metallic=0.90)
    mat_win_glow = _make_principled_mat(
        f"{name}_WarmWindow", "#FFE1A0", roughness=0.12, emission_hex="#FFC46B", emission_strength=2.2
    )
    mat_taillight = _make_principled_mat(
        f"{name}_TailLight", "#FF241A", roughness=0.10, emission_hex="#FF1E14", emission_strength=6.0
    )
    mat_sleeper = _make_principled_mat(f"{name}_SleeperWood", "#4B3626", roughness=0.84)

    # --- Chassis Sill ---
    bm_chassis = bmesh.new()
    m_ch = Matrix.Translation((0.0, 0.0, floor_z - 0.25)) @ Matrix.Diagonal((car_w + 0.15, car_len + 0.4, 0.55, 1.0))
    bmesh.ops.create_cube(bm_chassis, size=1.0, matrix=m_ch)
    _bm_to_obj(f"{name}_Chassis", bm_chassis, mat=mat_steel, parent=root, collection=collection, smooth=False)

    # --- Main Body Shell (Lower Belt + Upper Header + End Bulkheads + Window Pillars) ---
    bm_body = bmesh.new()
    win_z_bot = floor_z + 1.55
    win_z_top = floor_z + 3.65
    num_wins = 5
    win_span = car_len - 3.6
    win_step = win_span / num_wins
    win_w = win_step * 0.68

    # Lower body belt below windows
    m_low = Matrix.Translation((0.0, 0.0, floor_z + 0.78)) @ Matrix.Diagonal((car_w, car_len, 1.56, 1.0))
    bmesh.ops.create_cube(bm_body, size=1.0, matrix=m_low)
    # Upper header above windows
    m_top = Matrix.Translation((0.0, 0.0, win_z_top + 0.50)) @ Matrix.Diagonal((car_w, car_len, 1.00, 1.0))
    bmesh.ops.create_cube(bm_body, size=1.0, matrix=m_top)
    # Solid vestibule end walls (front +Y and rear -Y)
    for sy in (-1.0, 1.0):
        m_end = Matrix.Translation((0.0, sy * (car_len * 0.5 - 0.90), floor_z + wall_h * 0.5)) @ Matrix.Diagonal(
            (car_w, 1.80, wall_h, 1.0)
        )
        bmesh.ops.create_cube(bm_body, size=1.0, matrix=m_end)
    # Window pillars between each recessed window on both +/-X sides
    for i in range(num_wins + 1):
        py = -win_span * 0.5 + i * win_step
        pillar_len = win_step - win_w
        for sx in (-1.0, 1.0):
            m_pil = Matrix.Translation((sx * (car_w * 0.5 - 0.18), py, (win_z_bot + win_z_top) * 0.5)) @ Matrix.Diagonal(
                (0.36, pillar_len, win_z_top - win_z_bot, 1.0)
            )
            bmesh.ops.create_cube(bm_body, size=1.0, matrix=m_pil)
    # Inner dark/warm core box behind windows (recessed by 0.28 studs!)
    m_core = Matrix.Translation((0.0, 0.0, (win_z_bot + win_z_top) * 0.5)) @ Matrix.Diagonal(
        (car_w - 0.62, win_span, win_z_top - win_z_bot, 1.0)
    )
    bmesh.ops.create_cube(bm_body, size=1.0, matrix=m_core)
    _bm_to_obj(f"{name}_Body", bm_body, mat=mat_body, parent=root, collection=collection, smooth=False)

    # Cream livery stripe + recessed window frames & mullions
    bm_trim = bmesh.new()
    m_stripe = Matrix.Translation((0.0, 0.0, win_z_bot - 0.12)) @ Matrix.Diagonal((car_w + 0.08, car_len + 0.04, 0.24, 1.0))
    bmesh.ops.create_cube(bm_trim, size=1.0, matrix=m_stripe)
    for i in range(num_wins):
        wy = -win_span * 0.5 + (i + 0.5) * win_step
        for sx in (-1.0, 1.0):
            wx = sx * (car_w * 0.5 - 0.22)
            # Horizontal sill & transom + vertical mullion
            bmesh.ops.create_cube(
                bm_trim, size=1.0,
                matrix=Matrix.Translation((wx, wy, win_z_bot + 0.05)) @ Matrix.Diagonal((0.18, win_w, 0.10, 1.0))
            )
            bmesh.ops.create_cube(
                bm_trim, size=1.0,
                matrix=Matrix.Translation((wx, wy, win_z_top - 0.05)) @ Matrix.Diagonal((0.18, win_w, 0.10, 1.0))
            )
            bmesh.ops.create_cube(
                bm_trim, size=1.0,
                matrix=Matrix.Translation((wx, wy, (win_z_bot + win_z_top) * 0.5)) @ Matrix.Diagonal((0.14, 0.10, win_z_top - win_z_bot, 1.0))
            )
    # Recessed end doors
    for sy in (-1.0, 1.0):
        m_door = Matrix.Translation((0.0, sy * (car_len * 0.5 + 0.03), floor_z + 1.95)) @ Matrix.Diagonal((1.75, 0.10, 3.60, 1.0))
        bmesh.ops.create_cube(bm_trim, size=1.0, matrix=m_door)
    _bm_to_obj(f"{name}_TrimAndFrames", bm_trim, mat=mat_cream, parent=root, collection=collection, smooth=False)

    # Warm glowing recessed glass panes
    bm_glass = bmesh.new()
    for i in range(num_wins):
        wy = -win_span * 0.5 + (i + 0.5) * win_step
        for sx in (-1.0, 1.0):
            m_g = Matrix.Translation((sx * (car_w * 0.5 - 0.26), wy, (win_z_bot + win_z_top) * 0.5)) @ Matrix.Diagonal(
                (0.06, win_w - 0.08, (win_z_top - win_z_bot) - 0.12, 1.0)
            )
            bmesh.ops.create_cube(bm_glass, size=1.0, matrix=m_g)
    # End door upper window glass
    for sy in (-1.0, 1.0):
        m_dg = Matrix.Translation((0.0, sy * (car_len * 0.5 + 0.07), floor_z + 2.85)) @ Matrix.Diagonal((1.10, 0.06, 1.30, 1.0))
        bmesh.ops.create_cube(bm_glass, size=1.0, matrix=m_dg)
    _bm_to_obj(f"{name}_WindowsGlow", bm_glass, mat=mat_win_glow, parent=root, collection=collection, smooth=False, cast_shadow=False)

    # --- Curved Arched Roof + Roof Vents ---
    bm_roof = bmesh.new()
    roof_segs = 14
    roof_rings = []
    for y_end in (-car_len * 0.5 - 0.35, car_len * 0.5 + 0.35):
        ring = []
        for s in range(roof_segs + 1):
            ang = math.pi * (s / roof_segs)
            rx = math.cos(ang) * (car_w * 0.5 + 0.22)
            rz = roof_base_z + math.sin(ang) * 1.15
            ring.append(bm_roof.verts.new(Vector((rx, y_end, rz))))
        roof_rings.append(ring)
    for s in range(roof_segs):
        bm_roof.faces.new((roof_rings[0][s], roof_rings[0][s + 1], roof_rings[1][s + 1], roof_rings[1][s]))
    bm_roof.faces.new(roof_rings[0])
    bm_roof.faces.new(list(reversed(roof_rings[1])))
    # Roof torpedo vents
    for vy in (-5.5, 0.0, 5.5):
        m_v = Matrix.Translation((0.0, vy, roof_base_z + 1.28)) @ Matrix.Diagonal((0.65, 0.95, 0.35, 1.0))
        bmesh.ops.create_uvsphere(bm_roof, u_segments=10, v_segments=6, radius=1.0, matrix=m_v)
    _bm_to_obj(f"{name}_Roof", bm_roof, mat=mat_roof, parent=root, collection=collection, smooth=True)

    # --- Twin 4-Wheel Bogies + Couplers + Buffers ---
    bm_bogies = bmesh.new()
    wheel_r = 0.78
    rail_top_z = 0.28
    axle_z = rail_top_z + wheel_r
    gauge_half = 1.65
    for bogie_y in (-6.2, 6.2):
        # Side bogie frames
        for sx in (-1.0, 1.0):
            m_bf = Matrix.Translation((sx * (gauge_half + 0.35), bogie_y, axle_z + 0.12)) @ Matrix.Diagonal((0.26, 3.6, 0.65, 1.0))
            bmesh.ops.create_cube(bm_bogies, size=1.0, matrix=m_bf)
        # 2 Axles & 4 Wheels per bogie
        for dy in (-1.15, 1.15):
            ay = bogie_y + dy
            _add_tube_between(
                bm_bogies, Vector((-gauge_half - 0.35, ay, axle_z)), Vector((gauge_half + 0.35, ay, axle_z)), 0.14, 0.14, 10
            )
            for sx in (-1.0, 1.0):
                mw = Matrix.Translation((sx * gauge_half, ay, axle_z)) @ Euler((0.0, math.radians(90), 0.0), "XYZ").to_matrix().to_4x4()
                bmesh.ops.create_cone(bm_bogies, cap_ends=True, segments=18, radius1=wheel_r, radius2=wheel_r, depth=0.28, matrix=mw)

    # Front & rear couplers + twin buffers
    for sy in (-1.0, 1.0):
        cy_base = sy * (car_len * 0.5 + 0.20)
        _add_tube_between(
            bm_bogies, Vector((0.0, cy_base, floor_z - 0.28)), Vector((0.0, cy_base + sy * 1.15, floor_z - 0.28)), 0.18, 0.24, 10
        )
        for sx in (-1.0, 1.0):
            _add_tube_between(
                bm_bogies,
                Vector((sx * 1.85, cy_base, floor_z - 0.20)),
                Vector((sx * 1.85, cy_base + sy * 0.85, floor_z - 0.20)),
                0.14,
                0.28,
                10,
            )
        # Dual tail-light metal housings on rear (-Y) and marker housings on front (+Y)
        for sx in (-1.0, 1.0):
            _add_tube_between(
                bm_bogies,
                Vector((sx * 2.15, sy * (car_len * 0.5 - 0.02), floor_z + 0.95)),
                Vector((sx * 2.15, sy * (car_len * 0.5 + 0.32), floor_z + 0.95)),
                0.26,
                0.26,
                12,
            )
    _bm_to_obj(f"{name}_BogiesAndCouplers", bm_bogies, mat=mat_steel, parent=root, collection=collection, smooth=True)

    # --- Brass Handrails (at all 4 vestibule corners) ---
    bm_rails_brass = bmesh.new()
    for sy in (-1.0, 1.0):
        for sx in (-1.0, 1.0):
            y_bar = sy * (car_len * 0.5 + 0.16)
            x_bar = sx * 1.25
            _add_tube_between(bm_rails_brass, Vector((x_bar, y_bar, floor_z + 0.4)), Vector((x_bar, y_bar, floor_z + 3.4)), 0.055, 0.055, 8)
            _add_tube_between(bm_rails_brass, Vector((x_bar, sy * (car_len * 0.5), floor_z + 0.5)), Vector((x_bar, y_bar, floor_z + 0.5)), 0.045, 0.045, 6)
            _add_tube_between(bm_rails_brass, Vector((x_bar, sy * (car_len * 0.5), floor_z + 3.3)), Vector((x_bar, y_bar, floor_z + 3.3)), 0.045, 0.045, 6)
    _bm_to_obj(f"{name}_BrassHandrails", bm_rails_brass, mat=mat_brass, parent=root, collection=collection, smooth=True)

    # --- Dual Glowing Red Tail-Light Lenses (Rear -Y end) ---
    bm_tl = bmesh.new()
    for sx in (-1.0, 1.0):
        mt = Matrix.Translation((sx * 2.15, -(car_len * 0.5 + 0.33), floor_z + 0.95)) @ Matrix.Diagonal((0.21, 0.10, 0.21, 1.0))
        bmesh.ops.create_uvsphere(bm_tl, u_segments=12, v_segments=8, radius=1.0, matrix=mt)
    _bm_to_obj(f"{name}_TailLights", bm_tl, mat=mat_taillight, parent=root, collection=collection, smooth=True, cast_shadow=False)

    # --- Grounded Railroad Track Bed (Rails + Timber Sleepers) ---
    if with_rails:
        track_len = car_len + 26.0
        bm_track = bmesh.new()
        for sx in (-1.0, 1.0):
            m_rail = Matrix.Translation((sx * gauge_half, 0.0, rail_top_z * 0.5)) @ Matrix.Diagonal((0.18, track_len, rail_top_z, 1.0))
            bmesh.ops.create_cube(bm_track, size=1.0, matrix=m_rail)
        _bm_to_obj(f"{name}_SteelRails", bm_track, mat=mat_steel, parent=root, collection=collection, smooth=False)

        bm_ties = bmesh.new()
        num_ties = int(track_len // 1.8)
        for i in range(num_ties):
            ty = -track_len * 0.5 + (i + 0.5) * (track_len / num_ties)
            m_tie = Matrix.Translation((0.0, ty, 0.07)) @ Matrix.Diagonal((gauge_half * 2.7, 0.42, 0.14, 1.0))
            bmesh.ops.create_cube(bm_ties, size=1.0, matrix=m_tie)
        _bm_to_obj(f"{name}_RailSleepers", bm_ties, mat=mat_sleeper, parent=root, collection=collection, smooth=False)

    if with_station_canopy:
        build_station_canopy(
            f"{name}_StationCanopy",
            location=(car_w * 0.5 + 5.6, 0.0, 0.0),
            length=car_len + 16.0,
            width=10.0,
            collection=collection,
        ).parent = root

    return root


# ---------------------------------------------------------------------------
# 4. Faceted Crystal Prism (Beveled Triangular Glass + Dispersion Shader)
# ---------------------------------------------------------------------------

def build_faceted_prism(
    name: str,
    location=(0.0, 0.0, 0.0),
    scale: float = 1.0,
    collection=None,
):
    """
    Build a genuine beveled equilateral triangular crystal prism with transmissive
    optical glass shader and subtle spectral dispersion edge highlight (never a flat white triangle!).
    """
    root = _make_empty(name, location=location, collection=collection)
    root.scale = Vector((scale, scale, scale))
    root["prop_type"] = "faceted_prism_v11"

    # Optical crystal glass shader (Blender 5.2 Principled BSDF + Dispersion)
    mat_name = f"{name}_CrystalGlassMat"
    if mat_name in bpy.data.materials:
        mat_glass = bpy.data.materials[mat_name]
    else:
        mat_glass = bpy.data.materials.new(mat_name)
        mat_glass.use_nodes = True
        nt = mat_glass.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        # Fresnel-driven spectral iridescence tint on grazing angles
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.35
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.92, 0.98, 1.0, 1.0)
        e1 = ramp.color_ramp.elements.new(0.55)
        e1.color = (0.72, 0.90, 1.0, 1.0)
        ramp.color_ramp.elements[-1].position = 1.0
        ramp.color_ramp.elements[-1].color = (0.98, 0.80, 1.0, 1.0)
        nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

        bsdf.inputs["Roughness"].default_value = 0.04
        bsdf.inputs["IOR"].default_value = 1.54
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.95
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.85
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = 0.03
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (0.78, 0.93, 1.0, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 0.12
        try:
            mat_glass.surface_render_method = "BLENDED"
        except Exception:
            pass

    # Equilateral triangular prism extruded along Y, then beveled on every edge for crisp specular facets
    bm = bmesh.new()
    radius = 0.55
    depth = 1.35
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=3,
        radius1=radius,
        radius2=radius,
        depth=depth,
        matrix=Euler((math.radians(90), 0.0, 0.0), "XYZ").to_matrix().to_4x4(),
    )
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges),
        offset=0.055,
        segments=2,
        affect="EDGES",
        clamp_overlap=True,
    )
    _bm_to_obj(f"{name}_CrystalBody", bm, mat=mat_glass, parent=root, collection=collection, smooth=False)

    # Subtle internal refractive prism core sheen (helps silhouette read clearly in Three.js & Eevee)
    mat_core = _make_principled_mat(
        f"{name}_SpectralCoreMat",
        "#B8F0FF",
        roughness=0.08,
        emission_hex="#9CE8FF",
        emission_strength=0.45,
        alpha=0.22,
    )
    bm_core = bmesh.new()
    bmesh.ops.create_cone(
        bm_core,
        cap_ends=True,
        segments=3,
        radius1=radius * 0.42,
        radius2=radius * 0.42,
        depth=depth * 0.78,
        matrix=Euler((math.radians(90), 0.0, 0.0), "XYZ").to_matrix().to_4x4(),
    )
    _bm_to_obj(f"{name}_SpectralCore", bm_core, mat=mat_core, parent=root, collection=collection, smooth=False, cast_shadow=False)

    return root


# ---------------------------------------------------------------------------
# 5. Organic Bonfire (Charred Poly Haven bark_log PBR + Coal Bed + Embers)
# ---------------------------------------------------------------------------

def build_organic_bonfire(
    name: str,
    location=(0.0, 0.0, 0.0),
    scale: float = 1.0,
    seed: int = 42,
    collection=None,
):
    """
    Build an organic, asymmetric bonfire (never a symmetrical 14-cylinder shuttlecock!):
      - 10 randomized charred logs (using Poly Haven bark_log PBR when available)
      - Irregular stone ring around the fire pit
      - Displaced glowing coal bed at the base
      - Sculpted layered flame tongues & floating ember sparks (visible_shadow=False)
    """
    rng = random.Random(seed)
    root = _make_empty(name, location=location, collection=collection)
    root.scale = Vector((scale, scale, scale))
    root["prop_type"] = "organic_bonfire_v11"

    mat_bark = None
    if make_pbr_material is not None:
        try:
            mat_bark = make_pbr_material(
                f"{name}_CharredBarkPBR", "bark_log", uv_scale=0.55, tint_hex="#3A281E", tint_mix=0.55, roughness_mult=1.05
            )
        except Exception:
            mat_bark = None
    if mat_bark is None:
        mat_bark = _make_principled_mat(f"{name}_CharredBarkFallback", "#36251C", roughness=0.88)

    mat_stone = _make_principled_mat(f"{name}_PitStone", "#524E4A", roughness=0.86)
    mat_coals = _make_principled_mat(
        f"{name}_CoalBed", "#26120B", roughness=0.82, emission_hex="#FF3B08", emission_strength=3.8
    )
    mat_flame_outer = _make_principled_mat(
        f"{name}_FlameOuter", "#FF5A0A", roughness=0.30, emission_hex="#FF5200", emission_strength=6.5, alpha=0.85
    )
    mat_flame_inner = _make_principled_mat(
        f"{name}_FlameInner", "#FFD452", roughness=0.20, emission_hex="#FFCC33", emission_strength=9.5, alpha=0.92
    )

    # --- 10 Asymmetric Stacked Charred Logs (Crisscross + Teepee Mix) ---
    bm_logs = bmesh.new()
    # 4 low base sleeper logs resting on ground
    for i in range(4):
        ang = (math.pi * 0.5 * i) + rng.uniform(-0.28, 0.28)
        dist = rng.uniform(0.35, 0.72)
        cx, cy = math.cos(ang) * dist, math.sin(ang) * dist
        dir_v = Vector((-math.sin(ang), math.cos(ang), 0.0))
        half_len = rng.uniform(1.15, 1.65)
        r0 = rng.uniform(0.20, 0.28)
        r1 = r0 * rng.uniform(0.78, 0.96)
        p0 = Vector((cx, cy, r0 * 0.85)) - dir_v * half_len
        p1 = Vector((cx, cy, r1 * 0.85 + rng.uniform(0.0, 0.18))) + dir_v * half_len
        _add_tube_between(bm_logs, p0, p1, r0, r1, segs=9)

    # 6 angled lean-in logs with organic irregularity
    for i in range(6):
        ang = (2.0 * math.pi * i / 6.0) + rng.uniform(-0.32, 0.32)
        base_r = rng.uniform(1.25, 1.75)
        top_r = rng.uniform(0.10, 0.42)
        top_ang = ang + rng.uniform(-0.45, 0.45)
        p0 = Vector((math.cos(ang) * base_r, math.sin(ang) * base_r, rng.uniform(0.14, 0.26)))
        p1 = Vector((math.cos(top_ang) * top_r, math.sin(top_ang) * top_r, rng.uniform(1.35, 2.05)))
        r0 = rng.uniform(0.17, 0.24)
        r1 = r0 * rng.uniform(0.65, 0.88)
        _add_tube_between(bm_logs, p0, p1, r0, r1, segs=9)

    # Slight organic surface perturbation on log vertices
    for v in bm_logs.verts:
        v.co.x += rng.uniform(-0.025, 0.025)
        v.co.y += rng.uniform(-0.025, 0.025)
        v.co.z = max(0.0, v.co.z + rng.uniform(-0.02, 0.02))
    _bm_to_obj(f"{name}_CharredLogs", bm_logs, mat=mat_bark, parent=root, collection=collection, smooth=True)

    # --- Irregular Stone Ring ---
    bm_stones = bmesh.new()
    num_stones = 11
    for i in range(num_stones):
        ang = (2.0 * math.pi * i / num_stones) + rng.uniform(-0.15, 0.15)
        rad = rng.uniform(1.95, 2.30)
        sx, sy = math.cos(ang) * rad, math.sin(ang) * rad
        m_st = (
            Matrix.Translation((sx, sy, rng.uniform(0.22, 0.34)))
            @ Euler((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), ang), "XYZ").to_matrix().to_4x4()
            @ Matrix.Diagonal((rng.uniform(0.36, 0.56), rng.uniform(0.42, 0.64), rng.uniform(0.26, 0.42), 1.0))
        )
        ret = bmesh.ops.create_icosphere(bm_stones, subdivisions=2, radius=1.0, matrix=m_st)
        for v in ret["verts"]:
            if v.co.z < 0.0:
                v.co.z = 0.0
    _bm_to_obj(f"{name}_StoneRing", bm_stones, mat=mat_stone, parent=root, collection=collection, smooth=False)

    # --- Glowing Coal Bed ---
    bm_coals = bmesh.new()
    bmesh.ops.create_icosphere(bm_coals, subdivisions=3, radius=1.0)
    for v in bm_coals.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        bump = 1.0 + rng.uniform(-0.14, 0.18)
        nz = max(0.0, (z + 0.65) * 0.36 * bump)
        v.co = Vector((x * 1.45 * bump, y * 1.45 * bump, nz))
    _bm_to_obj(f"{name}_CoalBed", bm_coals, mat=mat_coals, parent=root, collection=collection, smooth=True, cast_shadow=False)

    # --- Layered Sculpted Flame Tongues + Rising Embers ---
    bm_outer = bmesh.new()
    for i in range(5):
        ang = (2.0 * math.pi * i / 5.0) + rng.uniform(-0.35, 0.35)
        off_r = rng.uniform(0.15, 0.52)
        h = rng.uniform(1.85, 2.75)
        w = rng.uniform(0.36, 0.55)
        lean_x = rng.uniform(-0.22, 0.22)
        lean_y = rng.uniform(-0.22, 0.22)
        pts = [
            (math.cos(ang) * off_r, math.sin(ang) * off_r, 0.35),
            (math.cos(ang) * off_r * 0.7 + lean_x * 0.4, math.sin(ang) * off_r * 0.7 + lean_y * 0.4, h * 0.45),
            (lean_x, lean_y, h * 0.80),
            (lean_x * 1.4, lean_y * 1.4, h),
        ]
        _add_swept_tube(bm_outer, pts, [w * 0.65, w, w * 0.45, 0.04], segs=8, cap_ends=True)
    _bm_to_obj(f"{name}_FlameOuter", bm_outer, mat=mat_flame_outer, parent=root, collection=collection, smooth=True, cast_shadow=False)

    bm_inner = bmesh.new()
    pts_core = [(0.0, 0.0, 0.35), (0.06, -0.05, 0.95), (-0.04, 0.05, 1.55), (0.02, 0.02, 1.95)]
    _add_swept_tube(bm_inner, pts_core, [0.48, 0.52, 0.26, 0.04], segs=8, cap_ends=True)
    # Floating rising ember sparks
    for _ in range(14):
        ex = rng.uniform(-0.85, 0.85)
        ey = rng.uniform(-0.85, 0.85)
        ez = rng.uniform(1.6, 3.8)
        er = rng.uniform(0.035, 0.075)
        bmesh.ops.create_icosphere(bm_inner, subdivisions=1, radius=er, matrix=Matrix.Translation((ex, ey, ez)))
    _bm_to_obj(f"{name}_FlameInnerEmbers", bm_inner, mat=mat_flame_inner, parent=root, collection=collection, smooth=True, cast_shadow=False)

    return root
