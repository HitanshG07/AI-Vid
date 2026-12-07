// Weather presets: one GPU-animated Points system each (built once, toggled; zero per-frame CPU work).
// Strictly gated by mood: a preset that is not compatible with the shot's mood throws in the compiler.
import * as THREE from 'three';
import { rng } from './sets.js';

export { MOOD_WEATHER } from './vocab.js';
// fall: units/s down; sway; size px@1; color; shape: 0 round bokeh, 1 streak, 2 petal, 3 glow
const P = {
  snow: { n: 2200, fall: 1.1, sway: 0.6, size: 110, color: [0.95, 0.97, 1.0], shape: 0, alpha: 0.9 },
  rain: { n: 3000, fall: 26, sway: 0.0, size: 90, color: [0.75, 0.82, 0.95], shape: 1, alpha: 0.55 },
  sakura_petals: { n: 600, fall: 0.9, sway: 1.4, size: 120, color: [1.0, 0.72, 0.82], shape: 2, alpha: 0.95 },
  fireflies: { n: 220, fall: -0.15, sway: 1.1, size: 70, color: [2.4, 2.6, 0.7], shape: 3, alpha: 1.0 },
  golden_dust_motes: { n: 700, fall: 0.06, sway: 0.35, size: 34, color: [2.2, 1.7, 0.8], shape: 3, alpha: 0.7 },
};

function system(name, cfg, seed) {
  const r = rng(seed), seeds = new Float32Array(cfg.n * 4);
  for (let i = 0; i < cfg.n; i++) { seeds[i * 4] = (r() - 0.5) * 50; seeds[i * 4 + 1] = r() * 20; seeds[i * 4 + 2] = -22 + r() * 36; seeds[i * 4 + 3] = r(); }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(cfg.n * 3), 3));
  geo.setAttribute('seed', new THREE.BufferAttribute(seeds, 4));
  const add = cfg.shape === 3;
  const mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: add ? THREE.AdditiveBlending : THREE.NormalBlending,
    toneMapped: !add,
    uniforms: { uTime: { value: 0 }, uOrigin: { value: new THREE.Vector3() } },
    vertexShader: `attribute vec4 seed; uniform float uTime; uniform vec3 uOrigin; varying float vA; varying float vR;
      void main(){ float y = mod(seed.y - uTime * ${cfg.fall.toFixed(3)} * (0.8 + seed.w * 0.5), 20.0);
        vec3 p = uOrigin + vec3(seed.x + ${cfg.sway.toFixed(3)} * sin(uTime * 0.7 + seed.w * 30.0), y, seed.z + ${cfg.sway.toFixed(3)} * 0.6 * cos(uTime * 0.5 + seed.w * 17.0));
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        vA = ${cfg.alpha.toFixed(2)} * (0.55 + 0.45 * seed.w) * ${cfg.shape === 3 ? '(0.5 + 0.5 * sin(uTime * (1.5 + seed.w * 3.0) + seed.w * 40.0))' : '1.0'};
        vR = uTime * (1.0 + seed.w * 2.0) + seed.w * 6.28;
        gl_PointSize = clamp((${cfg.size.toFixed(1)} * (0.6 + seed.w * 0.6)) / -mv.z, 1.5, 26.0); gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `varying float vA; varying float vR; void main(){ vec2 q = gl_PointCoord - 0.5; float a;
        ${cfg.shape === 1 ? 'a = smoothstep(0.06, 0.0, abs(q.x)) * smoothstep(0.5, 0.2, abs(q.y));'
        : cfg.shape === 2 ? 'mat2 R = mat2(cos(vR), -sin(vR), sin(vR), cos(vR)); vec2 e = R * q; a = smoothstep(0.5, 0.4, length(e * vec2(1.0, 2.1)));'
        : cfg.shape === 3 ? 'a = pow(max(0.0, 1.0 - length(q) * 2.0), 2.2);'
        : 'a = smoothstep(0.5, 0.0, length(q));'}
        if (a < 0.01) discard; gl_FragColor = vec4(vec3(${cfg.color.map((v) => v.toFixed(2)).join(',')}) * ${add ? 'a * vA' : '1.0'}, a * vA); }` });
  const pts = new THREE.Points(geo, mat);
  pts.frustumCulled = false; pts.renderOrder = 19; pts.visible = false; pts.name = 'weather_' + name;
  return pts;
}

export function buildWeather(scene) {
  const sys = Object.fromEntries(Object.entries(P).map(([k, c], i) => [k, system(k, c, 5 + i)]));
  Object.values(sys).forEach((s) => scene.add(s));
  let cur = 'none';
  return {
    presets: Object.keys(P),
    set(name, origin) {
      cur = name || 'none';
      for (const [k, s] of Object.entries(sys)) { s.visible = k === cur; if (origin) s.material.uniforms.uOrigin.value.copy(origin); }
    },
    update(t) { if (sys[cur]) sys[cur].material.uniforms.uTime.value = t; },
    get current() { return cur; },
  };
}
