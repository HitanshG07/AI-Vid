// Verified hair catalog (Run-4 audit). Only clean, smooth .glb hairs may be mounted; corrupted / low-poly assets are refused.
export const HAIR_OK = {
  messy_brown: {}, girl_long: {}, blonde_a: {}, spiky_blonde: {}, brown_bun: {}, ponytail_black: {},
  vintage_50s_brown: {},
};
export const HAIR_BLACKLIST = {
  beanie_hat: 'white scribble UVs', beautiful_brown: '244-vert low poly', curly_hair_a: 'jagged wire-sponge shading',
  short_wavy_brown: 'faceted low-poly crown (patchy shading even with smoothed normals) - use messy_brown',
};
export function checkHair(id) {
  if (HAIR_BLACKLIST[id]) throw new Error(`hair "${id}" is blacklisted: ${HAIR_BLACKLIST[id]}`);
  if (!HAIR_OK[id]) throw new Error(`hair "${id}" is not in the verified catalog`);
  return id;
}
