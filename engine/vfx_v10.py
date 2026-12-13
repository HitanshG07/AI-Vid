"""StudVerse V10 VFX (inside Blender). Builds assets/vfx/lib_vfx_v10.blend when run directly:
    blender -b --factory-startup --python engine/vfx_v10.py -- assets/vfx/lib_vfx_v10.blend

    weather_group(kind)          GeoNodes "SV_Rain" / "SV_Snow": modulo-wrapped particle volume, dual cull by upward
                                 raycast against Col_WeatherOccluders and Col_IndoorExclude (realized), mobile-sized streaks
    add_weather(kind, size, ...) object carrying the modifier (inputs: Density, Fall Speed, Height)
    puddle_material()            planar-reflection-ready wet road (roughness <= 0.25, ripple bump <= 0.10)
    fire_material()              Blackbody 1800-3200 K, Emission 4.2
    edgewear_group()             SV_EdgeWear_EEVEE shader group (bevel-edge mask -> albedo +20%, roughness +0.25)
    sign_material(rgb, s)        HUD/sign emission clamped to [0.85, 1.15]
    glass_material()             Alpha 0.14, Roughness 0.06, no shadow
    breath_material(), crack_material(), godray_material()
"""
import sys

import bpy

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))

OCCLUDERS, INDOOR = "Col_WeatherOccluders", "Col_IndoorExclude"
WEATHER = {  # kind: (radius range m, length range m, density /m2, fall m/s, emission)
    "rain": ((0.008, 0.011), (0.45, 0.85), 3.0, 9.0, 0.45),
    "snow": ((0.014, 0.0275), (0.028, 0.055), 4.0, 1.2, 0.30),
}


