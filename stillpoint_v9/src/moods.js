// Lighting + HDR environment mood presets. All envs/lights are built ONCE; apply() only toggles/retunes them, so mood
// switches allocate nothing (renderer.info stays flat).
import * as THREE from 'three';

function equirect(fn, w = 512, h = 256) {
  const data = new Float32Array(w * h * 4), d = new THREE.Vector3();
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const th = (x / w) * Math.PI * 2 - Math.PI, ph = (0.5 - (y + 0.5) / h) * Math.PI;
    d.set(Math.cos(ph) * Math.sin(th), Math.sin(ph), Math.cos(ph) * Math.cos(th));
    const c = fn(d), i = (y * w + x) * 4;
    data[i] = c[0]; data[i + 1] = c[1]; data[i + 2] = c[2]; data[i + 3] = 1;
  }
  const t = new THREE.DataTexture(data, w, h, THREE.RGBAFormat, THREE.FloatType);
  t.mapping = THREE.EquirectangularReflectionMapping; t.magFilter = t.minFilter = THREE.LinearFilter; t.needsUpdate = true;
  return t;
}
const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);

export const SUN_DIR = new THREE.Vector3(-Math.sin(0.61) * Math.cos(0.66), Math.sin(0.66), Math.cos(0.61) * Math.cos(0.66)).normalize();
const SUNSET_DIR = new THREE.Vector3(-0.35, 0.24, -0.90).normalize();       // low golden sun behind the rooftop skyline
const MOON_DIR = new THREE.Vector3(-0.55, 0.62, -0.56).normalize();         // behind-left: cool rim

