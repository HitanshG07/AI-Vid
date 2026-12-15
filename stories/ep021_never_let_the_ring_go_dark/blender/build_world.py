"""ep021 world: cliffside Mediterranean town, carved stone archway, bell tower, 10k-lantern ring, silver fog,
rain, puddles, rainbow dome, train platform + 3-act CONSTANT lighting (run inside Blender; imported by animate_shots.py).

Layout (studs, +Y north): plaza centre (0,0); archway y=-24 (front faces +Y); cliff railing x=-34; sea/fog to -X;
lane y=40; bell tower (40,30); cat lamp (16,6); bonfire (-6,12); train platform (300,0).
"""
import math
import random

import bpy
from mathutils import Vector

from build_hero_r6 import hexc, lin, solid_mat, box   # noqa: F401  (same folder)
from engine import pbr_cinema_lib as PBR             # Poly Haven CC0 PBR / HDRI / props (tools/fetch_cinema_assets.py)
from engine import hero_props_v11 as HP              # V11 zero-placeholder hero props

R = random.Random(21)
F_STORM, F_PRISM, F_SUNRISE = 1806, 3282, 3606        # shot 18 / 31 / 33 cut frames
F_FOGWAVE0, F_FOGWAVE1, F_FOGSTREET = 1962, 2162, 2391
ARCH_Y, LAMP_XY, TOWER_XY, BONFIRE_XY, TRAIN_X = -24.0, (16.0, 6.0), (40.0, 30.0), (-6.0, 12.0), 300.0
PLATFORM_Z = 1.6          # V11 station canopy deck height (hero_props_v11.build_station_canopy): rail bed sunk by this
PORCH = (-24.0, 49.5, 6.0)
SKY_ROT = 160.0          # puts the spruit_sunrise sun glow behind the -X cliff/sea horizon
PLAZA_CLEAR = [((-30, -32), (32, 24)), ((-30, 34), (70, 46)), ((26, 16), (54, 44)), ((-40, -10), (-28, 30))]


def _constant(id_data):
    from engine.bl52_compat import fcurves_of
    ad = getattr(id_data, "animation_data", None)
    if ad and ad.action:
        for fc in fcurves_of(ad.action, id_data):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def sock_keys(sock, frames_vals):
    for f, v in frames_vals:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)


def node_tree_constant(nt):
    from engine.bl52_compat import fcurves_of
    if nt.animation_data and nt.animation_data.action:
        for fc in fcurves_of(nt.animation_data.action, nt):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def vis_window(ob, f_on, f_off=None):
    """hide_render/viewport True outside [f_on, f_off) (CONSTANT)."""
    keys = [(0, True), (f_on, False)] + ([(f_off, True)] if f_off else [])
    for f, h in keys:
        ob.hide_render = h; ob.keyframe_insert("hide_render", frame=f)
    _constant(ob)


def vis_tree(root, f_on, f_off=None):
    """vis_window on an Empty-rooted prop and every descendant (hide_render on an Empty does not hide children)."""
    for o in [root] + list(root.children_recursive):
        vis_window(o, f_on, f_off)


def fit(root, size, axis=None):
    """Uniformly scale an Empty-rooted prop so its world bbox extent (max over `axis` indices, default xyz) == size."""
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in root.children_recursive if o.type == "MESH" for c in o.bound_box]
    ext = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
    cur = max(ext[i] for i in (axis or (0, 1, 2)))
    root.scale = root.scale * (size / cur)
    bpy.context.view_layer.update()
    return root