def collection(name, scene=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    sc = scene or bpy.context.scene
    if name not in sc.collection.children:
        sc.collection.children.link(c)
    return c


def _principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def weather_group(kind="rain"):
    name = f"SV_{kind.title()}"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    (r0, r1), (l0, l1), dens, speed, emit = WEATHER[kind]
    t = bpy.data.node_groups.new(name, "GeometryNodeTree"); t.use_fake_user = True
    io = t.interface
    io.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for nm, val in (("Density", dens), ("Fall Speed", speed), ("Height", 8.0), ("Size X", 14.0), ("Size Y", 10.0)):
        s = io.new_socket(nm, in_out="INPUT", socket_type="NodeSocketFloat"); s.default_value = val
    io.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = t.nodes, t.links.new
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    grid = N.new("GeometryNodeMeshGrid")
    grid.inputs["Vertices X"].default_value = grid.inputs["Vertices Y"].default_value = 2
    L(gi.outputs["Size X"], grid.inputs["Size X"]); L(gi.outputs["Size Y"], grid.inputs["Size Y"])
    dist = N.new("GeometryNodeDistributePointsOnFaces"); L(grid.outputs["Mesh"], dist.inputs["Mesh"])
    L(gi.outputs["Density"], dist.inputs["Density"])

    def math_node(op, a=None, b=None):
        m = N.new("ShaderNodeMath"); m.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                L(v, m.inputs[i])
        return m.outputs[0]

    idx = N.new("GeometryNodeInputID")
    rz = N.new("FunctionNodeRandomValue"); rz.inputs["Max"].default_value = 1.0; L(idx.outputs["ID"], rz.inputs["ID"])
    tm = N.new("GeometryNodeInputSceneTime")
    # z = H - mod(t * speed + rand * H, H)
    phase = math_node("ADD", math_node("MULTIPLY", tm.outputs["Seconds"], gi.outputs["Fall Speed"]),
                      math_node("MULTIPLY", rz.outputs["Value"], gi.outputs["Height"]))
    z = math_node("SUBTRACT", gi.outputs["Height"], math_node("FLOORED_MODULO", phase, gi.outputs["Height"]))
    pos = N.new("GeometryNodeInputPosition"); sep = N.new("ShaderNodeSeparateXYZ"); L(pos.outputs[0], sep.inputs[0])
    sway = math_node("MULTIPLY", math_node("SINE", math_node("ADD", math_node("MULTIPLY", tm.outputs["Seconds"], 1.3),
                                                                     math_node("MULTIPLY", rz.outputs["Value"], 6.28))),
                     0.25 if kind == "snow" else 0.0)
    com = N.new("ShaderNodeCombineXYZ")
    L(math_node("ADD", sep.outputs["X"], sway), com.inputs["X"]); L(sep.outputs["Y"], com.inputs["Y"]); L(z, com.inputs["Z"])
    setp = N.new("GeometryNodeSetPosition"); L(dist.outputs["Points"], setp.inputs["Geometry"]); L(com.outputs[0], setp.inputs["Position"])
    geo = setp.outputs[0]
    for coll_name in (OCCLUDERS, INDOOR):                      # dual cull
        ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = collection(coll_name)
        ci.transform_space = "RELATIVE"
        real = N.new("GeometryNodeRealizeInstances"); L(ci.outputs[0], real.inputs[0])
        ray = N.new("GeometryNodeRaycast"); ray.inputs["Ray Direction"].default_value = (0.05, 0, 1)
        ray.inputs["Ray Length"].default_value = 100
        L(real.outputs[0], ray.inputs["Target Geometry"])
        dl = N.new("GeometryNodeDeleteGeometry"); dl.domain = "POINT"
        L(geo, dl.inputs["Geometry"]); L(ray.outputs["Is Hit"], dl.inputs["Selection"])
        geo = dl.outputs[0]
    # near-camera cull: drops within 3.0 m of the active camera would smear across faces (close-ups sit 1-2 m away)
    cam = N.new("GeometryNodeInputActiveCamera")
    oi = N.new("GeometryNodeObjectInfo"); oi.transform_space = "RELATIVE"; L(cam.outputs[0], oi.inputs["Object"])
    pos2 = N.new("GeometryNodeInputPosition")
    dist_n = N.new("ShaderNodeVectorMath"); dist_n.operation = "DISTANCE"
    L(pos2.outputs[0], dist_n.inputs[0]); L(oi.outputs["Location"], dist_n.inputs[1])
    near = N.new("FunctionNodeCompare"); near.data_type = "FLOAT"; near.operation = "LESS_THAN"
    near.inputs["B"].default_value = 3.0; L(dist_n.outputs["Value"], near.inputs["A"])
    dn = N.new("GeometryNodeDeleteGeometry"); dn.domain = "POINT"
    L(geo, dn.inputs["Geometry"]); L(near.outputs["Result"], dn.inputs["Selection"])
    geo = dn.outputs[0]
    if kind == "rain":
        shape = N.new("GeometryNodeMeshCylinder"); shape.inputs["Vertices"].default_value = 4
        shape.inputs["Radius"].default_value = (r0 + r1) / 2; shape.inputs["Depth"].default_value = (l0 + l1) / 2
    else:
        shape = N.new("GeometryNodeMeshIcoSphere"); shape.inputs["Radius"].default_value = (r0 + r1) / 2
        shape.inputs["Subdivisions"].default_value = 1
    rs = N.new("FunctionNodeRandomValue"); rs.inputs["Min"].default_value = 0.8; rs.inputs["Max"].default_value = 1.2
    L(idx.outputs["ID"], rs.inputs["ID"])
    inst = N.new("GeometryNodeInstanceOnPoints"); L(geo, inst.inputs["Points"]); L(shape.outputs["Mesh"], inst.inputs["Instance"])
    L(rs.outputs["Value"], inst.inputs["Scale"])
    m = bpy.data.materials.get(f"SV_{kind}_drop") or bpy.data.materials.new(f"SV_{kind}_drop")
    b = _principled(m)
    b.inputs["Base Color"].default_value = (0.85, 0.9, 1.0, 1)
    b.inputs["Emission Color"].default_value = (0.8, 0.88, 1.0, 1); b.inputs["Emission Strength"].default_value = emit
    b.inputs["Alpha"].default_value = 0.65; b.inputs["Roughness"].default_value = 0.1
    sm = N.new("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value = m
    L(inst.outputs[0], sm.inputs["Geometry"]); L(sm.outputs[0], go.inputs[0])
    return t


def add_weather(kind="rain", location=(0, 0, 0), size=(14, 10), height=8.0):
    me = bpy.data.meshes.new(f"SV_{kind}_emitter")
    o = bpy.data.objects.new(f"SV_{kind.title()}", me); bpy.context.collection.objects.link(o)
    o.visible_shadow = False                    # moving drops would re-render every shadow map each frame (2x cost, ~0.1% px)
    o.location = location
    mod = o.modifiers.new(kind, "NODES"); mod.node_group = weather_group(kind)
    from engine.bl52_compat import set_modifier_input
    for k, v in (("Size X", size[0]), ("Size Y", size[1]), ("Height", height)):
        set_modifier_input(mod, k, v)
    return o


def puddle_material(name="SV_WetRoad"):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = m.node_tree; b = _principled(m)
    b.inputs["Base Color"].default_value = (0.035, 0.035, 0.04, 1)
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 3.0
    ramp = nt.nodes.new("ShaderNodeMapRange")                      # puddle mask -> roughness 0.06 .. 0.25
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 0.06, 0.25
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"]); nt.links.new(ramp.outputs["Result"], b.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.08     # ripple bump <= 0.10
    wave = nt.nodes.new("ShaderNodeTexWave"); wave.wave_type = "RINGS"; wave.inputs["Scale"].default_value = 12
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    m.use_fake_user = True
    return m


def add_puddle_probe(size=20.0, z=0.015):
    """Planar light probe for the wet floor (+0.015 m)."""
    bpy.ops.object.lightprobe_add(type="PLANE", location=(0, 0, z))
    p = bpy.context.object; p.name = "SV_PuddleProbe"; p.scale = (size / 2, size / 2, 1)
    return p


def fire_material(name="SV_Fire"):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED":
            nt.nodes.remove(n)
    em, bb, noise, mr = (nt.nodes.new(k) for k in ("ShaderNodeEmission", "ShaderNodeBlackbody", "ShaderNodeTexNoise",
                                                     "ShaderNodeMapRange"))
    noise.noise_dimensions = "4D"
    drv = noise.inputs["W"].driver_add("default_value"); drv.driver.expression = "frame / 12"
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1800, 3200
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], bb.inputs["Temperature"])
    nt.links.new(bb.outputs["Color"], em.inputs["Color"]); em.inputs["Strength"].default_value = 4.2
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.use_fake_user = True
    return m


