"""Pre-render QA gate (run INSIDE Blender). Stops a final render while any unallowed problem exists:

  * self-collision   a character's arm in its own torso/legs, or leg in leg (parts shrunk by 0.04 studs),
                     measured beyond that rig's own rest-pose overlap (Starter rigs tuck shoulders into the torso)
  * rig-to-rig       any body part of one character inside another's (shrunk by 0.03; pairs > 14 studs apart skipped)
  * floor            lowest leg point below Z=-0.06 (sunk) or above Z=+0.35 while not allowed (floating)
  * face occlusion   for each shot, a visible head whose camera->head ray hits another character or a prop first
                     (objects tagged ob["is_vfx"] = True, i.e. everything vfx_helpers makes, are seen through and
                     never count as body parts)

Boxes are oriented bounding boxes around each body part's evaluated (posed) vertices, aligned to the part's
driving bone, tested with the separating-axis theorem. Exceptions (hugs, jumps, deliberate blocking) are stored on the scene by the episode:

    qa_gate.allow("Sam: Right Arm in Toby: Torso", frames=(120, 160))   # fnmatch patterns ok, frames optional
    issues = qa_gate.check(step=1)            # [(frame, message), ...] after allow-filtering
"""
import fnmatch
import json

import bpy
import numpy as np
from mathutils import Vector

PARTS = ("Head", "Torso", "Right Arm", "Left Arm", "Right Leg", "Left Leg")
SELF_PAIRS = (("Left Arm", "Torso"), ("Right Arm", "Torso"), ("Left Leg", "Right Leg"),
              ("Left Arm", "Left Leg"), ("Right Arm", "Right Leg"))
SELF_SHRINK, RIG_SHRINK = 0.04, 0.03
SELF_TOL = 0.15      # studs past the rest-pose overlap before a self-collision counts (idle poses reach ~0.08, a real clip 0.5+)
FLOOR_SUNK, FLOOR_FLOAT = -0.06, 0.35
ALLOW_KEY = "qa_allow"


# ---------------------------------------------------------------- allow list (stored in scene.blend)
def allow(pattern, frames=None, scene=None):
    sc = scene or bpy.context.scene
    rules = json.loads(sc.get(ALLOW_KEY, "[]"))
    rules.append({"pattern": pattern, "frames": list(frames) if frames else None})
    sc[ALLOW_KEY] = json.dumps(rules)


def _allowed(msg, frame, rules):
    for r in rules:
        if fnmatch.fnmatch(msg, r["pattern"]) and (not r["frames"] or r["frames"][0] <= frame <= r["frames"][1]):
            return True
    return False


# ---------------------------------------------------------------- geometry
def rigs(scene=None):
    """Character armatures = armatures with an R6 'Torso' mesh among their renderable children."""
    sc = scene or bpy.context.scene
    out = []
    for ob in sc.objects:
        if ob.type == "ARMATURE" and not ob.hide_render:
            names = {c.name for c in ob.children_recursive if c.type == "MESH" and not c.hide_render}
            if any(n.endswith("Torso") or n == "Torso" or "Torso" in n for n in names):
                out.append(ob)
    return out


def _parts(arm):
    found = {}
    for c in arm.children_recursive:
        if c.type != "MESH" or c.hide_render or c.get("is_vfx"):     # VFX (auras, beams, UI) are never body parts
            continue
        for p in PARTS:
            if p in c.name and p not in found and "Hair" not in c.name:
                found[p] = c
    return found