# ---------------------------------------------------------------- materials
def mat_cobble(wet):
    """Warm cobbles; `wet` Value node (keyed per act) drops roughness to 0.08 in noise-masked puddle zones."""
    m = bpy.data.materials.new("Cobble")
    nt = m.node_tree; N = nt.nodes.new; L = nt.links.new
    b = nt.nodes["Principled BSDF"]
    tc = N("ShaderNodeTexCoord")
    vor = N("ShaderNodeTexVoronoi"); vor.feature = "DISTANCE_TO_EDGE"; vor.inputs["Scale"].default_value = 0.9
    L(tc.outputs["Object"], vor.inputs["Vector"])
    vor2 = N("ShaderNodeTexVoronoi"); vor2.inputs["Scale"].default_value = 0.9
    L(tc.outputs["Object"], vor2.inputs["Vector"])
    ramp = N("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*lin(hexc("#8A7A68")), 1)
    ramp.color_ramp.elements[1].color = (*lin(hexc("#B8A48A")), 1)
    L(vor2.outputs["Color"], ramp.inputs["Fac"])
    grout = N("ShaderNodeMath"); grout.operation = "LESS_THAN"; grout.inputs[1].default_value = 0.06
    L(vor.outputs["Distance"], grout.inputs[0])
    mix = N("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[7].default_value = (*lin(hexc("#4C433B")), 1)
    L(grout.outputs[0], mix.inputs[0]); L(ramp.outputs["Color"], mix.inputs[6])
    bump = N("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35
    L(vor.outputs["Distance"], bump.inputs["Height"]); L(bump.outputs[0], b.inputs["Normal"])
    noise = N("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 0.05
    L(tc.outputs["Object"], noise.inputs["Vector"])
    pm = N("ShaderNodeMapRange"); pm.inputs["From Min"].default_value = 0.5; pm.inputs["From Max"].default_value = 0.56
    L(noise.outputs["Fac"], pm.inputs["Value"])
    wetv = N("ShaderNodeValue"); wetv.name = "Wet"; wetv.outputs[0].default_value = 0.0
    wm = N("ShaderNodeMath"); wm.operation = "MULTIPLY"; L(pm.outputs[0], wm.inputs[0]); L(wetv.outputs[0], wm.inputs[1])
    gloss = N("ShaderNodeMapRange")              # wet base 0.32, puddle 0.08, dry 0.62
    L(wetv.outputs[0], gloss.inputs["Value"]); gloss.inputs["To Min"].default_value = 0.62; gloss.inputs["To Max"].default_value = 0.32
    rr = N("ShaderNodeMix"); rr.data_type = "FLOAT"; rr.inputs["B"].default_value = 0.08
    L(wm.outputs[0], rr.inputs["Factor"]); L(gloss.outputs["Result"], rr.inputs["A"])
    L(rr.outputs["Result"], b.inputs["Roughness"])
    dark = N("ShaderNodeMix"); dark.data_type = "RGBA"; dark.blend_type = "MULTIPLY"
    dark.inputs[7].default_value = (0.55, 0.58, 0.62, 1)
    L(wetv.outputs[0], dark.inputs[0]); L(mix.outputs[2], dark.inputs[6]); L(dark.outputs[2], b.inputs["Base Color"])
    sock_keys(wetv.outputs[0], wet)
    node_tree_constant(nt)
    return m


def add_bump(m, strength=0.30, scale=1.2):
    """Procedural noise bump so walls/stone read as plaster and masonry, not flat boxes."""
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = scale, 8.0
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


def mat_emit(name, srgb, strength):
    m = solid_mat(name, srgb, 0.5, emit=srgb, strength=strength, coat=0)
    return m


def mat_volume(name, srgb, density, emit=0.0, wisp=0.0, scatter=None):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (*lin(hexc(scatter) if scatter else srgb), 1)
    v.inputs["Density"].default_value = density
    v.inputs["Anisotropy"].default_value = 0.35
    v.inputs["Emission Color"].default_value = (*lin(srgb), 1)
    v.inputs["Emission Strength"].default_value = emit
    nt.links.new(v.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    if wisp:                                    # billowing density: noise * base (soft, torn edges instead of a slab)
        tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = wisp, 6.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.42; mr.inputs["From Max"].default_value = 0.68
        nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = density
        nt.links.new(mr.outputs["Result"], mul.inputs[0]); nt.links.new(mul.outputs[0], v.inputs["Density"])
        v["density_mul"] = mul.name
    return m, v


def volume_obj(name, size, loc, mat, noise=0.0, ball=False, res=48, billow=False):
    """True Volume object (Geometry Nodes Volume Cube -> 'density' grid) so fog/smoke/steam are volumes, not solid boxes.
    noise = billow scale (studs^-1) for torn edges; ball = spherical falloff (smoke puffs)."""
    ng = bpy.data.node_groups.new(f"{name}_GN", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes.new, ng.links.new
    vc = N("GeometryNodeVolumeCube")
    hx, hy, hz = (s / 2 for s in size)
    vc.inputs["Min"].default_value = (-hx, -hy, -hz); vc.inputs["Max"].default_value = (hx, hy, hz)
    big = max(size)
    for ax, s in zip("XYZ", size):
        vc.inputs[f"Resolution {ax}"].default_value = max(8, int(res * s / big))
    dens = None
    if noise:
        nz = N("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = noise; nz.inputs["Detail"].default_value = 5.0
        mr = N("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.40; mr.inputs["From Max"].default_value = 0.66
        L(nz.outputs["Fac"], mr.inputs["Value"]); dens = mr.outputs["Result"]
    if ball:
        pos = N("GeometryNodeInputPosition"); ln = N("ShaderNodeVectorMath"); ln.operation = "LENGTH"
        fo = N("ShaderNodeMapRange"); fo.inputs["From Min"].default_value = 0.0; fo.inputs["From Max"].default_value = min(hx, hy, hz)
        fo.inputs["To Min"].default_value = 1.0; fo.inputs["To Max"].default_value = 0.0
        L(pos.outputs[0], ln.inputs[0]); L(ln.outputs["Value"], fo.inputs["Value"])
        if dens is None:
            dens = fo.outputs["Result"]
        else:
            m = N("ShaderNodeMath"); m.operation = "MULTIPLY"; L(dens, m.inputs[0]); L(fo.outputs["Result"], m.inputs[1]); dens = m.outputs[0]
    if billow:                                   # rolling cloud-bank silhouette: noisy top edge + noisy town-facing (+X) edge
        pos = N("GeometryNodeInputPosition"); sp = N("ShaderNodeSeparateXYZ"); L(pos.outputs[0], sp.inputs[0])
        bn = N("ShaderNodeTexNoise"); bn.inputs["Scale"].default_value = 0.025; bn.inputs["Detail"].default_value = 3.0
        for edge, axis, half in (("top", "Z", hz), ("front", "X", hx)):
            thr = N("ShaderNodeMapRange"); L(bn.outputs["Fac"], thr.inputs["Value"])
            thr.inputs["From Min"].default_value, thr.inputs["From Max"].default_value = 0.3, 0.7
            thr.inputs["To Min"].default_value, thr.inputs["To Max"].default_value = -0.1 * half, 0.95 * half
            d_ = N("ShaderNodeMath"); d_.operation = "SUBTRACT"; L(thr.outputs["Result"], d_.inputs[0]); L(sp.outputs[axis], d_.inputs[1])
            fall = N("ShaderNodeMath"); fall.operation = "MULTIPLY"; fall.use_clamp = True; fall.inputs[1].default_value = 3.0 / half
            L(d_.outputs[0], fall.inputs[0])
            if dens is None:
                dens = fall.outputs[0]
            else:
                mm = N("ShaderNodeMath"); mm.operation = "MULTIPLY"; L(dens, mm.inputs[0]); L(fall.outputs[0], mm.inputs[1]); dens = mm.outputs[0]
    if dens is not None:
        L(dens, vc.inputs["Density"])
    sm = N("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value = mat     # GN output drops data materials
    out = N("NodeGroupOutput"); L(vc.outputs[0], sm.inputs["Geometry"]); L(sm.outputs[0], out.inputs[0])
    vol = bpy.data.volumes.new(name); vol.materials.append(mat)
    ob = bpy.data.objects.new(name, vol); bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.modifiers.new("volume", "NODES").node_group = ng
    return ob


# ---------------------------------------------------------------- pieces
def ground(wet):
    dry = PBR.make_pbr_material("Cobble_Dry", "cobblestone", uv_scale=0.15, tint_hex="#E8C9A0", tint_mix=0.25)
    wetm = PBR.make_pbr_material("Cobble_Wet", "cobblestone", uv_scale=0.15, tint_hex="#C8CCD4", tint_mix=0.15,
                                 wet_puddle=0.85)
    for nm, mat, on, off in (("Ground_Cobble", dry, 0, F_STORM), ("Ground_CobbleWet", wetm, F_STORM, None)):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(62, 10, 0.0 if off else 0.002))
        g = bpy.context.object; g.name = nm; g.scale = (196, 400, 1)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)   # box projection in studs
        g.data.materials.append(mat)
        if on:
            vis_window(g, on)
        else:
            for f, h in ((0, False), (off, True)):
                g.hide_render = h; g.keyframe_insert("hide_render", frame=f)
            _constant(g)
    # cliff + lower terraces toward -X, sea beyond
    rock = PBR.make_pbr_material("CliffRock", "cliff_rock", uv_scale=0.06)
    for i in range(4):
        x0 = -36 - i * 18
        box(f"Terrace{i}", (18, 260, 14 + i * 9), (x0 - 9, 10, -7 - i * 9 - i * 4.5 + 0.0), rock, bevel=0.6)
    for i, (rx, ry, rz) in enumerate(((-56, -30, -9), (-58, 40, -9), (-75, 10, -18), (-92, -60, -27))):
        PBR.import_polyhaven_prop("cliff_rocks", name=f"PH_CliffRocks{i}", location=(rx, ry, rz), rotation_z_deg=i * 70,
                                  scale=3.57 * 0.8)
    sea = solid_mat("Sea", hexc("#1C3A4A"), 0.06, coat=0.5)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(-300, 10, -40)); s = bpy.context.object
    s.name = "Sea"; s.scale = (400, 800, 1); s.data.materials.append(sea)
    # distant hills to enclose the horizon (east/north)
    # (horizon enclosure now comes from the HDRI skies; no primitive hill domes)


STUCCO = ("#E8D3B0", "#D9A86C", "#C97B5A", "#EBC8A8", "#D8B48A", "#BF8F6A", "#F0E2C6", "#D68C6E")


def house(i, x, y, z, win_mat, roof_mat):
    w, d, h = R.uniform(8, 13), R.uniform(8, 12), R.uniform(9, 17)
    tint = R.choice(STUCCO)
    wall = PBR.make_pbr_material(f"Plaster_{tint}", "plaster_wall", uv_scale=0.12, tint_hex=tint, tint_mix=0.6)
    box(f"House{i}", (w, d, h), (x, y, z + h / 2), wall, bevel=0.45)
    frame = bpy.data.materials.get("WinFrame") or solid_mat("WinFrame", hexc("#2A1E16"), 0.7, coat=0)
    ridge = bpy.data.materials.get("RoofRidge") or solid_mat("RoofRidge", hexc("#6A2A18"), 0.6, coat=0)
    gable_roof(f"Roof{i}", x, y, z + h, w, d, roof_mat)
    box(f"Ridge{i}", (w + 1.4, 0.55, 0.45), (x, y, z + h + d * 0.36 + 0.12), ridge, bevel=0.08)
    for side in (-1, 1):                                   # warm windows on both long faces
        for k in range(2):
            for lvl in range(int(h // 5)):
                wx = x + (k - 0.5) * w * 0.45
                fz = z + 3 + lvl * 4.8
                box(f"WinFrame{i}", (1.9, 0.16, 2.5), (wx, y + side * (d / 2 + 0.02), fz), frame, bevel=0.03)   # dark recessed frame
                o = box(f"Win{i}", (1.4, 0.2, 2.0), (wx, y + side * (d / 2 + 0.05), fz), win_mat, bevel=0)
                o.visible_shadow = False


def gable_roof(name, x, y, z0, w, d, mat, over=0.6, pitch=0.36):
    """Clean pitched gable roof (ridge along X) sitting exactly on the wall top: two slopes + two gable ends."""
    import bmesh
    hw, hd, zr = w / 2 + over, d / 2 + over, z0 + d * pitch
    v = [(x - hw, y - hd, z0), (x + hw, y - hd, z0), (x + hw, y + hd, z0), (x - hw, y + hd, z0),
         (x - hw, y, zr), (x + hw, y, zr)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], [(0, 1, 5, 4), (3, 4, 5, 2), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)])
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    sol = ob.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.35
    return ob


def town(win_mat):
    roof = PBR.make_pbr_material("Terracotta", "roof_tiles", uv_scale=0.18, tint_hex="#C8603A", tint_mix=0.35)
    n, tries = 0, 0
    while n < 70 and tries < 4000:
        tries += 1
        x, y = R.uniform(-30, 110), R.uniform(-90, 130)
        if any(a[0] - 7 < x < b[0] + 7 and a[1] - 7 < y < b[1] + 7 for a, b in PLAZA_CLEAR):
            continue
        if math.hypot(x - TOWER_XY[0], y - TOWER_XY[1]) < 14:
            continue
        house(n, x, y, 0.0, win_mat, roof); n += 1
    for k in range(26):                                     # lower terraces down the cliff (shot 1 / 2 / 20 / 32 vistas)
        t = k % 3 + 1                                      # terraces 1-3 only: the ridge view over the sea stays open
        house(100 + k, -45 - t * 18 + R.uniform(-3, 3), -110 + (k // 3) * 30 + R.uniform(-6, 6), -9.0 * t, win_mat, roof)
    return roof


def text_obj(name, body, center, width, height, mat):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.align_x, cu.align_y, cu.size, cu.extrude, cu.space_line = body, "CENTER", "CENTER", 1.0, 0.18, 0.95
    for f in ("C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        try:
            cu.font = bpy.data.fonts.load(f, check_existing=True); break
        except Exception:
            pass
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat)
    o.rotation_euler = (math.pi / 2, 0, math.pi)            # stands in XZ, normal +Y: reads left-to-right from +Y
    bpy.context.view_layer.update()
    k = min(width / max(o.dimensions.x, 1e-3), height / max(o.dimensions.y, 1e-3))
    o.scale = (k, k, k)
    o.location = center
    return o


def archway():
    stone = PBR.make_pbr_material("ArchStone", "stone_wall", uv_scale=0.14, tint_hex="#EADCC0", tint_mix=0.45)
    y = ARCH_Y
    for sx in (-1, 1):
        box(f"ArchPier{sx}", (5, 5, 18), (sx * 16, y, 9), stone, bevel=0.5)
        box(f"ArchCap{sx}", (6, 6, 1.2), (sx * 16, y, 18.6), stone, bevel=0.2)
    box("ArchLintel", (40, 5, 8), (0, y, 23), stone, bevel=0.55)
    box("ArchCornice", (42, 6, 1.2), (0, y, 27.6), stone, bevel=0.2)
    carved = solid_mat("CarvedLetters", hexc("#F4E7C8"), 0.5, emit=hexc("#FFE2A8"), strength=0.35, coat=0)   # light letters on dark textured stone
    fy = y + 2.5 + 0.02
    t1 = text_obj("Sign_Rule", "NEVER LET THE RING\nGO DARK", (0, fy, 23), 34.0, 6.4, carved)
    t2 = text_obj("Sign_New", "EVERY PUDDLE\nHOLDS A LIGHT", (0, fy, 23), 34.0, 6.4, carved)
    t1.hide_render = False
    for f, h in ((0, False), (3786, True)):                # shot 35: rule rewritten
        t1.hide_render = h; t1.keyframe_insert("hide_render", frame=f)
    _constant(t1)
    vis_window(t2, 3786)
    sconce = mat_emit("Sconce", hexc("#FFB347"), 8)
    for sx in (-1, 1):
        o = box(f"Sconce{sx}", (0.7, 0.7, 1.0), (sx * 16, y + 2.9, 14), sconce, bevel=0.05); o.visible_shadow = False
        bpy.ops.object.light_add(type="POINT", location=(sx * 16, y + 4, 14))
        L = bpy.context.object; L.name = f"SconceLight{sx}"; L.data.energy = 600; L.data.color = lin(hexc("#FFB347"))
        L.data.use_shadow = False
    return t1, t2


def streetlamp(name, x, y, lit_mat, h=11.0):
    """Imported CC0 wrought-iron street lamp scaled to h studs; returns (top-centre Vector, light, pole radius)."""
    root = PBR.import_polyhaven_prop("street_lamp", name=f"PH_{name}", location=(x, y, 0), scale=3.57 * h / 13.82)
    bpy.context.view_layer.update()
    ms = [o for o in root.children_recursive if o.type == "MESH"]
    pts = [o.matrix_world @ v.co for o in ms for v in o.data.vertices]
    top = max(p.z for p in pts)
    head = [p for p in pts if p.z > top - 0.25 * h]
    hc = Vector((sum(p.x for p in head) / len(head), sum(p.y for p in head) / len(head), top))
    pole = [p for p in pts if 1.5 < p.z < 5.0]
    pr = max((Vector((p.x - x, p.y - y)).length for p in pole), default=0.3)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35, location=(hc.x, hc.y, top - 0.12 * h))
    gl = bpy.context.object; gl.name = f"{name}_Glass"; gl.data.materials.append(lit_mat); gl.visible_shadow = False
    bpy.ops.object.light_add(type="POINT", location=(hc.x, hc.y, top - 0.14 * h))
    L = bpy.context.object; L.name = f"{name}_Light"; L.data.energy = 900; L.data.color = lin(hexc("#FFB347"))
    L.data.use_shadow = False; L.data.shadow_soft_size = 0.6
    return hc, L, pr


def bell_tower():
    x, y = TOWER_XY
    stone = PBR.make_pbr_material("TowerStone", "stone_wall", uv_scale=0.14, tint_hex="#D8C4A2", tint_mix=0.4)
    wood = PBR.make_pbr_material("TowerWood", "wood_planks", uv_scale=0.3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"TowerPillar{sx}{sy}", (2.2, 2.2, 40), (x + sx * 6.5, y + sy * 6.5, 20), stone, bevel=0.2)
    for z in (13, 26):
        for (dx, dy), (wx, wy) in (((0, -6.5), (15.4, 1.2)), ((0, 6.5), (15.4, 1.2)), ((-6.5, 0), (1.2, 15.4)), ((6.5, 0), (1.2, 15.4))):
            box(f"TowerBand{z}", (wx, wy, 1.6), (x + dx, y + dy, z), stone, bevel=0.1)
    box("TowerFloor", (14, 14, 0.6), (x, y, 30), wood, bevel=0.05)
    box("TowerRoofBase", (16, 16, 1.4), (x, y, 40.6), stone, bevel=0.2)
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=12, depth=9, location=(x, y, 45.8), rotation=(0, 0, math.pi / 4))
    r = bpy.context.object; r.name = "TowerRoof"; r.data.materials.append(bpy.data.materials["Terracotta"])
    bpy.ops.mesh.primitive_cylinder_add(radius=0.9, depth=30, location=(x, y, 15)); c = bpy.context.object
    c.name = "TowerCore"; c.data.materials.append(stone)
    steps, path = 36, []                                   # spiral stair: 36 steps, 0 -> 30 studs
    for i in range(steps):
        a = math.radians(i * 22.5)
        z = (i + 1) * 30 / (steps + 1)
        cx, cy = x + math.cos(a) * 3.6, y + math.sin(a) * 3.6
        st = box(f"Stair{i}", (4.4, 1.15, 0.5), (cx, cy, z - 0.25), wood, bevel=0.04)
        st.rotation_euler.z = a + math.pi / 2
        path.append((cx, cy, z, a))
    bpy.ops.object.light_add(type="AREA", location=(x, y - 3, 24)); tf = bpy.context.object
    tf.name = "TowerFill"; tf.data.energy, tf.data.size, tf.data.color = 1800, 9, (0.75, 0.85, 1.0)
    tf.data.use_shadow = False; tf.rotation_euler = (math.radians(35), 0, 0)
    bronze = solid_mat("Bronze", hexc("#8C6A3A"), 0.28, coat=0.3)
    bpy.ops.mesh.primitive_cone_add(radius1=2.2, radius2=1.0, depth=3.2, location=(x, y, 35)); b = bpy.context.object
    b.name = "Bell"; b.data.materials.append(bronze)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=1.3, location=(x + 3.4, y - 2.6, 34.2)); lant = bpy.context.object
    lant.name = "TowerEmber"; lant.data.materials.append(mat_emit("EmberGlass", hexc("#FFB347"), 14)); lant.visible_shadow = False
    bpy.ops.object.light_add(type="POINT", location=(x + 3.4, y - 3.2, 35.2)); L = bpy.context.object
    L.name = "TowerEmberLight"; L.data.energy = 250; L.data.color = lin(hexc("#FFB347")); L.data.use_shadow = False
    return path, lant


def lantern_ring():
    """~3200 instanced paper lanterns; per-instance emission dies in a domino wave as `Douse` (0->1) rises (shot 19)."""
    me = bpy.data.meshes.new("LanternPts")
    pts = []
    for _ in range(3200):
        a = R.uniform(0, 2 * math.pi); r = R.uniform(40, 260)
        pts.append((math.cos(a) * r - 30, math.sin(a) * r, R.uniform(30, 150) + r * 0.15))
    me.from_pydata(pts, [], [])
    me.transform(__import__("mathutils").Matrix.Translation((0, 0, -200)))
    host = bpy.data.objects.new("LanternRing", me); bpy.context.scene.collection.objects.link(host)
    host.location.z = 200
    host.instance_type = "VERTS"
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.9, depth=1.8, location=(0, 0, -500))
    lan = bpy.context.object; lan.name = "LanternPaper"
    for v in lan.data.vertices:                             # taper: wider top
        if v.co.z > 0:
            v.co.x *= 1.25; v.co.y *= 1.25
    lan.parent = host; lan.location = (0, 0, 0)
    lan.visible_shadow = False
    m = bpy.data.materials.new("LanternGlow")
    nt = m.node_tree; N = nt.nodes.new; L = nt.links.new
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(hexc("#3A2A20")), 1)
    b.inputs["Emission Color"].default_value = (*lin(hexc("#FFB347")), 1)
    oi = N("ShaderNodeObjectInfo")
    douse = N("ShaderNodeValue"); douse.name = "Douse"
    sub = N("ShaderNodeMath"); sub.operation = "SUBTRACT"
    L(douse.outputs[0], sub.inputs[0]); L(oi.outputs["Random"], sub.inputs[1])
    off = N("ShaderNodeMath"); off.operation = "MULTIPLY"; off.use_clamp = True; off.inputs[1].default_value = 8.0
    L(sub.outputs[0], off.inputs[0])
    on = N("ShaderNodeMapRange"); on.inputs["To Min"].default_value = 9.0; on.inputs["To Max"].default_value = 0.0
    L(off.outputs[0], on.inputs["Value"]); L(on.outputs["Result"], b.inputs["Emission Strength"])
    lan.data.materials.append(m)
    douse.outputs[0].default_value = -0.2
    for f, v in ((0, -0.2), (1962, -0.2), (2045, 1.2), (3395, 1.2), (3396, -0.2)):   # wave in shot 19; relit gold at shot 32
        douse.outputs[0].default_value = v
        douse.outputs[0].keyframe_insert("default_value", frame=f)
    # drift up slowly all film
    host.keyframe_insert("location", index=2, frame=0)
    host.location.z = 214; host.keyframe_insert("location", index=2, frame=4109)
    return host


def fog():
    """FogWall (act 1 far out at sea -> act 2 surges to the cliff and over the street) + StreetFog (act 2 ground haze)."""
    m, v = mat_volume("SilverFog", hexc("#C9D2DC"), 0.07, emit=0.35, scatter="#5A6068")
    w = bpy.data.objects.new("FogWall", None); bpy.context.scene.collection.objects.link(w)   # parent of the dome bank
    w.location = (-260, 10, 0)
    rr = random.Random(7)
    for k in range(18):                          # multi-height overlapping cloud domes, feathered noise density
        rad = rr.uniform(16, 30)
        dome = volume_obj(f"FogDome{k}", (2 * rad, 2 * rad, 2 * rad * 0.8),
                          (-260 + rr.uniform(-14, 14), -160 + k * 19 + rr.uniform(-6, 6), rr.uniform(-4, 16)), m,
                          noise=0.07, ball=True, res=40)
        dome.parent = w; dome.matrix_parent_inverse = w.matrix_world.inverted()
    for f, e in ((0, 0.03), (F_STORM, 0.05), (F_PRISM, 0.04), (F_SUNRISE, 0.02)):       # silver glow per act (CONSTANT)
        v.inputs["Emission Strength"].default_value = e; v.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
    node_tree_constant(m.node_tree)
    # Eevee froxels veil anything within ~60 studs in front of a big volume: the wave crests over the lower cliff
    # terraces (x -105 / -85) and the in-street fog is the thin StreetFog layer. Height keyed: low horizon band in act 1.
    for f, x in ((0, -260), (F_FOGWAVE0, -260), (F_FOGWAVE1, -105), (F_FOGSTREET, -85), (F_PRISM, -85), (3500, -260)):
        w.location.x = x; w.keyframe_insert("location", index=0, frame=f)
    for f, sz in ((0, 0.6), (F_FOGWAVE0, 0.6), (F_FOGWAVE1, 1.5), (F_PRISM, 1.5), (3500, 0.6)):
        w.scale.z = sz; w.keyframe_insert("scale", index=2, frame=f)
    m2, v2 = mat_volume("StreetFogMat", hexc("#BFC8D2"), 0.0, emit=0.01, scatter="#5A6068")
    s = volume_obj("StreetFog", (220, 240, 10), (10, 10, 5), m2, noise=0.08, res=96)
    for f, d in ((0, 0.0), (F_FOGSTREET, 0.0), (2420, 0.004), (F_PRISM, 0.003), (3330, 0.003), (3520, 0.0)):
        v2.inputs["Density"].default_value = d; v2.inputs["Density"].keyframe_insert("default_value", frame=f)
    vis_window(s, F_FOGSTREET, 3560)
    return w, s


def rain():
    """Thin streak cloud over the town, looping fall (cyclic fcurve). visible_shadow False (shadow speed rule)."""
    pts = bpy.data.meshes.new("SV_RainPts")
    pts.from_pydata([(R.uniform(-80, 90), R.uniform(-70, 90), R.uniform(0, 120)) for _ in range(9000)], [], [])
    o = bpy.data.objects.new("SV_Rain", pts); bpy.context.scene.collection.objects.link(o)
    o.instance_type = "VERTS"
    me = bpy.data.meshes.new("SV_RainStreak")
    me.from_pydata([(0, 0, 0), (0.025, 0, 0), (0.025, 0.02, 2.6), (0, 0.02, 2.6)], [], [(0, 1, 2, 3)])
    streak = bpy.data.objects.new("SV_RainStreak", me); bpy.context.scene.collection.objects.link(streak)
    streak.parent = o
    m = bpy.data.materials.new("RainMat"); m.surface_render_method = "BLENDED"
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.8, 0.86, 0.95, 1); b.inputs["Alpha"].default_value = 0.35
    b.inputs["Emission Color"].default_value = (0.7, 0.8, 0.95, 1); b.inputs["Emission Strength"].default_value = 0.6
    streak.data.materials.append(m)
    streak.visible_shadow = False
    from engine.bl52_compat import fcurves_of
    o.location.z = 0; o.keyframe_insert("location", index=2, frame=0)
    o.location.z = -30; o.keyframe_insert("location", index=2, frame=20)
    for fc in fcurves_of(o.animation_data.action, o):
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
        fc.modifiers.new("CYCLES")
    vis_window(o, F_STORM, 3396)
    vis_window(streak, F_STORM, 3396)
    return o


def puddles():
    m = solid_mat("PuddleMirror", hexc("#20262E"), 0.04, coat=0.6)
    out = []
    spots = [(R.uniform(-26, 30), R.uniform(-22, 22)) for _ in range(34)] + \
            [(R.uniform(-30, 70), R.uniform(36, 44)) for _ in range(14)] + [(4, -12), (0, -18), (-3, -14), (36, 22), (46, 24)]
    for i, (x, y) in enumerate(spots):
        bpy.ops.mesh.primitive_circle_add(vertices=20, radius=1, fill_type="NGON", location=(x, y, 0.025))
        p = bpy.context.object; p.name = f"Puddle{i}"; p.scale = (R.uniform(1.2, 3.2), R.uniform(0.8, 2.2), 1)
        p.rotation_euler.z = R.uniform(0, math.pi); p.data.materials.append(m)
        vis_window(p, F_STORM)
        out.append(p)
    return out


def rainbow_dome(puddle_objs, ember):
    """Act-3 FWOOSH: lance from the tower ember to the square puddle, then puddle beams -> dome of rainbow beams."""
    beams = []
    src = ember.location.copy()
    hub = Vector((4, -12, 0.05))

    def beam(i, a, b, f0, f1, hue, wide=7.0):
        d = b - a
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.8, radius2=wide, depth=1, location=(0, 0, 0.5),
                                        end_fill_type="NOTHING")
        o = bpy.context.object; o.name = f"Beam{i}"
        bpy.ops.object.transform_apply(location=True)
        o.location = a
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        pal = ("#FFC94A", "#4AE3FF", "#FF5AD2", "#3CF5A0")                   # gold / cyan / magenta / emerald
        c = lin(hexc(pal[int(hue * 100) % 4]))
        mm = bpy.data.materials.new(f"BeamMat{i}"); mm.surface_render_method = "BLENDED"; mm.use_backface_culling = False
        nt_ = mm.node_tree; nt_.nodes.remove(nt_.nodes["Principled BSDF"])
        tc_ = nt_.nodes.new("ShaderNodeTexCoord"); sp_ = nt_.nodes.new("ShaderNodeSeparateXYZ")
        fr_ = nt_.nodes.new("ShaderNodeFloatCurve")                     # 0 at both ends, 1 through the middle
        cv = fr_.mapping.curves[0]; cv.points[0].location = (0, 0); cv.points[1].location = (1, 0)
        cv.points.new(0.18, 1.0); cv.points.new(0.65, 1.0); fr_.mapping.update()
        em_ = nt_.nodes.new("ShaderNodeEmission"); em_.inputs["Color"].default_value = (*c, 1)
        st_ = nt_.nodes.new("ShaderNodeMath"); st_.operation = "MULTIPLY"; st_.inputs[1].default_value = 3.2
        tr_ = nt_.nodes.new("ShaderNodeBsdfTransparent"); ad_ = nt_.nodes.new("ShaderNodeAddShader")
        nt_.links.new(tc_.outputs["Generated"], sp_.inputs[0]); nt_.links.new(sp_.outputs["Z"], fr_.inputs["Value"])
        nt_.links.new(fr_.outputs[0], st_.inputs[0]); nt_.links.new(st_.outputs[0], em_.inputs["Strength"])
        nt_.links.new(tr_.outputs[0], ad_.inputs[0]); nt_.links.new(em_.outputs[0], ad_.inputs[1])
        nt_.links.new(ad_.outputs[0], nt_.nodes["Material Output"].inputs["Surface"])    # transparent + additive light
        o.data.materials.append(mm); o.visible_shadow = False
        o.scale = (1, 1, 0.001); o.keyframe_insert("scale", index=2, frame=f0)
        o.scale = (1, 1, d.length); o.keyframe_insert("scale", index=2, frame=f1)
        vis_window(o, f0, F_SUNRISE if i else 3396)
        beams.append(o)

    beam(0, src, hub, F_PRISM, F_PRISM + 8, 0.12, wide=3.0)
    for n in range(1, 15):                       # 14 shafts fanning up/out from the tower over the plaza (away from cam 32)
        ang = math.radians(195 + (n - 1) * 150 / 13); el = math.radians(16 + (n % 4) * 9)
        b = src + Vector((math.cos(ang) * math.cos(el), math.sin(ang) * math.cos(el), math.sin(el))) * 450
        f0 = F_PRISM + 12 + n * 3
        beam(n, src, b, f0, f0 + 20, n / 100, wide=30.0)
    # translucent rainbow canopy arching over the town
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1, location=(5, 5, -30))
    dm = bpy.context.object; dm.name = "RainbowDome"; dm.visible_shadow = False
    cm = bpy.data.materials.new("RainbowCanopy"); cm.surface_render_method = "BLENDED"; cm.use_backface_culling = False
    nt = cm.node_tree; cb = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); rp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sp.inputs[0]); nt.links.new(sp.outputs["Z"], rp.inputs["Fac"])
    import colorsys
    els = rp.color_ramp.elements
    els[0].position, els[1].position = 0.55, 0.98
    for j in range(7):
        e = els[j] if j < 2 else els.new(0.55 + j * 0.06)
        e.position = 0.55 + j * 0.06
        e.color = (*lin(hexc(("#FFD27D", "#8FF0FF")[j % 2])), 1)
    nt.links.new(rp.outputs["Color"], cb.inputs["Base Color"]); nt.links.new(rp.outputs["Color"], cb.inputs["Emission Color"])
    cb.inputs["Emission Strength"].default_value = 1.2; cb.inputs["Alpha"].default_value = 0.0175
    dm.data.materials.append(cm)
    for f, s_ in ((F_PRISM + 30, 1.0), (F_PRISM + 110, 150.0)):
        dm.scale = (s_, s_, s_ * 0.7); dm.keyframe_insert("scale", frame=f)
    vis_window(dm, F_PRISM + 30, F_SUNRISE)
    flash = mat_emit("FlashCore", hexc("#FFF3C8"), 60)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=3, location=hub); fl = bpy.context.object
    fl.name = "FlashCore"; fl.data.materials.append(flash); fl.visible_shadow = False
    fl.scale = (0.01,) * 3; fl.keyframe_insert("scale", frame=F_PRISM)
    fl.scale = (3,) * 3; fl.keyframe_insert("scale", frame=F_PRISM + 6)
    fl.scale = (0.01,) * 3; fl.keyframe_insert("scale", frame=F_PRISM + 20)
    vis_window(fl, F_PRISM, F_PRISM + 21)
    return beams