def edgewear_group():
    if "SV_EdgeWear_EEVEE" in bpy.data.node_groups:
        return bpy.data.node_groups["SV_EdgeWear_EEVEE"]
    g = bpy.data.node_groups.new("SV_EdgeWear_EEVEE", "ShaderNodeTree"); g.use_fake_user = True
    io = g.interface
    io.new_socket("Base Color", in_out="INPUT", socket_type="NodeSocketColor").default_value = (0.5, 0.5, 0.5, 1)
    io.new_socket("Roughness", in_out="INPUT", socket_type="NodeSocketFloat").default_value = 0.5
    io.new_socket("BSDF", in_out="OUTPUT", socket_type="NodeSocketShader")
    N, L = g.nodes, g.links.new
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    bsdf = N.new("ShaderNodeBsdfPrincipled")
    bev = N.new("ShaderNodeBevel"); bev.inputs["Radius"].default_value = 0.035          # 0.025-0.045 m
    geo = N.new("ShaderNodeNewGeometry")
    dot = N.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
    L(bev.outputs[0], dot.inputs[0]); L(geo.outputs["Normal"], dot.inputs[1])
    mask = N.new("ShaderNodeMapRange"); mask.inputs["From Min"].default_value = 0.98; mask.inputs["From Max"].default_value = 0.7
    L(dot.outputs["Value"], mask.inputs["Value"])
    ao = N.new("ShaderNodeAmbientOcclusion")
    light = N.new("ShaderNodeMix"); light.data_type = "RGBA"; light.blend_type = "SCREEN"
    light.inputs["B"].default_value = (0.25, 0.25, 0.25, 1)                              # >= 20% albedo delta
    L(mask.outputs["Result"], light.inputs["Factor"]); L(gi.outputs["Base Color"], light.inputs["A"])
    dark = N.new("ShaderNodeMix"); dark.data_type = "RGBA"; dark.blend_type = "MULTIPLY"
    dark.inputs["Factor"].default_value = 0.35
    L(light.outputs["Result"], dark.inputs["A"]); L(ao.outputs["AO"], dark.inputs["B"])
    L(dark.outputs["Result"], bsdf.inputs["Base Color"])
    rough = N.new("ShaderNodeMath"); rough.operation = "MULTIPLY_ADD"; rough.inputs[1].default_value = 0.25
    L(mask.outputs["Result"], rough.inputs[0]); L(gi.outputs["Roughness"], rough.inputs[2])
    L(rough.outputs[0], bsdf.inputs["Roughness"]); L(bsdf.outputs[0], go.inputs[0])
    return g


