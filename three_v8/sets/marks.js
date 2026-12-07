// Named stage marks for every set (pure data: imported by the browser engine AND the Node linter).
// x, z in studs; facing = yaw hint in radians (0 = toward the default camera at +z); zone = school_campus zone.

export const TOWN_STREET_MARKS = {
  cafe_left: { x: -3.4, z: 2.0, facing: 0.45 }, cafe_right: { x: 2.6, z: 0.8, facing: -0.5 }, cafe_center: { x: 0, z: 2.6, facing: 0 },
  plaza_front: { x: 0, z: 4.6, facing: 0 }, plaza_left: { x: -4.6, z: 0.6, facing: 0.45 }, plaza_right: { x: 4.2, z: 1.0, facing: -0.5 },
  plaza_far_left: { x: -8.2, z: -1.0, facing: 0.3 }, plaza_far_right: { x: 8.4, z: -0.6, facing: -0.5 },
  walk_left: { x: -3.6, z: -2.6, facing: 0.3 }, walk_right: { x: 8.6, z: -2.6, facing: -0.3 },
  terrace: { x: 3.6, z: -0.5, facing: -0.2 }, curb_safe: { x: 1.8, z: 5.2, facing: 0.3 }, curb_back: { x: -0.8, z: 3.4, facing: 0.2 }, street_corner: { x: 6.0, z: 4.4, facing: -0.5 },
  crosswalk_entry: { x: 2.2, z: 6.4, facing: 0.15 }, rescue_reach: { x: 2.2, z: 5.4, facing: 0 }, crosswalk_mid: { x: 2.2, z: 8.2, facing: 0.15 },
  block2_left: { x: -18.4, z: 0.4, facing: 0.3 }, block2_right: { x: 18.4, z: 0.4, facing: -0.3 },
  car_start: { x: 40, z: 8.6, facing: Math.PI }, car_approach: { x: 22, z: 8.6, facing: Math.PI }, car_stop: { x: 8.6, z: 8.6, facing: Math.PI }, car_brake: { x: 7.2, z: 8.6, facing: Math.PI }, car_exit: { x: -40, z: 8.6, facing: Math.PI },
};

export const SCHOOL_CAMPUS_MARKS = {
  hall_left: { x: -2.5, z: 1.0, facing: 1.05, zone: 'hallway' }, hall_right: { x: 2.5, z: 1.0, facing: -1.05, zone: 'hallway' },
  hall_center: { x: 0, z: 2.0, facing: 0, zone: 'hallway' }, hall_front: { x: 0.5, z: 4.2, facing: 0, zone: 'hallway' },
  locker_A: { x: -8.6, z: -1.8, facing: 0.5, zone: 'hallway' }, locker_B: { x: 7.4, z: -2.0, facing: -0.5, zone: 'hallway' },
  locker_C: { x: 10.6, z: -1.4, facing: -0.7, zone: 'hallway' }, hall_door: { x: -6.6, z: -1.6, facing: 0.3, zone: 'hallway' },
  chalkboard: { x: 100, z: -2.4, facing: 0, zone: 'classroom' }, teacher_desk: { x: 100 + 4.6, z: -1.0, facing: -0.4, zone: 'classroom' },
  desk_1: { x: 100 - 4.4, z: 3.4, facing: Math.PI * 0.85, zone: 'classroom' }, desk_2: { x: 100 + 0.6, z: 3.4, facing: Math.PI, zone: 'classroom' },
  class_aisle: { x: 100 - 1.9, z: 5.6, facing: 0.2, zone: 'classroom' },
  rooftop_edge: { x: -100, z: -3.2, facing: 0, zone: 'rooftop' }, rooftop_left: { x: -100 - 3.6, z: -1.6, facing: 0.5, zone: 'rooftop' },
  rooftop_right: { x: -100 + 3.8, z: -1.8, facing: -0.5, zone: 'rooftop' }, roof_door: { x: -100 + 7.0, z: 3.0, facing: -0.9, zone: 'rooftop' },
  rooftop_pair_l: { x: -100 - 1.9, z: -1.8, facing: 1.0, zone: 'rooftop' }, rooftop_pair_r: { x: -100 + 1.9, z: -1.8, facing: -1.0, zone: 'rooftop' },
};
export const SCHOOL_ZONES = {
  hallway: { center: [0, 0, 0], shadowBox: { l: -14, r: 14, t: 9, b: -9, center: [0, 0, 0] }, mood: 'indoor_school' },
  classroom: { center: [100, 0, 0], shadowBox: { l: -13, r: 13, t: 9, b: -9, center: [100, 0, 1] }, mood: 'indoor_school' },
  rooftop: { center: [-100, 0, 0], shadowBox: { l: -14, r: 14, t: 12, b: -10, center: [-100, 0, 0] }, mood: 'sunny_vibrant' },
};

export const PINECREST_PARK_MARKS = {
  bonfire_west: { x: -3.6, z: -0.6, facing: 0.7 }, bonfire_east: { x: 3.6, z: -0.6, facing: -0.7 }, bonfire_south: { x: 0, z: 1.8, facing: 0 },
  bonfire_sw: { x: -2.2, z: 1.2, facing: 0.4 }, bonfire_se: { x: 2.2, z: 1.2, facing: -0.4 },
  path_start: { x: 1.0, z: 9.0, facing: Math.PI }, path_mid: { x: 0.4, z: 5.0, facing: Math.PI },
  bench_left: { x: -7.4, z: 1.6, facing: 0.6 }, bench_right: { x: 7.6, z: 1.6, facing: -0.6 },
  treeline_left: { x: -9.0, z: -4.0, facing: 0.5 }, treeline_right: { x: 9.2, z: -4.2, facing: -0.5 },
};

// Oakhaven Zone 1: Market Pier (z > -12) + Pier 9 Monument Plaza (far end, z < -14). Deck is flat at y = 0.
export const OAKHAVEN_MARKET_PIER_MARKS = {
  pier_front: { x: 0, z: 7.0, facing: 0 }, pier_left: { x: -5.2, z: 3.4, facing: 0.5 }, pier_right: { x: 5.6, z: 4.2, facing: -0.5 },
  stall_1: { x: -8.4, z: 4.0, facing: 0.8 }, stall_2: { x: -8.4, z: -2.0, facing: 0.8 }, stall_3: { x: -8.4, z: -8.0, facing: 0.8 },
  drop_zone: { x: 4.0, z: -2.0, facing: 0 }, drop_zone_edge: { x: 4.0, z: 2.2, facing: Math.PI }, toy_spot: { x: 4.6, z: -1.0, facing: 0 },
  kova_slide: { x: 0.6, z: 0.4, facing: 0.9 }, crane_base: { x: 10.0, z: -5.0, facing: -0.6 }, run_in: { x: -3.0, z: 10.0, facing: Math.PI },
  maren_stop: { x: -0.8, z: 2.4, facing: 0.6 }, pier_look: { x: -1.0, z: -8.0, facing: Math.PI },
  plaza_front: { x: 0, z: -16.0, facing: Math.PI }, plaza_left: { x: -3.6, z: -18.0, facing: 2.6 }, plaza_right: { x: 3.6, z: -18.0, facing: -2.6 },
  pier9_monument: { x: 0, z: -23.0, facing: 0 },
};

export const MARKS = { town_street: TOWN_STREET_MARKS, school_campus: SCHOOL_CAMPUS_MARKS, pinecrest_park: PINECREST_PARK_MARKS,
  oakhaven_market_pier: OAKHAVEN_MARKET_PIER_MARKS };