def bonfire():
    x, y = BONFIRE_XY
    pyre = fit(HP.build_organic_bonfire("Bonfire", location=(x, y, 0), seed=21), 6.5, axis=(0, 1))   # V11 organic pyre
    vis_tree(pyre, 2163, 2508)              # pyre only in shots 21-23 (never blocks plaza wides)
    flames = [bpy.data.objects[f"Bonfire_{n}"] for n in ("FlameOuter", "FlameInnerEmbers")]
    bpy.ops.object.light_add(type="POINT", location=(x, y, 2.6)); el = bpy.context.object
    el.name = "EmberGlow"; el.data.energy, el.data.color, el.data.use_shadow = 400, lin(hexc("#FF7A2A")), False
    vis_window(el, 2163, 2340)
    pm, _ = mat_volume("SmokePuff", hexc("#8A8D93"), 0.18)
    for j in range(4):                                     # translucent billowing grey puffs rising off the pyre
        pf = volume_obj(f"SmokePuff{j}", (5, 5, 5), (x + j * 0.8, y, 6 + j * 3), pm, noise=0.4, ball=True, res=24)
        for fr, z_, sc_ in ((2271, 6 + j * 3, 0.7), (2390, 14 + j * 4, 1.6)):
            pf.location.z = z_; pf.keyframe_insert("location", index=2, frame=fr)
            pf.scale = (sc_,) * 3; pf.keyframe_insert("scale", frame=fr)
        vis_window(pf, 2271, 2391)
    sm, sv = mat_volume("SmokeMat", hexc("#6E7177"), 0.25)
    s = volume_obj("BonfireSmoke", (12, 12, 12), (x + 3, y, 12), sm, noise=0.3, ball=True, res=32)
    for fr, sc in ((0, 0.01), (2330, 0.01), (2360, 1.4), (2390, 2.0)):
        s.scale = (sc,) * 3; s.keyframe_insert("scale", frame=fr)
    for f in flames:                                       # wet gust smothers the flames (pivot = fire base)
        for fr, sc in ((0, (1, 1, 1)), (2318, (1, 1, 1)), (2338, (1.2, 1.2, 0.12))):
            f.scale = sc; f.keyframe_insert("scale", frame=fr)
        vis_window(f, 2163, 2340)
    vis_window(s, 2329, 2391)
    return flames[0]


