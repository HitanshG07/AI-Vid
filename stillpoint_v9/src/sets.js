// Shared set-building helpers + the hallway / bonfire builders used by the sets/ plugins.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { createGodRay } from './vfx.js';

export function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
export function cv(w, h, draw) { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); return c; }
export function tex(c, rep = [1, 1], srgb = true) {
  const t = new THREE.CanvasTexture(c); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...rep); return t;
}
export const std = (p) => new THREE.MeshStandardMaterial({ roughness: 0.75, ...p });
export function rbox(w, h, d, mat, r = 0.06, seg = 3) {
  const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, seg, r), mat); m.castShadow = true; m.receiveShadow = true; return m;
}
export function bx(w, h, d, mat) { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.castShadow = true; m.receiveShadow = true; return m; }

// ---------------------------------------------------------------- hallway (sunlit, warm, deep)
export function softSpot(w, h) {   // radial soft-edged pool alpha (0 at the border)
  return tex(cv(w, h, (g) => { const gr = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.55, 'rgba(255,255,255,0.55)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr; g.fillRect(0, 0, w, h); }), [1, 1]);
}
export function poster(title, bg, fg, sub) {
  return tex(cv(256, 340, (g, w, h) => { g.fillStyle = bg; g.fillRect(0, 0, w, h); g.fillStyle = 'rgba(255,255,255,0.18)';
    g.beginPath(); g.arc(w * 0.7, h * 0.3, 80, 0, 7); g.fill(); g.fillStyle = fg; g.font = '900 54px Segoe UI'; g.textAlign = 'center';
    g.fillText(title, w / 2, h * 0.62); g.font = '700 28px Segoe UI'; g.fillText(sub, w / 2, h * 0.78);
    g.strokeStyle = '#1b1b1b'; g.lineWidth = 10; g.strokeRect(0, 0, w, h); }));
}
export function buildHallway() {
  const root = new THREE.Group(); root.name = 'set_hallway';
  const r = rng(77);
  // polished warm tile floor: checker + grout; glossy clearcoat picks up the window pools
  const tiles = cv(512, 512, (g, w, h) => { const n = 8; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    g.fillStyle = (x + y) % 2 ? '#EFE6D6' : '#B8483E'; g.fillRect(x * w / n, y * h / n, w / n, h / n);
    g.fillStyle = 'rgba(40,20,10,0.25)'; g.fillRect(x * w / n, y * h / n, w / n, 3); g.fillRect(x * w / n, y * h / n, 3, h / n); } });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(44, 38), new THREE.MeshPhysicalMaterial({ map: tex(tiles, [6.6, 5.7]),
    roughness: 0.22, clearcoat: 0.35, clearcoatRoughness: 0.12, envMapIntensity: 0.8 }));
  floor.rotation.x = -Math.PI / 2; floor.position.set(0, 0, 9); floor.receiveShadow = true; root.add(floor);
  const paint = std({ color: '#F3E2C0', roughness: 0.9 }), wains = std({ color: '#2F5D8C', roughness: 0.6 });
  const back = bx(44, 10, 0.4, paint); back.position.set(0, 5, -4.2); root.add(back);
  const backLow = bx(44, 2.0, 0.45, wains); backLow.position.set(0, 1.0, -4.15); root.add(backLow);
  const trimMat = std({ color: '#5A3A22', roughness: 0.5 });
  const base = bx(44, 0.35, 0.55, trimMat); base.position.set(0, 0.17, -4.1); root.add(base);
  const rail = bx(44, 0.14, 0.55, trimMat); rail.position.set(0, 2.05, -4.1); root.add(rail);
  for (const sx of [-1, 1]) { const side = bx(0.4, 10, 38, paint); side.position.set(sx * 20, 5, 11); root.add(side); }
  const ceil = bx(44, 0.3, 38, std({ color: '#EDE6D8', roughness: 0.95 })); ceil.position.set(0, 10.15, 11); ceil.castShadow = false; root.add(ceil);
  for (let x = -18; x <= 18; x += 4.5) { const beam = bx(0.5, 0.6, 38, std({ color: '#C9B48E', roughness: 0.7 })); beam.position.set(x, 9.7, 11);
    beam.castShadow = false; root.add(beam); }
  const panelMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(2.6, 2.3, 1.8) });
  for (let x = -15.75; x <= 15.75; x += 9) { const pnl = bx(2.6, 0.08, 1.0, panelMat); pnl.position.set(x, 9.38, 1.0); pnl.castShadow = false; root.add(pnl); }
  // tall sunlit windows in the back wall (bright warm sky glass + mullions); each throws a soft shaft + a floor pool
  const winTex = tex(cv(128, 256, (g, w, h) => { const gr = g.createLinearGradient(0, 0, 0, h);
    gr.addColorStop(0, '#BFE6FF'); gr.addColorStop(0.6, '#FFF1CF'); gr.addColorStop(1, '#FFD89A'); g.fillStyle = gr; g.fillRect(0, 0, w, h); }));
  const winMat = new THREE.MeshBasicMaterial({ map: winTex, color: new THREE.Color(2.2, 2.1, 1.9) });
  const mull = std({ color: '#F7F1E4', roughness: 0.5 });
  const spot = softSpot(256, 256);
  for (const wx of [-2.6, 11.2]) {
    const win = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 6.2), winMat); win.position.set(wx, 5.6, -3.97); root.add(win);
    for (const [w, h, px, py] of [[3.0, 0.22, wx, 8.75], [3.0, 0.3, wx, 2.45], [0.22, 6.4, wx - 1.4, 5.6], [0.22, 6.4, wx + 1.4, 5.6],
      [0.12, 6.2, wx, 5.6], [2.6, 0.12, wx, 5.6]]) { const f = bx(w, h, 0.25, mull); f.position.set(px, py, -3.88); f.castShadow = false; root.add(f); }
    const pool = new THREE.Mesh(new THREE.PlaneGeometry(5.0, 7.5), new THREE.MeshBasicMaterial({ map: spot, color: new THREE.Color(1.5, 1.0, 0.45),
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    pool.rotation.set(-Math.PI / 2, 0, 0.35); pool.position.set(wx + 1.6, 0.03, 0.6); pool.renderOrder = 2; root.add(pool);
    const shaft = createGodRay([wx, 7.8, -3.6], [wx + 1.6, 0.2, 0.9], 1.4, 2.6, new THREE.Color(1.0, 0.82, 0.55), 0.5, 2.4);
    root.add(shaft);
  }
  // lockers: deep cobalt / teal / warm mustard, recessed dark louvers, metal handles
  const cols = ['#1E4FB0', '#127F86', '#D99A1C'];
  const louver = tex(cv(64, 256, (g, w, h) => { g.fillStyle = '#fff'; g.fillRect(0, 0, w, h);
    for (let y = 14; y < 64; y += 7) { g.fillStyle = '#111'; g.fillRect(9, y, 46, 4); g.fillStyle = 'rgba(255,255,255,0.6)'; g.fillRect(9, y + 4, 46, 1); }
    for (let y = 200; y < 236; y += 7) { g.fillStyle = '#111'; g.fillRect(9, y, 46, 4); }
    g.strokeStyle = 'rgba(0,0,0,0.45)'; g.lineWidth = 4; g.strokeRect(2, 2, w - 4, h - 4); }));
  const handle = std({ color: '#D7DCE2', metalness: 0.65, roughness: 0.28 });
  [[-17.4, 7], [0.4, 6], [14.2, 4]].forEach(([x0, n], ri) => { for (let i = 0; i < n; i++) {
    const x = x0 + i * 1.22, m = std({ color: cols[(i + ri) % 3], roughness: 0.4, metalness: 0.3, map: louver });
    const l = rbox(1.16, 6.4, 0.8, m, 0.04); l.position.set(x, 3.2, -3.6); root.add(l);
    const hd = bx(0.08, 0.55, 0.08, handle); hd.position.set(x + 0.38, 3.3, -3.17); root.add(hd);
  } });
  // classroom door + glass + brass knob
  const door = rbox(2.4, 6.8, 0.3, std({ color: '#7A4A26', roughness: 0.5 }), 0.05); door.position.set(-6.6, 3.4, -3.95); root.add(door);
  const dw = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 1.6), new THREE.MeshBasicMaterial({ map: winTex, color: new THREE.Color(1.4, 1.35, 1.2) }));
  dw.position.set(-6.6, 4.8, -3.79); root.add(dw);
  const knob = new THREE.Mesh(new THREE.SphereGeometry(0.12, 16, 12), std({ color: '#E8C35A', metalness: 0.8, roughness: 0.25 }));
  knob.position.set(-5.7, 3.2, -3.75); root.add(knob);
  // vivid framed posters above the lockers
  [['DANCE!', '#FF4F6D', '#FFF', 'FRI 7PM', -14.0], ['MATH', '#3D7BFF', '#FFF', 'CLUB', 3.4], ['BAKE', '#2FBF71', '#FFF', 'SALE', 6.4],
    ['VOTE', '#FFC93C', '#1b1b1b', 'FOR ELI', 16.0], ['ART', '#A55BFF', '#FFF', 'SHOW', -10.2]].forEach(([t, bg, fg, sub, px]) => {
    const pm = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 2.25), std({ map: poster(t, bg, fg, sub), roughness: 0.7 }));
    pm.position.set(px, 7.9, -3.98); pm.rotation.z = (r() - 0.5) * 0.06; root.add(pm);
  });
  // warm ceiling key pools (no shadows: the mood key owns the single shadow map)
  [-9, 0, 9].forEach((x) => { const sl = new THREE.SpotLight(0xffd9a0, 40, 16, 0.75, 0.6, 1.5); sl.position.set(x, 9.3, 1.5);
    sl.target.position.set(x, 0, 1.5); root.add(sl, sl.target); });
  return { name: 'hallway', root, shadowBox: { l: -14, r: 14, t: 9, b: -9, center: [0, 0, 0] }, colliders: [], update() {} };
}