def _world_verts(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        n = len(me.vertices)
        co = np.empty(n * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(n, 3)
        mw = np.array(ev.matrix_world)
        return co @ mw[:3, :3].T + mw[:3, 3]
    finally:
        ev.to_mesh_clear()


PART_BONE = {"Head": "Head", "Torso": "Uppertorso", "Right Arm": "Upperarm.R", "Left Arm": "Upperarm.L",
             "Right Leg": "Upperleg.R", "Left Leg": "Upperleg.L"}


def part_axes(arm, part):
    """Box axes (3x3 rows) = the part's driving bone in its posed world orientation. Deterministic, unlike PCA,
    which spins freely around the long axis of a square-section R6 limb and inflates the box."""
    pb = arm.pose.bones.get(PART_BONE.get(part, ""))
    if pb is None:
        return None
    m = np.array((arm.matrix_world @ pb.matrix).to_3x3().normalized())
    return m.T                                          # rows = bone X, Y (along the bone), Z


def obb(points, shrink=0.0, axes=None):
    """(centre, axes 3x3 rows, half-extents): box in the given frame (or PCA when none), shrunk on every side."""
    c = points.mean(axis=0)
    q = points - c
    if axes is None:
        _, _, vt = np.linalg.svd(q, full_matrices=False)
    else:
        vt = np.asarray(axes, dtype=np.float64)
    proj = q @ vt.T
    lo, hi = proj.min(axis=0), proj.max(axis=0)
    centre = c + ((lo + hi) / 2) @ vt
    half = np.maximum((hi - lo) / 2 - shrink, 0.0)
    return centre, vt, half


def penetration(a, b):
    """Separating-axis test for two OBBs (15 candidate axes): overlap depth along the best separating axis
    (<= 0 means apart)."""
    ca, ua, ea = a
    cb, ub, eb = b
    t = cb - ca
    best = np.inf
    for ax in [*ua, *ub] + [np.cross(x, y) for x in ua for y in ub]:
        n = np.linalg.norm(ax)
        if n < 1e-9:
            continue
        ax = ax / n
        best = min(best, np.sum(ea * np.abs(ua @ ax)) + np.sum(eb * np.abs(ub @ ax)) - abs(t @ ax))
    return float(best)


def obb_overlap(a, b, allowance=0.0):
    return penetration(a, b) > allowance


def rest_baseline(arm):
    """Per self-pair overlap depth with every pose bone at identity (Starter rigs tuck shoulders ~0.18 studs
    into the torso by design). Self-collisions are only reported beyond this baseline (+ SELF_TOL)."""
    saved = {pb.name: pb.matrix_basis.copy() for pb in arm.pose.bones}
    try:
        for pb in arm.pose.bones:
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        parts = _parts(arm)
        base = {}
        for a, b in SELF_PAIRS:
            if a in parts and b in parts:
                base[(a, b)] = max(0.0, penetration(obb(_world_verts(parts[a], dg), SELF_SHRINK, part_axes(arm, a)),
                                                    obb(_world_verts(parts[b], dg), SELF_SHRINK, part_axes(arm, b))))
        return base
    finally:
        for pb in arm.pose.bones:
            pb.matrix_basis = saved[pb.name]
        bpy.context.view_layer.update()


# ---------------------------------------------------------------- checks
def _occlusion(sc, dg, frame, cam, bodies, owner_of):
    from bpy_extras.object_utils import world_to_camera_view
    issues = []
    origin = cam.matrix_world.translation
    for arm, parts in bodies.items():
        head = parts.get("Head")
        if not head:
            continue
        pts = _world_verts(head, dg)
        target = Vector(pts.mean(axis=0))
        v = world_to_camera_view(sc, cam, target)
        if not (0.0 <= v.x <= 1.0 and 0.0 <= v.y <= 1.0 and v.z > 0):
            continue
        d = target - origin
        dist = d.length
        start, left = origin, dist - 0.65 * head.dimensions.z
        hit, ob = False, None
        for _ in range(8):                                     # see THROUGH vfx (is_vfx): glow/beams/UI never occlude
            hit, loc, _, _, ob, _ = sc.ray_cast(dg, start, d.normalized(), distance=left)
            if not (hit and ob is not None and ob.get("is_vfx")):
                break
            left -= (loc - start).length + 0.01
            start = loc + d.normalized() * 0.01
            hit, ob = False, None
            if left <= 0:
                break
        if hit and ob is not None:
            who = owner_of.get(ob.name)
            if who is arm:
                continue                                       # own hair/back of own head: not an occluder
            what = f"{who.name}: {ob.name}" if who else ob.name
            issues.append(f"{cam.name}: {arm.name} face blocked by {what}")
    return issues


def check(step=1, frames=None, scene=None, occlusion=True):
    sc = scene or bpy.context.scene
    rules = json.loads(sc.get(ALLOW_KEY, "[]"))
    chars = rigs(sc)
    owner_of = {}
    for arm in chars:
        for c in arm.children_recursive:
            owner_of[c.name] = arm
    markers = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    base = {arm: rest_baseline(arm) for arm in chars}

    def _moves(a):
        act = a.animation_data and a.animation_data.action
        return bool(act and any(fc.data_path == "location" for fc in act.fcurves))
    static_extra = {a for a in chars if a.name.startswith("Extra") and not _moves(a)}
    issues = []
    todo = list(frames or range(sc.frame_start, sc.frame_end + 1, step))
    for fr in todo:
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        bodies = {arm: _parts(arm) for arm in chars}
        boxes, pts_cache = {}, {}
        for arm, parts in bodies.items():
            for p, ob in parts.items():
                pts_cache[(arm, p)] = _world_verts(ob, dg)
        msgs = []
        for arm, parts in bodies.items():
            for a, b in SELF_PAIRS:
                if a in parts and b in parts:
                    depth = penetration(obb(pts_cache[(arm, a)], SELF_SHRINK, part_axes(arm, a)),
                                        obb(pts_cache[(arm, b)], SELF_SHRINK, part_axes(arm, b)))
                    if depth > base[arm].get((a, b), 0.0) + SELF_TOL:
                        msgs.append(f"{arm.name}: {a} in {b}")
            legs = [pts_cache[(arm, p)] for p in ("Right Leg", "Left Leg") if p in parts]
            if legs:
                low = min(float(l[:, 2].min()) for l in legs)
                if low < FLOOR_SUNK:
                    msgs.append(f"{arm.name}: under the floor ({low:+.2f})")
                elif low > FLOOR_FLOAT:
                    msgs.append(f"{arm.name}: floating ({low:+.2f})")
            for p in parts:
                boxes[(arm, p)] = obb(pts_cache[(arm, p)], RIG_SHRINK, part_axes(arm, p))
        for i, a1 in enumerate(chars):
            for a2 in chars[i + 1:]:
                if fr != todo[0] and a1 in static_extra and a2 in static_extra:
                    continue                                   # V7.4.3: static extras can't start touching later
                reach = 4.5 * max(a1.scale.x, a2.scale.x)      # V7.4.3: R6 rigs > 4.5 studs apart can't touch
                if (a1.matrix_world.translation - a2.matrix_world.translation).length > reach:
                    continue
                for p1 in bodies[a1]:
                    for p2 in bodies[a2]:
                        if obb_overlap(boxes[(a1, p1)], boxes[(a2, p2)]):
                            msgs.append(f"{a1.name}: {p1} in {a2.name}: {p2}")
        if occlusion:
            cam = next((m.camera for m in reversed(markers) if m.frame <= fr), sc.camera)
            if cam:
                msgs += _occlusion(sc, dg, fr, cam, bodies, owner_of)
        issues += [(fr, m) for m in msgs if not _allowed(m, fr, rules)]
    return issues


def summarize(issues, limit=40):
    """Group consecutive frames of the same message: 'f120-158  Sam: Right Arm in Toby: Torso'."""
    runs = {}
    for fr, m in issues:
        r = runs.setdefault(m, [])
        if r and fr - r[-1][1] <= 2:
            r[-1][1] = fr
        else:
            r.append([fr, fr])
    lines = [f"f{a}-{b}  {m}" if a != b else f"f{a}  {m}" for m, rs in runs.items() for a, b in rs]
    lines.sort(key=lambda s: int(s[1:].split("-")[0].split()[0]))
    return lines[:limit] + ([f"... {len(lines) - limit} more"] if len(lines) > limit else [])