def train_platform():
    x = TRAIN_X
    # V11: one vintage carriage on bogies + steel rails, grounded cobblestone station canopy.
    # The whole rail bed sits PLATFORM_Z down so the canopy deck top is the actors' floor (z 0).
    # Car is built +Y forward; yaw -90 deg so it runs +X. Rails / sleepers / canopy are unparented so they stay put.
    box("PlatformGround", (200, 120, 0.5), (x, 0, -PLATFORM_Z - 0.25), solid_mat("Gravel", hexc("#5A5048"), 0.9, coat=0), bevel=0)
    root = bpy.data.objects.new("Train", None); bpy.context.scene.collection.objects.link(root)
    root.location = (x, 9, -PLATFORM_Z)
    car = HP.build_vintage_train_car("TrainCar", location=(0, 0, 0), with_rails=True, with_station_canopy=True)
    car.parent = root; car.rotation_euler.z = -math.pi / 2
    bpy.context.view_layer.update()
    for n in ("TrainCar_SteelRails", "TrainCar_RailSleepers", "TrainCar_StationCanopy"):
        o = bpy.data.objects[n]; mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    bpy.data.objects["TrainCar_StationCanopy_Bench"].location.y += 9.0    # bench down the platform, clear of Mom/Kova
    sm, _ = mat_volume("SteamMat", hexc("#FFE6C8"), 0.08, emit=0.03)
    for i in range(5):
        r_ = 4 + i
        volume_obj(f"Steam{i}", (2 * r_, 2 * r_, 2 * r_), (x - 16 + i * 6, 6, 10 + i * 1.5), sm, noise=0.25, ball=True, res=32)
    for fr, px in ((0, x), (1737, x), (1738, x + 8), (1805, x + 18)):   # shot 17: rear car pulls away across frame right
        root.location.x = px; root.keyframe_insert("location", index=0, frame=fr)
    bpy.ops.object.light_add(type="AREA", location=(x, -14, 12)); L = bpy.context.object
    L.name = "PlatformWarm"; L.data.energy = 4000; L.data.size = 20; L.data.color = lin(hexc("#FFC27A"))
    L.rotation_euler = (math.radians(60), 0, 0)
    return root


