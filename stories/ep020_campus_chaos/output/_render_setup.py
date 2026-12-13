import bpy
sc = bpy.context.scene
sc.render.resolution_percentage = 100
sc.eevee.taa_render_samples = 32
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGB'
sc.render.image_settings.compression = 1
sc.render.use_overwrite = False
sc.render.use_placeholder = False
