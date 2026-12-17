"""4 decoupled layers. Each `build(ctx)` writes ONLY its own collection and its own ctx field:

  layer_set_lighting  -> collection L3_set,    ctx.set   (marks, lights, env, occluder names)
  layer_rig_anim      -> collection L2_rigs,   ctx.rigs  (actors, plans, face tracks)
  layer_vfx_props     -> collection L4_vfx,    ctx.vfx   (props, rain, puddles, cones)
  layer_timing_camera -> collection L1_camera, ctx.cam   (per-frame camera track, rim lights, occlusion report)

Build order is set -> rigs -> vfx/props -> camera (camera frames what exists). QA failures carry `layer` and
qa/failure_router.py sends each one back to the file that owns it.
"""
from dataclasses import dataclass, field


@dataclass
class EpisodeContext:
    story: dict
    timeline: object
    ep_dir: object
    out_dir: object
    set: dict = field(default_factory=dict)
    rigs: dict = field(default_factory=dict)
    vfx: dict = field(default_factory=dict)
    cam: dict = field(default_factory=dict)

    def collection(self, name):
        import bpy
        c = bpy.data.collections.get(name)
        if c is None:
            c = bpy.data.collections.new(name)
            bpy.context.scene.collection.children.link(c)
        return c