def signpost():
    wood = solid_mat("SignWood", hexc("#6B4A2E"), 0.7, coat=0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=8, location=(17, 44, 4)); bpy.context.object.data.materials.append(wood)
    box("SignBoard", (6, 0.4, 1.8), (17, 44.3, 7), wood, bevel=0.05)
    m = bpy.data.materials.new("SignInk"); m.surface_render_method = "BLENDED"
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.95, 0.9, 0.75, 1)
    sock_keys(b.inputs["Alpha"], ((0, 1.0), (2430, 1.0), (2490, 0.0), (F_SUNRISE, 1.0)))
    return text_obj("SignText", "LANTERN ST", (17, 44.55, 7), 5.2, 1.3, m)


def porch_lantern():
    m = mat_emit("PorchGlass", hexc("#FFB347"), 12)
    px, py, pz = PORCH
    PBR.import_polyhaven_prop("lantern", name="PH_PorchLantern", location=(px, py, pz - 0.9), scale=3.57 * 1.7)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.28, location=(px, py, pz)); o = bpy.context.object
    o.name = "PorchLantern"; o.data.materials.append(m); o.visible_shadow = False
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=5.4, location=(px, py, 2.7))
    bpy.context.object.data.materials.append(solid_mat("PorchPost", hexc("#3A2A1C"), 0.6, coat=0))
    bpy.ops.object.light_add(type="POINT", location=(px, py - 1, pz)); L = bpy.context.object
    L.name = "PorchLight"; L.data.energy = 300; L.data.color = lin(hexc("#FFB347")); L.data.use_shadow = False
    house(900, px, py + 7.5, 0, bpy.data.materials["WindowGlow"], bpy.data.materials["Terracotta"])
    return o


