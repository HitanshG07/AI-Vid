// Pure-data vocabulary shared by the Node linter and the browser compiler (no three.js imports here).
export const EXPRESSIONS = {          // name -> [eyes, mouth, optional decal]
  neutral: ['eyes-normal', 'mouth-closed'], happy: ['eyes-anime_happy', 'mouth-smile'], laugh: ['eyes-anime_happy', 'mouth-wide'],
  sad: ['eyes-sad', 'mouth-sad'], angry: ['eyes-angry', 'mouth-closed'], smug: ['eyes-normal', 'mouth-smile'],
  sneer: ['eyes-angry', 'mouth-smile'], shock: ['eyes-wide', 'mouth-o'], terror: ['eyes-anime_terror', 'mouth-o', 'decal-dread_shadow'],
  determined: ['eyes-angry', 'mouth-closed'], awe: ['eyes-anime_normal', 'mouth-smile', 'decal-blush_heavy'], cheer: ['eyes-anime_happy', 'mouth-a'],
  closed_smile: ['eyes-anime_closed', 'mouth-smile'], worried: ['eyes-sad', 'mouth-o'],
};
export const POSES = ['idle', 'talk', 'shock_recoil', 'rescue_lunge', 'offer_heart', 'panic_chest', 'hero_confident', 'warm_embrace', 'hero_powerup', 'cheer', 'point', 'sad',
  'film_phone', 'stumble', 'pull_back', 'stunned'];
export const OUTFIT_NAMES = ['girl', 'boy', 'pink_white', 'burgundy_knit', 'white_long', 'cream_puffer', 'pastel_cardigan', 'grey_knit', 'gold_knit',
  'red_hoodie', 'green_tee', 'yellow_tee', 'purple_tee', 'orange_tee', 'teal_tee',
  'kova_age11_rain', 'rory_age11_hoodie', 'maren_age16_guild', 'haldane_suit', 'arthur_flannel'];
export const HAIRS = ['messy_brown', 'girl_long', 'blonde_a', 'spiky_blonde', 'brown_bun', 'ponytail_black', 'vintage_50s_brown'];
export const SHOT_TYPES_WITH_RIM = ['closeup', 'ots_left', 'ots_right'];
export const MOOD_WEATHER = {
  sunny_vibrant: ['none', 'sakura_petals', 'golden_dust_motes'],
  golden_sunset: ['none', 'sakura_petals', 'golden_dust_motes'],
  indoor_school: ['none', 'golden_dust_motes'],
  magical_night: ['none', 'snow', 'fireflies'],
  rainy_grey: ['none', 'rain'],
  harbor_overcast: ['none', 'rain'],
  harbor_golden: ['none', 'golden_dust_motes'],
};
export const SET_DEFAULT_MOOD = { town_street: 'sunny_vibrant', school_campus: 'indoor_school', pinecrest_park: 'magical_night', oakhaven_market_pier: 'harbor_overcast' };
export const WALK_SPEED = 2.6, RUN_SPEED = 7.0;   // studs / s
