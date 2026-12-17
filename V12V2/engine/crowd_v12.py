"""Background extras (benchmark: SensBloxx wides show crowds). Pure planning here; layer_rig_anim spawns them with the
same rigid-R6 builder as the cast, so every gate (heads, decals, clipping, occlusion) covers them too.

story.json:
  "crowd": {"seed": 7, "standers": 6, "walkers": 3, "area": [x0, x1, y0, y1], "keep_clear": [[x, y, r], ...],
            "umbrella_share": 0.5, "walk_lane_y": [6.4, -15.0]}
Extras are background only: they never get story faces / gaze cues, and stay >= KEEP studs from the cast's marks.
"""
from __future__ import annotations

import math
import random

OUTFITS = {   # gender-locked pools (owner rule: gender field per cast entry)
    "male": [("017_Leo_shirt.png", "017_Leo_pants.png"), ("018_Eli_shirt.png", "018_Eli_pants.png"),
             ("018_Vance_shirt.png", "018_Vance_pants.png"), ("018_extra02_shirt_polo.png", "018_extra02_pants_polo.png"),
             ("018_extra03_shirt_band_tee.png", "018_extra03_pants_band_tee.png"),
             ("018_extra04_shirt_jacket_open.png", "018_extra04_pants_jacket_open.png")],
    "female": [("017_Chloe_shirt.png", "017_Chloe_pants.png"), ("017_Maya_shirt_v2.png", "017_Maya_pants.png"),
               ("021_Clara_shirt_blazer.png", "021_Clara_pants_blazer.png"),
               ("018_extra06_shirt_plain_tee.png", "018_extra06_pants_plain_tee.png")],
}
HAIR = {"male": ["short_wavy_brown", "spiky_blonde", "vintage_50s_brown"],
        "female": ["girl_long", "brown_bun", "blonde_a", "ponytail_black"]}
SKINS = [(0.96, 0.8, 0.69), (0.87, 0.68, 0.55), (0.72, 0.52, 0.38), (0.55, 0.38, 0.27), (0.98, 0.85, 0.75)]
FACES = ["calm", "neutral", "listening", "gentle_smile", "worried"]     # closed mouths: extras never upstage the leads
KEEP = 7.0            # studs from any cast mark (leads keep clean silhouettes)
SPACING = 5.2         # studs between extras (2 x arm reach 2.3 + 0.6 margin)
LANE_CLEAR = 3.6      # studs between standers (facing the street) and a walk lane


def plan_crowd(spec: dict, cast_marks: list, total_frames: int) -> list:
    """-> [{name, gender, shirt, pants, hair, skin, face, xy, yaw, walk: (xy0, xy1, f0, f1) | None, umbrella}]"""
    rnd = random.Random(spec.get("seed", 7))
    x0, x1, y0, y1 = spec["area"]
    clear = [(m[0], m[1], KEEP) for m in cast_marks] + [tuple(c) for c in spec.get("keep_clear", [])]
    placed, out = [], []

    lanes = spec.get("walk_lane_y", [y1]) if spec.get("walkers") else []

    def free(x, y):
        return all(math.hypot(x - a, y - b) >= r for a, b, r in clear) and \
            all(math.hypot(x - a, y - b) >= SPACING for a, b in placed) and \
            all(abs(y - ly) >= LANE_CLEAR for ly in lanes)

    for k in range(int(spec.get("standers", 6))):
        for _try in range(200):
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            if free(x, y):
                placed.append((x, y))
                g = rnd.choice(["male", "female"])
                sh, pa = rnd.choice(OUTFITS[g])
                out.append({"name": f"x{len(out) + 1:02d}", "gender": g, "shirt": sh, "pants": pa,
                            "hair": rnd.choice(HAIR[g]), "skin": rnd.choice(SKINS), "face": rnd.choice(FACES),
                            "xy": (x, y), "yaw": rnd.choice([155, 170, 180, 190, 205]), "walk": None,   # face the street
                            "umbrella": rnd.random() < spec.get("umbrella_share", 0.5)})
                break
    lane_dir = {ly: (k % 2 == 0) for k, ly in enumerate(lanes)}     # one direction + speed per lane: no crossings
    lane_next = {ly: 0 for ly in lanes}
    lane_count = {ly: 0 for ly in lanes}
    for k in range(int(spec.get("walkers", 0))):
        g = rnd.choice(["male", "female"])
        sh, pa = rnd.choice(OUTFITS[g])
        ly = lanes[k % len(lanes)]
        left = lane_dir[ly]
        xa, xb = (x0 - 6, x1 + 6) if left else (x1 + 6, x0 - 6)
        back = (-1 if left else 1) * 2 * SPACING * lane_count[ly]  # later walkers wait further off-screen, in line
        lane_count[ly] += 1
        xa, xb = xa + back, xb + back
        speed = 0.085                                         # studs / frame (2.55 studs/s), same for the lane
        f0 = lane_next[ly] + rnd.randint(0, 40)
        lane_next[ly] = f0 + int(2 * SPACING / speed)         # next walker on this lane starts >= 2 spacings later
        f1 = min(total_frames - 2, f0 + int(abs(xb - xa) / speed))
        xb = xa + (xb - xa) * (f1 - f0) * speed / abs(xb - xa)
        out.append({"name": f"x{len(out) + 1:02d}", "gender": g, "shirt": sh, "pants": pa,
                    "hair": rnd.choice(HAIR[g]), "skin": rnd.choice(SKINS), "face": rnd.choice(FACES),
                    "xy": (xa, ly), "yaw": 270 if xb > xa else 90, "walk": ((xa, ly), (xb, ly), f0, f1),
                    "umbrella": rnd.random() < spec.get("umbrella_share", 0.5)})
    return out