def railing():
    stone = solid_mat("RailStone", hexc("#A89A86"), 0.75, coat=0)
    iron = bpy.data.materials.get("Rail_iron") or solid_mat("Rail_iron", hexc("#1E1E22"), 0.45)
    box("RailWall", (1.4, 60, 1.6), (-34, 10, 0.8), stone, bevel=0.15)
    for i in range(31):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=2.4, location=(-34, -20 + i * 2, 2.8))
        bpy.context.object.data.materials.append(iron)
    box("RailTop", (0.25, 60, 0.2), (-34, 10, 4.0), iron, bevel=0)


def barrel():
    b = bpy.data.objects.new("Barrel", None); bpy.context.scene.collection.objects.link(b)
    b.location = (-40, 4, 1); b.rotation_euler = (math.pi / 2, 0, 0)
    pr = PBR.import_polyhaven_prop("barrel", name="PH_Barrel", location=(0, 0, -1.05), scale=3.57 * 0.64)
    pr.parent = b
    for f, x, z, sc in ((0, -40, 1, 1), (166, -40, 1, 1), (280, -53, 1, 1), (300, -57, -8, 1), (335, -66, -8, 0.01)):
        b.location.x, b.location.z = x, z; b.keyframe_insert("location", frame=f)
        b.scale = (sc,) * 3; b.keyframe_insert("scale", frame=f)
        b.rotation_euler.y = -x * 0.9; b.keyframe_insert("rotation_euler", index=1, frame=f)
    return b