export function buildMoods(renderer, scene) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const bake = (eq) => { const t = pmrem.fromEquirectangular(eq).texture; eq.dispose(); return t; };
  const envs = {
    sunny_vibrant: bake(equirect((d) => {
      const c = d.y >= 0 ? mix([0.95, 0.88, 0.78], [0.10, 0.32, 0.85], Math.pow(d.y, 0.45)) : mix([0.95, 0.88, 0.78], [0.62, 0.50, 0.38], Math.min(1, -d.y * 4));
      const sd = d.dot(SUN_DIR), disc = sd > 0.9995 ? 11 : 0, glow = Math.pow(Math.max(0, sd), 64) * 2.5;
      return [c[0] * 1.6 + disc + glow, c[1] * 1.6 + disc * 0.95 + glow * 0.9, c[2] * 1.6 + disc * 0.85 + glow * 0.7];
    })),
    indoor_school: bake(equirect((d) => {                    // white fluorescent ceiling band, warm floor bounce
      const ceil = d.y > 0.55 ? 3.2 * Math.pow((d.y - 0.55) / 0.45, 0.6) : 0;
      const c = d.y >= 0 ? mix([0.86, 0.84, 0.8], [0.95, 0.95, 0.93], d.y) : mix([0.86, 0.84, 0.8], [0.62, 0.52, 0.42], Math.min(1, -d.y * 3));
      return [c[0] + ceil, c[1] + ceil, c[2] + ceil * 1.02];
    })),
    magical_night: bake(equirect((d) => {                    // deep indigo twilight, warm low horizon, cool moon disc
      const y = Math.max(0, d.y), c = d.y >= 0 ? (y < 0.1 ? mix([0.79, 0.42, 0.26], [0.42, 0.23, 0.36], y / 0.1) : y < 0.32
        ? mix([0.42, 0.23, 0.36], [0.11, 0.18, 0.37], (y - 0.1) / 0.22) : mix([0.11, 0.18, 0.37], [0.04, 0.067, 0.157], Math.min(1, (y - 0.32) / 0.43)))
        : mix([0.20, 0.14, 0.20], [0.30, 0.32, 0.40], Math.min(1, -d.y * 3));
      const md = d.dot(MOON_DIR), moon = md > 0.9993 ? 4.0 : Math.pow(Math.max(0, md), 80) * 0.8;
      return [c[0] + moon * 0.75, c[1] + moon * 0.85, c[2] + moon];
    })),
    golden_sunset: bake(equirect((d) => {                    // deep golden horizon -> coral-orange -> twilight violet zenith
      const y = Math.max(0, d.y), c = d.y >= 0 ? (y < 0.13 ? mix([0.95, 0.45, 0.08], [0.76, 0.19, 0.10], y / 0.13) : y < 0.34
        ? mix([0.76, 0.19, 0.10], [0.28, 0.08, 0.26], (y - 0.13) / 0.21) : mix([0.28, 0.08, 0.26], [0.055, 0.025, 0.16], Math.min(1, (y - 0.34) / 0.40)))
        : mix([0.52, 0.24, 0.16], [0.20, 0.14, 0.20], Math.min(1, -d.y * 3));
      const sd = d.dot(SUNSET_DIR), disc = sd > 0.9985 ? 9.5 : 0, glow = Math.pow(Math.max(0, sd), 22) * 2.2;
      return [c[0] * 1.1 + disc + glow, c[1] * 1.1 + disc * 0.75 + glow * 0.62, c[2] * 1.1 + disc * 0.35 + glow * 0.25];
    })),
  };
  pmrem.dispose();

  const sun = new THREE.DirectionalLight(0xfff3d6, 3.8);
  sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.025; sun.shadow.radius = 4;
  const key = new THREE.DirectionalLight(0xfff8ee, 2.2);           // indoor ceiling key (mostly overhead)
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0005; key.shadow.normalBias = 0.03; key.shadow.radius = 5;
  const moon = new THREE.DirectionalLight(0x6ba3ff, 1.8);          // cool blue moon rim from behind, no shadow
  const fire = new THREE.PointLight(0xff8a2b, 60, 34, 1.6);        // bonfire: real cast shadows on faces + snow
  fire.castShadow = true; fire.shadow.mapSize.set(1024, 1024); fire.shadow.bias = -0.002; fire.shadow.radius = 6;
  const hemi = new THREE.HemisphereLight(0xb5d9ff, 0xd9be9e, 0.5);
  const fill = new THREE.DirectionalLight(0xfff2dc, 0.4);          // 45-deg face fill, never shadows
  const rimSun = new THREE.DirectionalLight(0xffd28a, 1.1);        // V9 golden-hour rim from behind-left, no shadow
  const bounce = new THREE.DirectionalLight(0x5a63b8, 0.35);       // V9 cool-indigo sky bounce on the shadow side
  const all = [sun, key, moon, fire, hemi, fill, rimSun, bounce];
  [sun, key, moon, fill, rimSun, bounce].forEach((l) => scene.add(l, l.target));
  scene.add(fire, hemi);

  const fit = (light, box, dir, dist = 40) => {
    const c = light.shadow.camera;
    c.left = box.l; c.right = box.r; c.top = box.t; c.bottom = box.b; c.near = 1; c.far = dist * 2.2;
    c.updateProjectionMatrix();
    light.target.position.set(...(box.center || [0, 0, -1]));
    light.position.copy(light.target.position).addScaledVector(dir, dist);
  };
  let current = null, fireBase = new THREE.Vector3();

  function apply(name, set) {
    scene.fog = null;
    current = name;
    all.forEach((l) => { l.visible = false; });
    hemi.visible = fill.visible = true;
    fill.position.set(9, 7.5, 12); fill.target.position.set(0, 4.2, 0.6);
    if (name === 'sunny_vibrant') {
      sun.visible = true; sun.castShadow = true; sun.intensity = 3.8; sun.color.set(0xfff3d6);
      fit(sun, set.shadowBox, SUN_DIR);
      hemi.color.set(0xb5d9ff); hemi.groundColor.set(0xd9be9e); hemi.intensity = 0.42;
      fill.color.set(0xfff2dc); fill.intensity = 0.4;
      scene.background = null;
    } else if (name === 'indoor_school') {
      sun.castShadow = false;                                       // the sun can never shine through walls/ceilings
      key.visible = true; key.intensity = 2.6; key.color.set(0xffd9a8);   // warm window sun from behind-above (diagonal)
      fit(key, set.shadowBox, new THREE.Vector3(-0.35, 1, 0.55).normalize(), 18);
      hemi.color.set(0xfff1dc); hemi.groundColor.set(0x8a5a3c); hemi.intensity = 0.45;
      fill.color.set(0xffe6c8); fill.intensity = 0.5;
      scene.background = new THREE.Color(0x2b2622);
    } else if (name === 'rainy_grey') {                             // overcast: soft dim sun, grey sky, wet sheen
      sun.visible = true; sun.castShadow = true; sun.intensity = 1.3; sun.color.set(0xdfe6f0);
      fit(sun, set.shadowBox, SUN_DIR);
      hemi.color.set(0xaab4c4); hemi.groundColor.set(0x5a5650); hemi.intensity = 0.9;
      fill.color.set(0xe6ecf4); fill.intensity = 0.45;
      scene.background = new THREE.Color(0x7d8794);
    } else if (name === 'golden_sunset') {
      sun.visible = true; sun.castShadow = true; sun.intensity = 3.2; sun.color.set(0xffb463);
      fit(sun, set.shadowBox, SUNSET_DIR);
      hemi.color.set(0xffb899); hemi.groundColor.set(0x6b4b5c); hemi.intensity = 0.65;
      fill.color.set(0xffd2a6); fill.intensity = 0.72;
      scene.background = null;
    } else if (name === 'harbor_overcast') {                        // STILLPOINT: moody 4:1 coastal daylight
      sun.visible = true; sun.castShadow = true; sun.intensity = 2.6; sun.color.set(0xdce8f8);
      fit(sun, set.shadowBox, SUN_DIR);
      hemi.color.set(0x7c96b8); hemi.groundColor.set(0x3a3230); hemi.intensity = 0.52;
      fill.color.set(0xc4d4e8); fill.intensity = 0.36;
      scene.background = new THREE.Color(0x8899ab);
      scene.fog = new THREE.FogExp2(0x8899ab, 0.0042);
    } else if (name === 'harbor_golden') {                          // STILLPOINT V9: ~5.5:1 golden key vs indigo shadow, rim-carved silhouettes
      sun.visible = true; sun.castShadow = true; sun.intensity = 4.2; sun.color.set(0xffb057);
      fit(sun, set.shadowBox, SUNSET_DIR);
      hemi.color.set(0x7d92be); hemi.groundColor.set(0x302436); hemi.intensity = 0.28;
      fill.color.set(0xe8c9b0); fill.intensity = 0.20;
      rimSun.visible = true; rimSun.target.position.set(0, 3, 0); rimSun.position.set(-14, 9, -20);
      bounce.visible = true; bounce.target.position.set(0, 3, 0); bounce.position.set(16, 6, 10);
      scene.background = null;
      scene.fog = new THREE.FogExp2(0x9c6b6e, 0.0017);
    } else if (name === 'magical_night') {
      sun.castShadow = false;
      moon.visible = true; moon.intensity = 1.8;
      moon.target.position.set(0, 2, 0); moon.position.copy(MOON_DIR).multiplyScalar(40);
      hemi.color.set(0x2a3a78); hemi.groundColor.set(0x1a1420); hemi.intensity = 0.45;
      fill.color.set(0xffb27a); fill.intensity = 0.32;              // warm bounce keeps anime faces readable
      if (set.firePos) { fire.visible = true; fireBase.copy(set.firePos); fire.position.copy(fireBase); }
      else { fill.intensity = 0.55; fill.color.set(0xffd9b0); }    // street at night: streetlamp-warm fill instead
      scene.background = new THREE.Color(0x070a1c);
    }
    scene.environment = envs[{ rainy_grey: 'sunny_vibrant', harbor_overcast: 'sunny_vibrant', harbor_golden: 'golden_sunset' }[name] || name];
    scene.environmentIntensity = name === 'harbor_overcast' ? 0.28 : name === 'harbor_golden' ? 0.24 : name === 'sunny_vibrant' ? 0.5 : name === 'golden_sunset' ? 0.55 : name === 'indoor_school' ? 0.5 : name === 'rainy_grey' ? 0.3 : 0.35;
  }

  function update(t) {
    if (current === 'magical_night' && fire.visible) {              // deterministic flicker
      fire.intensity = 55 + 12 * Math.sin(t * 13.1) + 7 * Math.sin(t * 27.7 + 1.3) + 4 * Math.sin(t * 51.3);
      fire.position.set(fireBase.x + 0.08 * Math.sin(t * 9), fireBase.y + 0.1 * Math.sin(t * 11), fireBase.z);
    }
  }
  return { envs, lights: { sun, key, moon, fire, hemi, fill, rimSun, bounce }, apply, update, get current() { return current; } };
}