def edgewear_material(name, rgb, rough=0.55):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED":
            nt.nodes.remove(n)
    grp = nt.nodes.new("ShaderNodeGroup"); grp.node_tree = edgewear_group()
    grp.inputs["Base Color"].default_value = (*rgb, 1); grp.inputs["Roughness"].default_value = rough
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); nt.links.new(grp.outputs[0], out.inputs["Surface"])
    return m


def sign_material(name, rgb, strength=1.0):
    strength = max(0.85, min(1.15, strength))                    # stays under Glare threshold 1.65
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    b = _principled(m)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Emission Color"].default_value = (*rgb, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def glass_material(name="SV_Glass"):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    b = _principled(m)
    b.inputs["Alpha"].default_value = 0.14; b.inputs["Roughness"].default_value = 0.06
    b.inputs["Base Color"].default_value = (0.8, 0.9, 1.0, 1)
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    if hasattr(m, "use_transparent_shadow"):
        m.use_transparent_shadow = True
    m.use_fake_user = True
    return m


def breath_material():
    m = bpy.data.materials.get("SV_BreathPuff") or bpy.data.materials.new("SV_BreathPuff")
    b = _principled(m); b.inputs["Alpha"].default_value = 0.25; b.inputs["Base Color"].default_value = (0.95, 0.95, 1, 1)
    m.use_fake_user = True
    return m


def crack_material():
    m = bpy.data.materials.get("SV_ImpactCrack") or bpy.data.materials.new("SV_ImpactCrack")
    nt = m.node_tree; b = _principled(m)
    vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.feature = "DISTANCE_TO_EDGE"; vor.inputs["Scale"].default_value = 8
    ramp = nt.nodes.new("ShaderNodeMapRange"); ramp.inputs["From Max"].default_value = 0.04
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Value"]); nt.links.new(ramp.outputs["Result"], b.inputs["Alpha"])
    b.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
    m.use_fake_user = True
    return m


def godray_material():
    m = bpy.data.materials.get("SV_GodRay") or bpy.data.materials.new("SV_GodRay")
    b = _principled(m)
    b.inputs["Emission Color"].default_value = (1.0, 0.92, 0.75, 1); b.inputs["Emission Strength"].default_value = 0.6
    b.inputs["Alpha"].default_value = 0.12
    m.use_fake_user = True
    return m


def build_library(out):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    weather_group("rain"); weather_group("snow"); edgewear_group()
    puddle_material(); fire_material(); glass_material(); breath_material(); crack_material(); godray_material()
    for n, c in (("SV_Sign_Red", (1, 0.15, 0.1)), ("SV_Sign_Cyan", (0.1, 0.85, 1)), ("SV_Sign_Yellow", (1, 0.85, 0.1))):
        sign_material(n, c).use_fake_user = True
    edgewear_material("SV_Wear_Brick", (0.42, 0.18, 0.12)).use_fake_user = True
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)


def _selftest(out):
    build_library(out)
    for n in ("SV_Rain", "SV_Snow", "SV_EdgeWear_EEVEE"):
        assert n in bpy.data.node_groups
    for n in ("SV_WetRoad", "SV_Fire", "SV_Glass", "SV_Sign_Red"):
        assert n in bpy.data.materials
    s = _principled(bpy.data.materials["SV_Sign_Red"]).inputs["Emission Strength"].default_value
    assert 0.85 <= s <= 1.15
    # dual-cull: drops under an occluder and inside an indoor box are culled
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=4, location=(-3, 0, 3)); roof = bpy.context.object
    for c in roof.users_collection: c.objects.unlink(roof)
    collection(OCCLUDERS).objects.link(roof)
    bpy.ops.mesh.primitive_cube_add(size=4, location=(3, 0, 2)); room = bpy.context.object
    for c in room.users_collection: c.objects.unlink(room)
    collection(INDOOR).objects.link(room)
    rain = add_weather("rain", size=(14, 6), height=6)
    bad = total = 0
    for f in (1, 40, 80):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for inst in dg.object_instances:
            if inst.is_instance and inst.parent and inst.parent.original == rain:
                p = inst.matrix_world.translation; total += 1
                if (-5 <= p.x <= -1 and -2 <= p.y <= 2 and p.z < 3) or (1 <= p.x <= 5 and -2 <= p.y <= 2 and p.z < 4):
                    bad += 1
    assert total > 100 and bad == 0, (total, bad)
    print(f"VFX_LIB_OK drops={total} culled_leaks={bad}")


if __name__ == "__main__":
    out = sys.argv[sys.argv.index("--") + 1]
    _selftest(out)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_library(out)
    print("SAVED", out)