def moths():
    m = mat_emit("MothWing", hexc("#EDE6D6"), 0.5)
    root = bpy.data.objects.new("Moths", None); bpy.context.scene.collection.objects.link(root)
    px, py, pz = PORCH
    root.location = (px, py - 0.6, pz)
    for i in range(40):
        bpy.ops.mesh.primitive_plane_add(size=0.18, location=(px + R.uniform(-1.2, 1.2), py - R.uniform(0.5, 1.5), pz + R.uniform(-1, 1)))
        o = bpy.context.object; o.name = f"Moth{i}"; o.data.materials.append(m); o.visible_shadow = False
        o.rotation_euler = (R.uniform(0, 3), R.uniform(0, 3), R.uniform(0, 3))
        o.parent = root; o.matrix_parent_inverse = root.matrix_world.inverted()
    for f, loc in ((0, (px, py - 0.6, pz)), (1000, (px, py - 0.6, pz)), (1061, (px - 8, py - 6, 13)), (1169, (-120, 40, 30))):
        root.location = loc; root.keyframe_insert("location", frame=f)
    vis_window(root, 956, 1170)
    for o in root.children:
        vis_window(o, 956, 1170)
    return root


# ---------------------------------------------------------------- lighting acts
def lighting(sc):
    PBR.set_hdri_world(sc, "morning_sunrise", rot_z_deg=SKY_ROT, tint_hex="#FF944D", tint_mix=0.55, world_name="Ep021Sky")
    w = sc.world; nt = w.node_tree; N = nt.nodes.new; L = nt.links.new
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    act1_sky = bg.inputs["Color"].links[0].from_socket                  # tinted + rotated act-1 branch
    gtc = N("ShaderNodeTexCoord"); gsp = N("ShaderNodeSeparateXYZ"); grp = N("ShaderNodeValToRGB")
    L(gtc.outputs["Generated"], gsp.inputs[0]); L(gsp.outputs["Z"], grp.inputs["Fac"])
    grp.color_ramp.elements[0].position, grp.color_ramp.elements[1].position = 0.0, 0.5
    grp.color_ramp.elements[0].color = (*lin(hexc("#F28A38")), 1)        # warm amber horizon glow
    grp.color_ramp.elements[1].color = (*lin(hexc("#1E2650")), 1)        # deep twilight zenith
    gm = N("ShaderNodeMix"); gm.data_type = "RGBA"; gm.inputs[0].default_value = 0.55
    L(act1_sky, gm.inputs[6]); L(grp.outputs["Color"], gm.inputs[7])
    act1_sky = gm.outputs[2]
    man = PBR._manifest()["hdris"]
    envs = []
    for alias in ("storm_overcast", "morning_sunrise"):
        e = N("ShaderNodeTexEnvironment"); e.image = PBR._load_img(man[alias]["file"], "Linear Rec.709"); envs.append(e)
    m1 = N("ShaderNodeMix"); m1.data_type = "RGBA"; m1.name = "ToStorm"
    m2 = N("ShaderNodeMix"); m2.data_type = "RGBA"; m2.name = "ToSunrise"
    L(act1_sky, m1.inputs[6]); L(envs[0].outputs["Color"], m1.inputs[7])
    L(m1.outputs[2], m2.inputs[6]); L(envs[1].outputs["Color"], m2.inputs[7]); L(m2.outputs[2], bg.inputs["Color"])
    for f, a_, b_ in ((0, 0, 0), (F_STORM, 1, 0), (F_SUNRISE, 1, 1)):
        m1.inputs[0].default_value = a_; m1.inputs[0].keyframe_insert("default_value", frame=f)
        m2.inputs[0].default_value = b_; m2.inputs[0].keyframe_insert("default_value", frame=f)
    ramp = None
    acts = [  # frame, horizon, zenith, strength, sun colour, sun energy, sun elevation deg, exposure, windows, lamps
        (0, "#F2A070", "#232A5C", 0.85, "#FFB347", 3.5, 9, 0.15, 3.5, 900),
        (F_STORM, "#4A5A6E", "#0C1320", 0.42, "#7BA4C7", 2.8, 35, -0.05, 0.5, 0),
        (F_PRISM, "#7A6A8A", "#1A1A34", 0.6, "#FFD27D", 2.6, 30, 0.1, 0.8, 0),
        (F_SUNRISE, "#FFB48C", "#5E8CC8", 0.95, "#FFD27D", 4.6, 14, 0.2, 0.4, 0),
    ]
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.angle = math.radians(1.5)
    win = bpy.data.materials["WindowGlow"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    lamps = [o for o in bpy.data.objects if o.type == "LIGHT" and "_Light" in o.name and o.name.startswith("Lamp")]
    for f, hz, zn, st, sc_, se, el, ex, wi, le in acts:
        bg.inputs["Strength"].default_value = st; bg.inputs["Strength"].keyframe_insert("default_value", frame=f)
        sun.data.color = lin(hexc(sc_)); sun.data.keyframe_insert("color", frame=f)
        sun.data.energy = se; sun.data.keyframe_insert("energy", frame=f)
        sun.rotation_euler = (math.radians(90 - el), 0, math.radians(-115)); sun.keyframe_insert("rotation_euler", frame=f)
        sc.view_settings.exposure = ex; sc.view_settings.keyframe_insert("exposure", frame=f)
        win.default_value = wi; win.keyframe_insert("default_value", frame=f)
        for lp in lamps:
            lp.data.energy = le; lp.data.keyframe_insert("energy", frame=f)
    fills = [o for o in bpy.data.objects if o.type == "LIGHT" and o.name.endswith("_fill")]
    for f, e in ((0, 110), (F_STORM, 380), (F_PRISM, 220), (F_SUNRISE, 140)):
        for fl in fills:
            fl.data.energy = e; fl.data.keyframe_insert("energy", frame=f)
    for fl in fills:
        _constant(fl.data)
    for nt_ in (w.node_tree, bpy.data.materials["WindowGlow"].node_tree):
        node_tree_constant(nt_)
    for idb in [sun, sun.data, sc] + [lp.data for lp in lamps]:
        _constant(idb)
    return sun


def merge_static(sc):
    """Join un-animated, un-parented set dressing per group (each group shares one modifier stack, so the look is
    identical). Stairs / tower / props stay separate so the gate still checks them as furniture."""
    for prefix in ("House", "Roof", "WinFrame", "Win", "Ridge", "Sleeper", "Rail"):
        objs = [o for o in sc.objects if o.type == "MESH" and o.name.startswith(prefix) and o.parent is None
                and not o.animation_data and not (prefix == "Win" and o.name.startswith("WinFrame"))]
        if len(objs) < 2:
            continue
        for o in sc.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        objs[0].name = f"Static_{prefix}_merged"


# ---------------------------------------------------------------- entry
def build(sc):
    wet = ((0, 0.0), (F_STORM, 1.0), (F_SUNRISE, 0.75))
    ground(wet)
    win = mat_emit("WindowGlow", hexc("#FFC06A"), 3.5)
    town(win)
    signs = archway()
    lit = mat_emit("LampGlass", hexc("#FFB347"), 6)
    lamp_top, _, pole_r = streetlamp("LampCat", *LAMP_XY, lit, h=12)
    for i, (x, y) in enumerate(((-12, 20), (22, -14), (-22, -14), (24, 34), (30, 44), (-20, 44), (54, 40))):
        streetlamp(f"Lamp{i}", x, y, lit)
    path, ember = bell_tower()
    host = lantern_ring()
    fogwall, streetfog = fog()
    rn = rain()
    pud = puddles()
    beams = rainbow_dome(pud, ember)
    bonfire(); train_platform(); signpost(); porch_lantern(); railing(); barrel(); moths()
    for i, (px, py) in enumerate(((-12, 6), (10, 8), (0, -14), (-20, 14), (18, -6), (6, 38))):
        bpy.ops.object.light_add(type="POINT", location=(px, py, 3.2)); pl = bpy.context.object
        pl.name = f"Lamp_PlazaFill{i}_Light"; pl.data.energy, pl.data.shadow_soft_size = 900, 2.5
        pl.data.color, pl.data.use_shadow = lin(hexc("#FFB86C")), False
    for i, (cx, cy, rz) in enumerate(((27, -19, 10), (-27, 27, -20), (58, 37, 80), (31, -22, 35))):
        PBR.import_polyhaven_prop("wooden_crate", name=f"PH_Crate{i}", location=(cx, cy, 0), rotation_z_deg=rz, scale=3.57 * 0.8)
    for i, (bx, by, rz) in enumerate(((24, 17, 180), (-24, -6, 90))):
        PBR.import_polyhaven_prop("plaza_bench", name=f"PH_Bench{i}", location=(bx, by, 0), rotation_z_deg=rz, scale=3.57 * 0.55)
    sun = lighting(sc)
    from engine.bl52_compat import fcurves_of
    ts = sc.world.node_tree.nodes["ToSunrise"].inputs[0]
    for f, v in ((3396, 0.0), (3605, 1.0)):
        ts.default_value = v; ts.keyframe_insert("default_value", frame=f)
    wnt = sc.world.node_tree
    for fc in fcurves_of(wnt.animation_data.action, wnt):
        for k in fc.keyframe_points:
            if int(k.co.x) == 3396 and "ToSunrise" in fc.data_path:
                k.interpolation = "LINEAR"
    PBR.setup_cinema_compositor(sc, hue_sat=1.16, glare_threshold=1.8)
    # Eevee volumetrics for fog (bounded so the 4060 stays ~2 GB)
    sc.eevee.volumetric_start, sc.eevee.volumetric_end = 0.5, 260
    sc.eevee.volumetric_sample_distribution = 0.85                 # more froxel depth near camera: no far-fog bleed onto faces
    sc.eevee.volumetric_tile_size, sc.eevee.volumetric_samples = "8", 16
    merge_static(sc)                                            # profiler: per-frame cost is object sync, not shading
    return dict(signs=signs, lamp_top=lamp_top, pole_r=pole_r, stair_path=path, ember=ember,
                fog=fogwall, rain=rn, puddles=pud, beams=beams, sun=sun)
