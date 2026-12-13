"""Smoke 2 geometric check (run inside Blender on smoke.blend): count rain drops under Roof_Occluder on every frame."""
import bpy

sc = bpy.context.scene
roof = bpy.data.objects["Roof_Occluder"]
bb = [roof.matrix_world @ v.co for v in roof.data.vertices]
x0, x1 = min(v.x for v in bb), max(v.x for v in bb)
y0, y1 = min(v.y for v in bb), max(v.y for v in bb)
zroof = min(v.z for v in bb)
under = total = 0
for f in range(1, 301):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent and inst.parent.original.name == "Rain":
            p = inst.matrix_world.translation
            total += 1
            if x0 <= p.x <= x1 and y0 <= p.y <= y1 and p.z < zroof:
                under += 1
print(f"RAIN_CHECK total_drop_frames={total} under_roof={under}")
