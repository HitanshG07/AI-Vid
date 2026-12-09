// STILLPOINT preset cast (docs/STILLPOINT_BIBLE.md). A story.json cast entry may say {"preset": "kova_age11"}; the preset
// fills every field the entry leaves out. `glb` names custom assets_glb parts (procedural fallback if missing). Pure data: imported by the Node linter AND the browser compiler.
export const STILLPOINT_CAST = {
  kova_age11: { style: 'boy', outfit: 'kova_age11_rain', hair: 'messy_brown', hairTint: '#3B2416', scale: 0.82, hairLift: 0.14,
    hairStreak: { color: '#F4A21A' }, accessories: ['red_cord_pin'], glb: { hair: 'kova_hair', torso: 'kova_jacket' } },
  rory_age11: { style: 'boy', outfit: 'rory_age11_hoodie', hair: 'messy_brown', scale: 0.8, hat: 'crimson_beanie', glb: { head: 'rory_beanie', torso: 'rory_hoodie' } },
  maren_age16: { style: 'girl', outfit: 'maren_age16_guild', hair: 'ponytail_black', hairTint: '#3B2416', scale: 0.94,
    slateSegments: ['knuckles'], accessories: ['guild_badge'], glb: { hair: 'maren_hair', torso: 'maren_jacket' } },
  pier9_monument: { style: 'boy', outfit: 'arthur_flannel', hair: 'messy_brown', scale: 1.1, hairLift: 0.16, monument: true },
  dockworker_a: { style: 'boy', outfit: 'arthur_flannel', hair: 'messy_brown', hairTint: '#2A2A2A' },
  dockworker_b: { style: 'girl', outfit: 'maren_age16_guild', hair: 'brown_bun' },
};

export function resolveCast(d) {
  if (!d.preset) return d;
  const p = STILLPOINT_CAST[d.preset];
  if (!p) throw new Error(`cast preset "${d.preset}" unknown -> use one of ${Object.keys(STILLPOINT_CAST).join(', ')}`);
  const { preset, ...rest } = d;
  return { ...p, ...rest };
}
