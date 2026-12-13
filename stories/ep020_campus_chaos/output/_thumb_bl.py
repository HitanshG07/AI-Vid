
import bpy, sys
a = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene
cam = bpy.data.objects[a[1]]
sc.frame_set(int(a[0])); sc.camera = cam
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"; prefs.get_devices()
for dev in prefs.devices:
    dev.use = dev.type == "OPTIX"
sc.cycles.device = "GPU"; sc.cycles.samples = 128; sc.cycles.use_denoising = True
if hasattr(sc.cycles, "texture_use_cache"):
    sc.cycles.texture_use_cache = True                     # .tx tiled texture cache (5.2)
sc.render.use_motion_blur = False
for ob in bpy.data.objects:                                # thumbnail = clean hero frame, no rain streaks over the face
    if ob.name.startswith("SV_Rain"):
        ob.hide_render = True
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = a[2]
bpy.ops.render.render(write_still=True)
print("THUMB_RENDER_OK", [d.name for d in prefs.devices if d.use])
