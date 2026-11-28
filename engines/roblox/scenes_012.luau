-- Auto-compiled by pipeline/compile_story.py (V5.4) — do not hand-edit
-- Story 012: Never Blush at the Midnight Diner | Format: story | Set: cozy_room
local Engine = _G.AIVidCore
assert(Engine, "Load engines/roblox/core_engine.luau first!")

local SceneSpec = {
  id = "012",
  wardrobe_seed = "012",
  format = "story",
  set = "cozy_room",
  lighting = "day_bright",
  sets = { { name = "cozy_room", offset = Vector3.new(0.00, 0.00, 0.00) } },
  totalDuration = 33.890,
  cast = {

  },
  props = {

  },
  beats = {
  { n = 1, t0 = 0.000, dur = 3.588, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 2, t0 = 3.588, dur = 2.412, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 3, t0 = 6.000, dur = 3.760, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 4, t0 = 9.760, dur = 3.020, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 5, t0 = 12.780, dur = 4.960, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 6, t0 = 17.740, dur = 1.180, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 7, t0 = 18.920, dur = 3.700, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 8, t0 = 22.620, dur = 6.100, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 9, t0 = 28.720, dur = 2.807, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  { n = 10, t0 = 31.527, dur = 2.363, cam = "closeup", fov = 50, motion = "push_in", target = "Hero", action = "idle", move_to = nil, snap_to = nil, face = "", fx = "", badge = "" },
  },
}

_G["Story" .. SceneSpec.id] = Engine.compile(SceneSpec)
print(string.format("[AI-Vid V5.4] Story %s ready (set=%s, %.2fs, %d beats)", SceneSpec.id, SceneSpec.set, SceneSpec.totalDuration, #SceneSpec.beats))
return _G["Story" .. SceneSpec.id]