// one ruffled pine tier: drooping cone, wavy hem, dark needles with value variation, snow dusting only where the
// surface faces up near the tier top (noise-broken) -> reads as fresh powder, never as white rings
export function pineTierGeos() {
  const dark = new THREE.Color('#123B27'), mid = new THREE.Color('#1D5A38'), snow = new THREE.Color('#EEF4FF'), c = new THREE.Color();
  const h3 = (x, y, z) => { const v = Math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453; return v - Math.floor(v); };
  return [0, 1, 2, 3].map((j) => {
    const rad = 2.5 - j * 0.55, h = 2.2 - j * 0.2, g = new THREE.ConeGeometry(rad, h, 36, 8, true), p = g.attributes.position;
    const col = new Float32Array(p.count * 3);
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i), z = p.getZ(i), a = Math.atan2(z, x), u = (y + h / 2) / h;   // u: 0 hem .. 1 tip
      const sag = (1 - u) * (1 - u), k = 1 + 0.16 * Math.sin(a * 9 + j) * sag + 0.05 * Math.sin(a * 23) * sag;
      p.setX(i, x * k); p.setZ(i, z * k); p.setY(i, y - 0.22 * sag * (0.5 + 0.5 * Math.sin(a * 9 + 1.5 + j)));
      const n = h3(Math.round(a * 40), j, Math.round(u * 8));
      c.copy(dark).lerp(mid, 0.3 + 0.5 * n * u);
      const dust = Math.max(0, Math.min(1, (u - 0.45) / 0.35)) * (n > 0.45 ? 0.75 : 0.15) * (0.6 + 0.4 * Math.sin(a * 5 + j * 2));
      c.lerp(snow, Math.max(0, dust));
      col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
    }
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.computeVertexNormals();
    return { geo: g, y: 2.0 + j * 1.35, h };
  });
}

