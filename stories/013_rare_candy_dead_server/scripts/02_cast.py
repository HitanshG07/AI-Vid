"""Create the three Starter R6 characters and their swappable wardrobes."""
import bpy
from engine import lighting_helpers as light
from engine import rig_helpers as rig


def attach(ob, arm, bone):
    bpy.context.view_layer.update()
    matrix = ob.matrix_world.copy()
    ob.parent, ob.parent_type, ob.parent_bone = arm, "BONE", bone
    ob.matrix_world = matrix
    return ob


def build(asset_dir, world):
    player = rig.spawn_rig("Player", location=(-2.3,2,0), facing_deg=180)
    clerk = rig.spawn_rig("Clerk", location=(0,-3.05,0))
    visitor = rig.spawn_rig("Visitor", location=(48,30,0), facing_deg=180)
    bpy.context.view_layer.update()
    for actor in (player, clerk, visitor):
        rig.plant_on_ground(actor)
    for actor, outfit, shirt_color, jeans, hair in (
        (player, "striped_hoodie", (.055,.065,.09), (.13,.21,.31), "charmer_brown"),
        (clerk, "striped_hoodie", (.07,.27,.63), (.10,.14,.21), "brown_bun"),
        (visitor, "striped_hoodie", (.58,.23,.08), (.17,.15,.21), "girl_long"),
    ):
        shirt,pants = rig.make_outfit_textures(outfit,str(asset_dir/actor.name),primary=shirt_color,pants_color=jeans)
        rig.apply_outfit_template(actor,shirt,pants)
        rig.attach_hair(actor,hair,inner_fill=True)
        rig.layered_face(actor,"neutral",pack_dir=str(asset_dir/"shop_face"))
        light.attach_character_fill_light(actor,energy=48)
        light.attach_rim_light(actor,energy=32)
    canvas = world.material("Backpack canvas", (.10,.14,.18))
    strap = world.material("Backpack webbing", (.23,.25,.26))
    backpack = [
        attach(world.mesh("Backpack", (1.38,.54,1.45), (-2.3,2.82,3.05), canvas, bevel=.11), player, "Uppertorso"),
        attach(world.mesh("Backpack pocket", (1.02,.16,.49), (-2.3,3.12,2.77), strap, bevel=.07), player, "Uppertorso"),
    ]
    dark = world.material("Visor twill",(.016,.019,.026))
    base = dark.node_tree.nodes.get("Principled BSDF")
    base.inputs["Specular IOR Level"].default_value = .12
    apron = world.material("Faded apron",(.32,.24,.17))
    stripe = world.material("Apron ticking",(.55,.45,.31))

    def uniform(actor):
        x,y,_ = actor.location
        heading = 1 if actor is clerk else -1
        items = [
            ("Visor crown",(1.53,1.27,.36),0,0,4.99,dark,"Head"),
            ("Visor brim",(1.46,.57,.11),0,.81,4.89,dark,"Head"),
            ("Apron bib",(1.40,.065,1.68),0,.556,3.16,apron,"Uppertorso"),
        ]
        items += [("Apron stripe",(.039,.026,1.62),dx,.598,3.16,stripe,"Uppertorso")
                  for dx in (-.57,-.38,-.19,0,.19,.38,.57)]
        return [
            attach(world.mesh(f"{actor.name} {name}",size,(x+dx,y+heading*dy,z),mat),actor,bone)
            for name,size,dx,dy,z,mat,bone in items
        ]

    uniform_shirt,_ = rig.make_outfit_textures(
        "work_shirt",str(asset_dir/"uniform"),primary=(.26,.30,.265),pants_color=(.10,.14,.21)
    )
    uniform_image = bpy.data.images.load(uniform_shirt,check_existing=True)
    wardrobe_switches = {}
    for actor in (player,clerk):
        switches = []
        for part in ("Torso","Right Arm","Left Arm"):
            nodes = rig.part(actor,part).data.materials[0].node_tree
            casual = next(node for node in nodes.nodes if node.type == "TEX_IMAGE")
            uv = casual.inputs[0].links[0].from_socket
            outfit = nodes.nodes.new("ShaderNodeTexImage")
            outfit.image = uniform_image
            outfit.interpolation = "Closest"
            nodes.links.new(uv,outfit.inputs[0])
            material_mix = next(node for node in nodes.nodes if node.type == "MIX")
            for dest,channel in ((0,"Alpha"),(7,"Color")):
                toggle = nodes.nodes.new("ShaderNodeMixRGB")
                nodes.links.new(casual.outputs[channel],toggle.inputs[1])
                nodes.links.new(outfit.outputs[channel],toggle.inputs[2])
                nodes.links.new(toggle.outputs[0],material_mix.inputs[dest])
                switches.append(toggle.inputs[0])
        wardrobe_switches[actor.name] = switches

    return player,clerk,visitor,uniform(player),uniform(clerk),backpack,wardrobe_switches
