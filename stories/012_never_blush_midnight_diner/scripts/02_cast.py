from _common import bpy, EP, open_scene, save_scene
from engine import rig_helpers as rig, lighting_helpers as light
from pathlib import Path

open_scene()
bpy.context.preferences.filepaths.save_version = 0
pack = str(Path(EP) / "assets_cache" / "faces_layered")
uniforms = Path(EP) / "assets_cache" / "outfits"
for name, pos, yaw, hair, primary, accent, skin in (
    ("Server",(-4.8,-2.28,0),0,"charmer_brown",(.045,.37,.36),(.95,.88,.77),(.93,.66,.48)),
    ("Clara",(-4.8,2.7,0),180,"girl_long",(.75,.12,.29),(.99,.74,.79),(.96,.73,.59)),
    ("Waiter",(0,-12,0),0,None,(.035,.04,.055),(.96,.94,.88),(.92,.95,1)),
):
    arm = rig.spawn_rig(name, location=pos, facing_deg=yaw)
    if name == "Waiter":
        arm.scale = (1.4,)*3
    rig.apply_outfit(arm, shirt=str(uniforms / (name.lower() + ".png")), skin=skin, shirt_color=primary, pants_color=(.042,.047,.069))
    rig.layered_face(arm,"happy",pack_dir=pack)
    if hair:
        rig.attach_hair(arm,hair,inner_fill=True)
    light.attach_character_fill_light(arm,energy=55).data.use_shadow = False
    light.attach_rim_light(arm,energy=32).data.use_shadow = False
    rig.plant_on_ground(arm)

def attach_mesh(name, arm, bone, position, dimensions, rgb):
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.name = name
    ob.parent, ob.parent_type, ob.parent_bone = arm, "BONE", bone
    ob.location = position
    ob.scale = dimensions
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb,1)
    ob.data.materials.append(mat)
    mod = ob.modifiers.new("Soft corners","BEVEL")
    mod.width, mod.segments = .14, 4

server = bpy.data.objects["Server_rig"]
attach_mesh("Folded white soda cap",server,"Head",(0,.3,-.02),(1.28,.48,.86),(.96,.92,.85))
attach_mesh("Polishing cloth",server,"Hand.R",(0,.05,.05),(.55,.12,.6),(.83,.74,.53))
save_scene()