// ---------------------------------------------------------------- bonfire clearing
export function flameTex() {
  return tex(cv(128, 256, (g, w, h) => {
    const img = g.createImageData(w, h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const u = (x - 64) / 64, v = (y - 160) / 120, r = Math.sqrt((u / (0.5 + 0.5 * Math.min(1, y / 220))) ** 2 + v * v);
      const a = r >= 0.72 ? 0 : Math.pow(1 - r / 0.72, 1.5), i = (y * w + x) * 4;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = 255; img.data[i + 3] = a * 255;
    }
    g.putImageData(img, 0, 0);
  }));
}

export function buildBonfire() {
  const root = new THREE.Group(); root.name = 'set_bonfire';
  const r = rng(99);
  const snowRough = cv(256, 256, (g, w, h) => { g.fillStyle = '#9a9a9a'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 2500; i++) { const v = r() > 0.97 ? 20 : 130 + r() * 60; g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(r() * w, r() * h, 2, 2); } });
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(120, 120, 60, 60), new THREE.MeshPhysicalMaterial({ color: '#EEF3FF',
    roughness: 0.75, roughnessMap: tex(snowRough, [16, 16], false), clearcoat: 0.25, clearcoatRoughness: 0.4 }));   // sparkle
  const gp = ground.geometry.attributes.position;
  for (let i = 0; i < gp.count; i++) gp.setZ(i, 0.18 * Math.sin(gp.getX(i) * 0.3) * Math.cos(gp.getY(i) * 0.25));    // drifts
  ground.geometry.computeVertexNormals();
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; root.add(ground);
  // stone ring + logs
  const stoneMat = std({ color: '#7D7F86', roughness: 0.9 }), logMat = std({ color: '#6B4426', roughness: 0.85 });
  const FIRE = new THREE.Vector3(0, 0.3, -2.0);
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2, s = new THREE.Mesh(new THREE.DodecahedronGeometry(0.42 + r() * 0.12, 0), stoneMat);
    s.position.set(FIRE.x + Math.cos(a) * 1.5, 0.3, FIRE.z + Math.sin(a) * 1.5); s.rotation.set(r(), r(), r()); s.castShadow = s.receiveShadow = true; root.add(s);
  }
  // charred stacked logs (black char + glowing ember cracks) on a glowing ember bed
  const charTex = tex(cv(128, 128, (g, w, h) => { g.fillStyle = '#1a120d'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 40; i++) { g.strokeStyle = `rgba(255,${90 + r() * 80},20,${0.5 + r() * 0.5})`; g.lineWidth = 1 + r() * 2;
      g.beginPath(); const x = r() * w, y = r() * h; g.moveTo(x, y); g.lineTo(x + (r() - 0.5) * 30, y + (r() - 0.5) * 12); g.stroke(); } }));
  const charMat = new THREE.MeshStandardMaterial({ color: '#2a1d16', roughness: 0.95, emissiveMap: charTex, emissive: new THREE.Color(1.6, 0.6, 0.15) });
  for (let i = 0; i < 6; i++) {
    const l = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.2, 2.1, 10), charMat);
    l.rotation.set(Math.PI / 2 - 0.62, 0, (i / 6) * Math.PI * 2); l.position.set(FIRE.x, 0.62, FIRE.z); l.castShadow = true; root.add(l);
  }
  const bedTex = tex(cv(128, 128, (g, w, h) => { const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, 'rgba(255,200,90,1)'); gr.addColorStop(0.5, 'rgba(255,90,20,0.9)'); gr.addColorStop(1, 'rgba(60,10,0,0)');
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 90; i++) { g.fillStyle = `rgba(30,10,5,${r() * 0.7})`; g.fillRect(20 + r() * 88, 20 + r() * 88, 4, 4); } }));
  const bed = new THREE.Mesh(new THREE.CircleGeometry(1.25, 32), new THREE.MeshBasicMaterial({ map: bedTex, color: new THREE.Color(2.2, 1.4, 0.8),
    transparent: true, depthWrite: false }));
  bed.rotation.x = -Math.PI / 2; bed.position.set(FIRE.x, 0.33, FIRE.z); root.add(bed);
  // log benches, snowy pines
  const benches = [];
  for (const [x, z, ry] of [[-5.2, -2.6, 0.5], [5.2, -2.6, -0.5]]) {
    const b = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 3.2, 14), logMat); b.rotation.set(0, ry, Math.PI / 2);
    b.position.set(x, 0.65, z); b.castShadow = b.receiveShadow = true; root.add(b); benches.push(b);
  }
  // organic pines: ruffled dark tiers, snow ONLY as a soft dusting on upward-facing tier tops (vertex colour), no stripes
  const pineMat = std({ vertexColors: true, roughness: 0.85 });
  const trunkGeo = new THREE.CylinderGeometry(0.24, 0.34, 1.8, 10);
  const tiers = pineTierGeos();
  [[-11, -10], [-7, -14], [8, -12], [12, -8], [-14, -4], [15, -15], [0, -18], [-4, -20], [5, -21], [-18, -13], [19, -6]].forEach(([x, z]) => {
    const g = new THREE.Group(), s = 0.9 + r() * 0.6;
    const trunk = new THREE.Mesh(trunkGeo, logMat); trunk.position.y = 0.9; g.add(trunk);
    tiers.forEach((t) => { const c = new THREE.Mesh(t.geo, pineMat); c.position.y = t.y; c.rotation.y = r() * 6; g.add(c); });
    g.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    g.position.set(x, 0, z); g.scale.setScalar(s * 1.3); root.add(g);
  });
  // twilight sky: indigo zenith #0A1128 -> cobalt #1D2F5E -> magenta dusk #6B3A5C -> amber horizon #C96A42 + twinkling stars
  const stars = new THREE.Mesh(new THREE.SphereGeometry(300, 48, 24), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false,
    uniforms: { uTime: { value: 0 } },
    vertexShader: 'varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `uniform float uTime; varying vec3 vP;
      float h(vec3 p){ return fract(sin(dot(floor(p), vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
      void main(){ float y = max(vP.y, 0.0);
        vec3 amber = vec3(0.79, 0.42, 0.26), mag = vec3(0.42, 0.23, 0.36), cob = vec3(0.11, 0.18, 0.37), zen = vec3(0.04, 0.067, 0.157);
        vec3 col = mix(amber, mag, smoothstep(0.0, 0.10, y));
        col = mix(col, cob, smoothstep(0.08, 0.32, y));
        col = mix(col, zen, smoothstep(0.30, 0.75, y));
        vec3 q = vP * 380.0; float s = h(q), s2 = h(q + 7.0);
        float tw = 0.6 + 0.4 * sin(uTime * (2.0 + s2 * 4.0) + s2 * 40.0);
        float star = step(0.9972, s) * smoothstep(0.12, 0.45, y) * (0.8 + 2.4 * s2) * tw;
        gl_FragColor = vec4(col * 0.85 + vec3(0.9, 0.95, 1.0) * star, 1.0); }` }));
  stars.renderOrder = -1;                                   // global night sky (added at scene level by buildSets)
  // fire: layered additive flame sprites + rising embers
  const fTex = flameTex();
  const flames = [];
  const layers = [[new THREE.Color(5.0, 1.6, 0.25), 1.6, 2.6, 7], [new THREE.Color(6.0, 3.0, 0.6), 1.0, 1.8, 6], [new THREE.Color(7.0, 5.5, 2.5), 0.55, 1.0, 4]];
  layers.forEach(([col, w, h, n], li) => { for (let i = 0; i < n; i++) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: fTex, color: col, blending: THREE.AdditiveBlending, transparent: true,
      depthWrite: false, toneMapped: false }));
    s.renderOrder = 16; root.add(s); flames.push({ s, w, h, li, ph: r() * 6.28, dx: (r() - 0.5) * 0.8, dz: (r() - 0.5) * 0.6 });
  } });
  const emberGeo = new THREE.BufferGeometry(), N = 90, seeds = new Float32Array(N * 4);
  for (let i = 0; i < N; i++) { seeds[i * 4] = (r() - 0.5) * 1.6; seeds[i * 4 + 1] = r(); seeds[i * 4 + 2] = (r() - 0.5) * 1.6; seeds[i * 4 + 3] = 0.5 + r(); }
  emberGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(N * 3), 3));
  emberGeo.setAttribute('seed', new THREE.BufferAttribute(seeds, 4));
  const embers = new THREE.Points(emberGeo, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uOrigin: { value: FIRE } },
    vertexShader: `attribute vec4 seed; uniform float uTime; uniform vec3 uOrigin; varying float vA;
      void main(){ float u = fract(seed.y + uTime * 0.35 * seed.w);
        vec3 p = uOrigin + vec3(seed.x * (1.0 + u * 1.5) + 0.3 * sin(uTime * 2.0 + seed.y * 20.0), 0.6 + u * 7.0, seed.z * (1.0 + u));
        vA = sin(3.14159 * u); vec4 mv = modelViewMatrix * vec4(p, 1.0); gl_PointSize = 120.0 / -mv.z; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `varying float vA; void main(){ float d = length(gl_PointCoord - 0.5); if (d > 0.36) discard;
      float a = (1.0 - d / 0.36) * vA; gl_FragColor = vec4(vec3(5.0, 2.2, 0.4) * a, a); }` }));
  embers.frustumCulled = false; root.add(embers);
  const update = (t) => {
    flames.forEach((f, i) => {
      const fl = 0.85 + 0.15 * Math.sin(t * (9 + f.li * 4) + f.ph) + 0.08 * Math.sin(t * 23 + i);
      f.s.position.set(FIRE.x + f.dx * (1 - f.li * 0.3) + 0.06 * Math.sin(t * 7 + f.ph), FIRE.y + 0.4 + f.h * 0.45 * fl, FIRE.z + f.dz);
      f.s.scale.set(f.w * fl, f.h * fl, 1);
    });
    embers.material.uniforms.uTime.value = t;
    stars.material.uniforms.uTime.value = t;
  };
  return { name: 'bonfire', root, nightSky: stars, firePos: FIRE.clone().add(new THREE.Vector3(0, 1.6, 0)), colliders: benches,
    shadowBox: { l: -12, r: 12, t: 10, b: -10, center: [0, 0, -2] }, update };
}

