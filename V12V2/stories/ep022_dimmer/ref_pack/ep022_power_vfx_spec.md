# Ep022 Procedural Three.js Power VFX & Impact Frame Spec (`v12_renderer/power_vfx.js`)

Keep Blender GLB <= 25 MB by building all elemental beams, bolts, crystal spikes, shockwave rings, and impact overlays **procedurally in Three.js** driven by cue timestamps in `story.json`.

## 4-Beat Impact Formula (Every Major Power Cast)
1. **Anticipation (`6–10f`):** Inward-pulling charge ring around caster's fist + slight ambient dip (`-0.15 EV`).
2. **Impact Frame (`1–3f`):** Full-frame high-contrast silhouette/color flash on exact hit frame (inverted white/element-tint flash; **2f reverse dark-indigo pulse `#1E1B4B`** for Mira's Dimmer).
3. **Hit-Stop (`2–4f`):** Briefly freeze character pose on hit so strikes carry physical weight.
4. **Shockwave & Afterglow (`10–18f`):** Flat expanding torus ring on wet pavement (`scale 0.2 -> 6.0`, fading alpha), radial spark streaks, fast-decaying camera shake, and a bright colored `PointLight` reflecting off the wet puddles.

## 5 Element Presets & Exact Colors
| Preset | Primary Color | Core Visual |
|---|---|---|
| `mint_sparks` | `#4ADE80` | Soft green rising specks around rookie hand |
| `ice_lance` | `#38BDF8` / `#E0F2FE` | Faceted cyan spikes popping from ground (`0 -> 1.15 -> 1.0` overshoot) + frost star + puddle glint |
| `fire_blast` | `#FF6B00` / `#FDE047` | Layered additive flame cone + spiraling ember streaks + warm flickering point light |
| `lightning_strike` | `#00F0FF` / `#FFFFFF` | Multi-branch jagged bolt re-seeded every 2f + rapid handheld shake + `+0.8 EV` strobe |
| `solar_overload` | `#FFE066` / `#FFFFFF` | Tall gold-white volumetric pillar + concentric halo rings + high bloom surge |
| `dimmer_pulse` | `#312E81` / `#6366F1` | **Imploding** dark-indigo ripple ring pulling glare inward + stepped bloom/exposure drop (`1.0 -> 0.72 -> 0.45 -> 0.25 -> warm amber`) |
