# Blender 4.2 Brand-New Asset, Hub & Master Rig Specification (Zero Legacy Reuse)

## 1. Global Export Rules (Every `.glb`)
- **Tool:** Blender 4.2 LTS (`glTF 2.0 Binary / .glb`), authored 100% fresh—**ZERO reuse** of any `.glb`, `.blend`, rig, or texture from `three_v8/`, `stillpoint_v9/`, or `assets/v8_cache/`.
- **Orientation & Scale:** `+Y` Up, `+Z` Front, `1 Blender unit = 1 meter`.
- **Textures:** Poly Haven CC0 + ambientCG CC0 + Fab Quixel Megascans PBR (`BaseColor`, `Roughness`, `Metallic`, `Normal`), downscaled to `1K–2K` WebP/KTX2. Enable **Draco mesh compression** on static hubs/props.
- **No Low-Poly Blockiness:** Apply clean edge bevels (2 segments, small width) so rim lights catch cleanly, paired with real PBR roughness/normal maps.

## 2. Phase 1 Hub Slice: `hub_anchor4_ep01.glb`
Build on a strict **2m / 4m modular grid** containing ONLY the 2 nodes needed for Episode 1:
1. **Node 1 — The Seam Checkpoint (`node:seam_fence`, `node:town_road`, `node:canyon_rim_high`):**
   - Sheared two-lane weathered asphalt road ending abruptly at a chain-link quarantine fence, guard booth, flickering sodium streetlamp, and an empty anchor slot where `parcel_canyon.glb` (40-ft red-rock cliff) loads seamlessly (swapped for `parcel_pines.glb` in Episode 4).
2. **Node 2 — Sora's 24-Hour Corner Store:**
   - Warm interior with wooden counter, 2 stools, glass front door with hanging bell facing the Seam, shelving with instanced cans/boxes, kitchen doorframe behind the counter with painted height marks (`Niko 9`, `10`, `11`), and wall space for `notice_board.glb`.

### Required Named Camera Empties inside `hub_anchor4_ep01.glb`
Every camera anchor referenced in `episodes/ep01_the_fence/story.json` MUST exist by exact name as a Blender `Empty` (or `Camera`) node:
1. `CAM_STORE_POT_MACRO`
2. `CAM_STORE_DOOR`
3. `CAM_STORE_OTS_A`
4. `CAM_STORE_COUNTER_2SHOT`
5. `CAM_STORE_DOOR_EXT`
6. `CAM_SEAM_LOW`
7. `CAM_SEAM_OTS_HALE`
8. `CAM_SEAM_CLOSE_HALE`
9. `CAM_SEAM_SHOE_MACRO`
10. `CAM_SEAM_TILT_UP`

## 3. Master Skinned Rig: `rig_studverse_master.glb`
All characters (`niko_11.glb`, `sora.glb`, `hale.glb`, and future age-ups `niko_15.glb`, `niko_22.glb`) MUST share this exact Mixamo-compatible bone hierarchy so **one `animations_bank.glb` drives the entire cast**:
- **Core Spine:** `Hips` -> `Spine` -> `Spine1` -> `Spine2` -> `Neck` -> `Head`
- **Arms (L & R):** `LeftShoulder` -> `LeftArm` -> `LeftForeArm` -> `LeftHand` (and `Right*`)
- **Legs (L & R):** `LeftUpLeg` -> `LeftLeg` -> `LeftFoot` -> `LeftToeBase` (and `Right*`)
- **Secondary Spring Bones:** `CoatHem` (child of `Hips`), `BagStrap` (child of `Spine2`)
- **Attachment Sockets (Empties):** `HandSocketR`, `HandSocketL`, `HeadSocket`, `BackSocket`
- **Face Surface:** `FaceArc` mesh parented to `Head` with clean `0..1` UV mapping driven by the brand-new procedural `1024x1024` `CanvasTexture` vector face/viseme renderer (solid dark-ink `#1A120F` vertical oval eyes, single upper-left white catchlight, no sclera ring, no anime iris, bold tapered eyebrows below hair).

## 4. Starter Animation Bank: `animations_bank.glb`
Retarget **once in Blender** from Mixamo / open-source mocap onto `rig_studverse_master`, push each clip to its own **NLA Track**, and export skeleton + animations only (no mesh). Required 8 exact clip names for Episode 1:
1. `stir_pot`
2. `casual_talk`
3. `hand_over_mug`
4. `crouch_sneak`
5. `kid_bounce_walk`
6. `adult_stride`
7. `relaxed_idle`
8. `freeze_lookback`

## 5. Episode 1 Hero Props (4 `.glb`s)
1. `assets/props/stew_pot.glb` (worn metal pot + lid + ladle)
2. `assets/props/chipped_mug.glb` (signature chipped blue ceramic mug—pays off in Ep 9)
3. `assets/props/notice_board.glb` (corkboard with crisp readable texture: `NEXT SHIFT: 11 DAYS` + faded photo of old street)
4. `assets/props/metal_toy.glb` (scuffed small metal toy lying just past the chain-link fence)
