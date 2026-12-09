// Custom GLSL cinema VFX + crisp canvas UI. renderOrder: glass 5, faces 10/11, aura 15, god ray 18, hearts/window 20.
import * as THREE from 'three';
import { spGround } from './glb.js';

const AURA_VS = `varying vec3 vN; varying vec3 vV; varying vec3 vW;
void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz);
  vW = (modelMatrix * vec4(position, 1.0)).xyz; gl_Position = projectionMatrix * mv; }`;
// saturated HDR orange-gold core -> warm amber at the grazing edge, so AgX's roll-off lands on GOLD, not cream.
// Interior is exactly 0 once the surface faces the camera (dot > 0.55): shirt + face stay crisp inside.
const AURA_FS = `uniform vec3 uCore; uniform vec3 uEdge; uniform float uIntensity; uniform float uTime;
varying vec3 vN; varying vec3 vV; varying vec3 vW;
void main(){ float facing = clamp(abs(dot(normalize(vN), normalize(vV))), 0.0, 1.0);   // >1 -> pow(<0) = NaN
  float rim = pow(1.0 - facing, 2.4) * (1.0 - smoothstep(0.42, 0.55, facing));
  float ripple = 0.75 + 0.25 * sin(vW.y * 10.0 - uTime * 8.0);
  vec3 col = mix(uCore, uEdge, smoothstep(0.55, 0.95, 1.0 - facing));
  float a = rim * ripple * uIntensity;
  gl_FragColor = vec4(col * a, a); }`;

function flameTexture() {
  // soft vertical teardrop flame (white core -> transparent edge); tinted HDR gold by the sprite colour
  const cv = document.createElement('canvas'); cv.width = 128; cv.height = 256;
  const g = cv.getContext('2d');
  // radial alpha reaches 0 by r = 0.72 of the quad half-size: no visible disc/quad edge ever
  const img = g.createImageData(128, 256);
  for (let y = 0; y < 256; y++) for (let x = 0; x < 128; x++) {
    const u = (x - 64) / 64, v = (y - 150) / 128;                      // teardrop: narrower toward the top
    const r = Math.sqrt((u / (0.55 + 0.45 * Math.min(1, Math.max(0, (y - 20) / 200)))) ** 2 + v * v);
    const a = r >= 0.72 ? 0 : Math.pow(1 - r / 0.72, 1.6);
    const i = (y * 128 + x) * 4; img.data[i] = img.data[i + 1] = img.data[i + 2] = 255; img.data[i + 3] = a * 255;
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}

function sparkTexture() {
  const cv = document.createElement('canvas'); cv.width = cv.height = 64;
  const g = cv.getContext('2d'); const gr = g.createRadialGradient(32, 32, 0, 32, 32, 23);   // 0 by r = 0.72
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.3, 'rgba(255,255,255,0.6)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}

const RIB_VS = `uniform float uTime; varying vec2 vUv; varying vec3 vW;
void main(){ vUv = uv; vec3 p = position;
  float w = sin(p.y * 1.6 - uTime * 4.0 + uv.x * 3.0) * 0.12 * uv.y;          // ribbons sway more toward the top
  p.x += w * cos(p.y); p.z += w * sin(p.y);
  vec4 wp = modelMatrix * vec4(p, 1.0); vW = wp.xyz; gl_Position = projectionMatrix * viewMatrix * wp; }`;
// curved rising energy ribbons: soft across the width (0 at both edges), fade at both ends, flowing bright streaks.
// Fragments BETWEEN the camera and the body are faded out => the face + shirt stay crisp, aura wraps sides + back.
const RIB_FS = `uniform float uTime; uniform float uK; uniform vec3 uCenter; uniform vec3 uCore; uniform vec3 uEdge;
varying vec2 vUv; varying vec3 vW;
void main(){ float across = pow(sin(3.14159 * clamp(vUv.x, 0.0, 1.0)), 1.6);
  float along = smoothstep(0.0, 0.18, vUv.y) * (1.0 - smoothstep(0.55, 1.0, vUv.y));
  float flow = 0.55 + 0.45 * sin(vUv.y * 14.0 - uTime * 7.0 + vUv.x * 2.0);
  vec2 toF = normalize(vW.xz - uCenter.xz + 1e-4), toC = normalize(cameraPosition.xz - uCenter.xz + 1e-4);
  float front = dot(toF, toC);
  float keep = 1.0 - smoothstep(0.32, 0.68, front);          // ribbons frame silhouette + shoulders, keep torso crisp
  float a = across * along * flow * keep * uK;
  vec3 col = mix(uEdge, uCore, across * flow);
  gl_FragColor = vec4(col * a, a); }`;

export function createAuraGlow(rig, nRibbons = 16, nSparks = 44) {
  // full 360 anime aura: (1) faint Fresnel rim on the body (clean interior), (2) curved golden-amber ribbons rising all
  // around the silhouette (never in front of the face), (3) gold spark motes, (4) warm under-glow light on clothes/hair.
  const mat = new THREE.ShaderMaterial({ vertexShader: AURA_VS, fragmentShader: AURA_FS, transparent: true,
    depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uCore: { value: new THREE.Vector3(5.0, 2.0, 0.06) }, uEdge: { value: new THREE.Vector3(2.6, 0.9, 0.02) },
      uIntensity: { value: 0 }, uTime: { value: 0 } } });
  const shells = rig.userData.bodyMeshes.map((m) => {
    const s = new THREE.Mesh(m.geometry, mat); s.scale.setScalar(1.03); s.renderOrder = 15; m.add(s); return s;
  });
  const group = new THREE.Group(); rig.add(group);
  const ribMat = new THREE.ShaderMaterial({ vertexShader: RIB_VS, fragmentShader: RIB_FS, transparent: true, depthWrite: false,
    side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uK: { value: 0 }, uCenter: { value: new THREE.Vector3() },
      uCore: { value: new THREE.Vector3(6.4, 2.7, 0.12) }, uEdge: { value: new THREE.Vector3(3.6, 1.05, 0.02) } } });   // warmer orange-gold
  const rnd = (k) => { const x = Math.sin(k * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  const ribbons = Array.from({ length: nRibbons }, (_, i) => {
    const a0 = (i / nRibbons) * Math.PI * 2 + rnd(i) * 0.3, rad = 1.75 + rnd(i + 3) * 0.70, h = 5.2 + rnd(i + 5) * 1.4;
    const geo = new THREE.CylinderGeometry(rad * 0.78, rad, h, 8, 18, true, a0, 0.9 + rnd(i + 7) * 0.45);
    const m = new THREE.Mesh(geo, ribMat); m.position.y = h / 2 + 0.65; m.renderOrder = 16; group.add(m);
    return { m, spin: (rnd(i + 9) - 0.5) * 0.7 };
  });
  const sparkTex = sparkTexture();
  const sparks = Array.from({ length: nSparks }, (_, i) => {
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: sparkTex, color: new THREE.Color(6.0, 3.4, 0.4),
      blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, toneMapped: false }));
    sp.renderOrder = 17; group.add(sp);
    return { sp, ang: (i / nSparks) * Math.PI * 2 + rnd(i) * 0.4, rad: 1.35 + rnd(i + 37) * 0.85, phase: rnd(i + 41), speed: 0.35 + rnd(i + 43) * 0.4 };
  });
  const glow = new THREE.PointLight(0xffae2b, 0, 10, 1.5); glow.position.set(0, 3.6, -1.2); group.add(glow);   // warm rim backlight behind shoulders (no chest hotspot)
  const ringTex = (() => {
    const cv = document.createElement('canvas'); cv.width = cv.height = 256; const g = cv.getContext('2d');
    const gr = g.createRadialGradient(128, 128, 36, 128, 128, 124);
    gr.addColorStop(0, 'rgba(255,200,70,0.12)'); gr.addColorStop(0.58, 'rgba(255,175,45,0.85)');
    gr.addColorStop(0.82, 'rgba(255,140,20,0.35)'); gr.addColorStop(1, 'rgba(255,140,20,0)');
    g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
    const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
  })();
  const groundRing = new THREE.Mesh(new THREE.PlaneGeometry(4.4, 4.4), new THREE.MeshBasicMaterial({ map: ringTex,
    color: new THREE.Color(1.4, 0.85, 0.15), blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, toneMapped: false }));
  groundRing.rotation.x = -Math.PI / 2; groundRing.position.y = 0.04; groundRing.renderOrder = 14; group.add(groundRing);
  const center = new THREE.Vector3(), camLocal = new THREE.Vector3();
  const set = (k, t = 0, camera = null) => {
    mat.uniforms.uIntensity.value = 0.65 * k; mat.uniforms.uTime.value = t;
    const on = k > 0.001;
    shells.forEach((s) => (s.visible = on)); group.visible = on;
    if (!on) return;
    rig.getWorldPosition(center);
    ribMat.uniforms.uTime.value = t; ribMat.uniforms.uK.value = Math.min(1.4, k) * 1.18;
    ribMat.uniforms.uCenter.value.copy(center);
    ribbons.forEach((r) => { r.m.rotation.y = t * r.spin; r.m.scale.set(1, 0.75 + 0.25 * Math.min(1, k), 1); });
    let camA = null;                                           // sparks never pass in front of the face
    if (camera) { camLocal.copy(camera.position); rig.worldToLocal(camLocal); camA = Math.atan2(camLocal.x, camLocal.z); }
    sparks.forEach((s) => {
      const u = (s.phase + t * s.speed) % 1, a = s.ang + u * 1.2;
      let d = camA === null ? Math.PI : Math.abs(Math.atan2(Math.sin(a - camA), Math.cos(a - camA)));
      const fade = Math.sin(Math.PI * u) * (d < 0.8 ? 0 : 1);
      s.sp.position.set(Math.sin(a) * s.rad, 1.3 + u * 4.8, Math.cos(a) * s.rad);
      s.sp.scale.setScalar(0.22 * fade * Math.min(1, k) + 0.001);
      s.sp.material.opacity = fade * Math.min(1, k);
    });
    glow.intensity = 9.5 * Math.min(1, k);
    groundRing.material.opacity = 0.36 * Math.min(1, k);
    const rs = 0.88 + 0.14 * Math.sin(t * 3.5);
    groundRing.scale.set(rs, rs, 1);
  };
  return { mat, shells, group, set };
}

const RAY_VS = `varying vec2 vUv; varying vec3 vN; varying vec3 vV;
void main(){ vUv = uv; vec4 mv = modelViewMatrix * vec4(position, 1.0); vN = normalize(normalMatrix * normal);
  vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`;
const RAY_FS = `uniform vec3 uColor; uniform float uStrength; uniform float uEdge; varying vec2 vUv; varying vec3 vN; varying vec3 vV;
void main(){ float v = vUv.y;
  float vertical = smoothstep(0.0, 0.28, v) * (1.0 - smoothstep(0.62, 1.0, v));   // 0 at BOTH ends (edge0<edge1: reversed smoothstep is undefined on D3D)
  float facing = pow(clamp(abs(dot(normalize(vN), normalize(vV))), 0.0, 1.0), uEdge);         // edges fade: no hard cylinder outline
  float a = vertical * facing * uStrength;
  gl_FragColor = vec4(uColor * a, a); }`;

export function createGodRayDual(start, end) {
  // narrow bright inner shaft + wide soft outer haze, warm sunlight (1.0, 0.93, 0.72)
  const g = new THREE.Group();
  g.add(createGodRay(start, end, 0.45, 1.3, new THREE.Color(1.0, 0.93, 0.72), 1.5, 2.2));
  g.add(createGodRay(start, end, 1.2, 3.6, new THREE.Color(1.0, 0.93, 0.72), 0.7, 4.0));   // softer outer haze: no arc
  return g;
}

export function createGodRay(start, end, radiusTop = 0.7, radiusBot = 2.4, color = '#FFE8A3', strength = 0.55, edge = 2.2) {
  const s = new THREE.Vector3(...start), e = new THREE.Vector3(...end);
  const len = s.distanceTo(e);
  const geo = new THREE.CylinderGeometry(radiusTop, radiusBot, len, 64, 1, true);
  const c = color instanceof THREE.Color ? color : new THREE.Color(color);
  const mat = new THREE.ShaderMaterial({ vertexShader: RAY_VS, fragmentShader: RAY_FS, transparent: true, depthWrite: false,
    side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: new THREE.Vector3(c.r, c.g, c.b).multiplyScalar(1.3) }, uStrength: { value: strength },
      uEdge: { value: edge } } });
  const m = new THREE.Mesh(geo, mat);
  m.position.copy(s).add(e).multiplyScalar(0.5);
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), s.clone().sub(e).normalize());   // top radius at `start`
  m.renderOrder = 18;
  return m;
}

function canvasTexture(w, h, draw) {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  draw(cv.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 16;
  return t;
}

export function createStatusWindow(title, lines) {
  const tex = canvasTexture(1400, 820, (g, w, h) => {
    const r = 56;
    g.beginPath(); g.roundRect(14, 14, w - 28, h - 28, r);
    const grad = g.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, 'rgba(40,140,215,0.82)'); grad.addColorStop(1, 'rgba(18,70,140,0.82)');
    g.fillStyle = grad; g.fill();
    g.lineWidth = 12; g.strokeStyle = '#BFF4FF'; g.stroke();
    g.fillStyle = 'rgba(255,255,255,0.18)'; g.fillRect(60, 210, w - 120, 6);
    g.fillStyle = '#FFFFFF'; g.font = '800 120px "Segoe UI", system-ui, sans-serif'; g.textBaseline = 'middle';
    g.fillText(title.toUpperCase(), 72, 128);
    g.font = '600 82px "Segoe UI", system-ui, sans-serif'; g.fillStyle = '#E8FBFF';
    lines.forEach((l, i) => g.fillText(l, 80, 330 + i * 130));
  });
  const grp = new THREE.Group();
  const panel = new THREE.Mesh(new THREE.PlaneGeometry(2.8, 1.64),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, toneMapped: false }));
  panel.renderOrder = 20;
  grp.add(panel);
  const glow = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.75, 2.6, 3.2), toneMapped: false });   // HDR rim -> bloom
  for (const y of [-0.84, 0.84]) {
    const bar = new THREE.Mesh(new THREE.BoxGeometry(2.7, 0.035, 0.02), glow);
    bar.position.y = y; bar.renderOrder = 21; grp.add(bar);
  }
  return grp;
}

export function createFloatingHearts(n = 3) {
  const tex = canvasTexture(256, 256, (g, w, h) => {
    const heart = () => {
      g.beginPath(); g.moveTo(128, 214);
      g.bezierCurveTo(20, 140, 18, 60, 74, 46); g.bezierCurveTo(104, 40, 122, 58, 128, 78);
      g.bezierCurveTo(134, 58, 152, 40, 182, 46); g.bezierCurveTo(238, 60, 236, 140, 128, 214); g.closePath();
    };
    heart(); g.lineWidth = 18; g.strokeStyle = '#3A0A1E'; g.stroke();
    heart(); g.fillStyle = '#FF4F8B'; g.fill();
    g.beginPath(); g.ellipse(84, 88, 18, 12, -0.6, 0, Math.PI * 2); g.fillStyle = '#FFD0E2'; g.fill();
  });
  return Array.from({ length: n }, () => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, depthTest: true,
      toneMapped: false }));
    s.renderOrder = 25;
    s.visible = false;
    return s;
  });
}

export function createHeartOrb() {
  const shape = new THREE.Shape();
  shape.moveTo(0, -0.78);
  shape.bezierCurveTo(-0.98, -0.05, -0.88, 0.72, -0.35, 0.72);
  shape.bezierCurveTo(-0.10, 0.72, 0, 0.45, 0, 0.36);
  shape.bezierCurveTo(0, 0.45, 0.10, 0.72, 0.35, 0.72);
  shape.bezierCurveTo(0.88, 0.72, 0.98, -0.05, 0, -0.78);
  const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.32, bevelEnabled: true, bevelThickness: 0.12, bevelSize: 0.10, bevelSegments: 4 });
  geo.center();
  const heartMat = new THREE.MeshStandardMaterial({ color: '#FF2A6D', emissive: new THREE.Color(0.75, 0.06, 0.20),
    roughness: 0.25, metalness: 0.15, toneMapped: false });
  const heart = new THREE.Mesh(geo, heartMat); heart.renderOrder = 28;

  const haloTex = sparkTexture();
  const group = new THREE.Group(); group.visible = false;
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex, color: new THREE.Color(1.8, 1.05, 0.18),
    blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, depthTest: false, toneMapped: false }));
  halo.renderOrder = 25;
  const trail = Array.from({ length: 10 }, () => {
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: haloTex, color: new THREE.Color(2.4, 1.4, 0.25),
      blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, depthTest: false, toneMapped: false }));
    sp.renderOrder = 26; group.add(sp); return sp;
  });
  group.add(halo, heart);
  const tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3();
  const set = (on, fromPos, toPos, u) => {
    group.visible = !!on;
    if (!on) return;
    const cl = Math.min(1, Math.max(0, u)), s = Math.sin(Math.PI * cl);
    group.position.lerpVectors(fromPos, toPos, cl);
    group.position.y += 0.55 * s;
    const sc = 0.48 + 0.14 * s;
    heart.scale.setScalar(sc);
    heart.rotation.y = Math.sin(cl * Math.PI * 2) * 0.26;
    halo.scale.setScalar(sc * 2.8);
    halo.material.opacity = 0.38 * s + 0.12;
    trail.forEach((sp, i) => {
      const tu = Math.max(0, cl - (i + 1) * 0.045), ts = Math.sin(Math.PI * tu);
      tmpA.lerpVectors(fromPos, toPos, tu); tmpA.y += 0.55 * ts;
      tmpB.copy(tmpA).sub(group.position);
      sp.position.set(tmpB.x + Math.sin(i * 2.1 + cl * 9) * 0.15, tmpB.y + Math.cos(i * 1.7 + cl * 7) * 0.14, tmpB.z);
      const tsc = 0.22 * (1 - i / 10) * (0.4 + 0.6 * s);
      sp.scale.setScalar(tsc); sp.material.opacity = (1 - i / 10) * 0.65;
    });
  };
  const dispose = () => {
    geo.dispose(); heartMat.dispose(); haloTex.dispose();
    halo.material.dispose(); trail.forEach((sp) => sp.material.dispose());
    group.removeFromParent();
  };
  return { group, set, dispose };
}

// ---------------------------------------------------------------- STILLPOINT: held props + chime ring
// Held prop: a solid assembly that drops (cubicIn gravity) and locks dead-still at hold_at with a crisp amber
// EdgesGeometry wireframe rim. Everything it allocates hangs under `group`, so the engine's owned-resource disposal
// (traverse -> geometry/material dispose) frees it all on unmount.
// industrial 400-lb harbor crate: recessed timber slats in a dark steel frame, hazard corner stencils.
// userData.holdFx = the Hold look (thin amber edge-lines + corner ticks + ember motes + ring + driven Still-Pin), shown by setRim.
function crate400(mat) {
  const glb = spGround('cargo_crate_400lb', 2.6);                 // custom PBR crate, normalised by Y height (rope handles stick out in X)
  const g = new THREE.Group(), W = glb ? 2.7 : 3, H = glb ? 2.6 : 2.4, D = glb ? 2.7 : 3;
  const c = document.createElement('canvas'); c.width = c.height = 256; const x = c.getContext('2d');
  x.fillStyle = '#8A6239'; x.fillRect(0, 0, 256, 256);
  for (let y = 0; y < 256; y += 32) { x.fillStyle = y % 64 ? '#7A5530' : '#94693D'; x.fillRect(0, y, 256, 30); x.fillStyle = 'rgba(0,0,0,0.45)'; x.fillRect(0, y + 30, 256, 2);
    for (let k = 0; k < 14; k++) { x.fillStyle = 'rgba(40,25,12,0.18)'; x.fillRect((k * 53 + y * 7) % 256, y + 4 + (k % 5) * 5, 40, 1); } }
  x.fillStyle = '#E2A21E'; for (const [cx, cy, sx, sy] of [[0, 0, 1, 1], [256, 0, -1, 1], [0, 256, 1, -1], [256, 256, -1, -1]]) {   // hazard corners
    x.save(); x.beginPath(); x.moveTo(cx, cy); x.lineTo(cx + sx * 64, cy); x.lineTo(cx, cy + sy * 64); x.closePath(); x.clip();
    for (let i = -80; i < 80; i += 16) { x.fillStyle = (i / 16) % 2 ? '#C8221B' : '#E2A21E'; x.fillRect(cx + i, cy - 80, 8, 160); } x.restore(); }
  x.fillStyle = 'rgba(20,20,20,0.75)'; x.font = '900 30px Segoe UI'; x.textAlign = 'center'; x.fillText('400 LB', 128, 140);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  if (glb) { g.add(glb); t.dispose(); }
  else { const core = new THREE.Mesh(new THREE.BoxGeometry(W - 0.2, H - 0.2, D - 0.2), mat({ map: t, roughness: 0.85 })); core.position.y = H / 2; g.add(core); }
  const steel = mat({ color: '#2C3036', roughness: 0.45, metalness: 0.7 });
  const edges = (w, h, d, t2, m, y0) => {                         // 12 edge bars of a box
    const out = [];
    for (const sy of [-1, 1]) for (const sz of [-1, 1]) { const b = new THREE.Mesh(new THREE.BoxGeometry(w, t2, t2), m); b.position.set(0, y0 + sy * h / 2, sz * d / 2); out.push(b); }
    for (const sy of [-1, 1]) for (const sx of [-1, 1]) { const b = new THREE.Mesh(new THREE.BoxGeometry(t2, t2, d), m); b.position.set(sx * w / 2, y0 + sy * h / 2, 0); out.push(b); }
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) { const b = new THREE.Mesh(new THREE.BoxGeometry(t2, h, t2), m); b.position.set(sx * w / 2, y0, sz * d / 2); out.push(b); }
    return out;
  };
  if (!glb) edges(W - 0.1, H - 0.1, D - 0.1, 0.22, steel, H / 2).forEach((b) => g.add(b)); else steel.dispose();
  // Hold FX (hidden until held)
  const fx = new THREE.Group(); fx.visible = false;
  // V9 Hold look: thin crisp HDR edge-lines hugging the crate + small corner ticks + rising ember motes + soft ring (no aura cube)
  const amber = new THREE.MeshBasicMaterial({ color: new THREE.Color('#FFA62B').multiplyScalar(3.0), toneMapped: false, transparent: true });
  edges(W + 0.04, H + 0.04, D + 0.04, 0.025, amber, H / 2).forEach((b) => fx.add(b));
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) {                       // small sharp corner ticks
    for (const ax of ['x', 'y', 'z']) { const len = 0.32, t3 = 0.05, b = new THREE.Mesh(new THREE.BoxGeometry(ax === 'x' ? len : t3, ax === 'y' ? len : t3, ax === 'z' ? len : t3), amber);
      b.position.set(sx * (W / 2 + 0.03) - (ax === 'x' ? sx * len / 2 : 0), H / 2 + sy * (H / 2 + 0.03) - (ax === 'y' ? sy * len / 2 : 0), sz * (D / 2 + 0.03) - (ax === 'z' ? sz * len / 2 : 0)); fx.add(b); }
  }
  const N = 22, emberMat = new THREE.MeshBasicMaterial({ color: new THREE.Color('#FFC25A').multiplyScalar(3.2), toneMapped: false, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const embers = new THREE.InstancedMesh(new THREE.OctahedronGeometry(0.045), emberMat, N); embers.renderOrder = 15; fx.add(embers);
  const seeds = Array.from({ length: N }, (_, i) => { const h = (n) => { const v = Math.sin((i + 1) * n) * 43758.5453; return v - Math.floor(v); };
    const side = Math.floor(h(12.9) * 4), u = h(78.2) - 0.5; return { x: side < 2 ? (side ? 1 : -1) * (W / 2 + 0.12) : u * W, z: side >= 2 ? (side === 2 ? 1 : -1) * (D / 2 + 0.12) : u * D, ph: h(37.7), sp: 0.35 + h(9.1) * 0.4 }; });
  const ringMat = new THREE.MeshBasicMaterial({ color: new THREE.Color('#FFB84D').multiplyScalar(1.6), toneMapped: false, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const ring = new THREE.Mesh(new THREE.TorusGeometry(Math.max(W, D) * 0.78, 0.03, 8, 96), ringMat); ring.rotation.x = Math.PI / 2; ring.position.y = 0.06; ring.renderOrder = 15; fx.add(ring);
  const tmpO = new THREE.Object3D();
  const tick = (k, t) => { emberMat.opacity = k; ringMat.opacity = k * (0.35 + 0.15 * Math.sin(t * 3.1));
    seeds.forEach((e, i) => { const u = (e.ph + t * e.sp * 0.4) % 1; tmpO.position.set(e.x + 0.08 * Math.sin(t * 2 + i), 0.1 + u * (H + 1.2), e.z);
      tmpO.scale.setScalar(Math.sin(Math.PI * u)); tmpO.updateMatrix(); embers.setMatrixAt(i, tmpO.matrix); }); embers.instanceMatrix.needsUpdate = true; };
  const pin = pinProp(mat); pin.scale.setScalar(1.3); pin.rotation.x = Math.PI / 2; pin.position.set(0.95, 0.55, D / 2 - 0.55); fx.add(pin);   // driven into the lower front corner
  const glowQ = new THREE.Mesh(new THREE.OctahedronGeometry(0.16), new THREE.MeshBasicMaterial({ color: new THREE.Color('#FFB84D').multiplyScalar(2.2), toneMapped: false }));
  glowQ.position.set(0.95, 0.55, D / 2 + 1.0); fx.add(glowQ);
  g.add(fx); g.userData.holdFx = { fx, amber, tick };
  return g;
}
function tugToy(mat) {
  const g = new THREE.Group();
  const hull = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.3, 0.45), mat({ color: '#C9A24A', roughness: 0.3, metalness: 0.85 })); hull.position.y = 0.15;
  const cab = new THREE.Mesh(new THREE.BoxGeometry(0.35, 0.28, 0.32), mat({ color: '#B3141E', roughness: 0.5 })); cab.position.set(-0.1, 0.44, 0);
  const stack = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.25, 12), mat({ color: '#2A2F36', roughness: 0.5 })); stack.position.set(0.12, 0.5, 0);
  g.add(hull, cab, stack); return g;
}
function pinProp(mat) {
  const g = new THREE.Group(), brass = mat({ color: '#C9A24A', roughness: 0.32, metalness: 0.85 });
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.03, 1.1, 12), brass); shaft.position.y = 0.55;
  const head = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.14, 16), brass); head.position.y = 1.15;
  g.add(shaft, head); return g;
}
const HELD_PROPS = { cargo_crate_400lb: crate400, brass_tug_toy: tugToy, still_pin: pinProp };

export function createHeldProp(kind, rimColor = '#FF9F1C') {
  const mat = (p) => new THREE.MeshStandardMaterial({ roughness: 0.7, ...p });
  const group = HELD_PROPS[kind](mat);
  const rimMat = new THREE.LineBasicMaterial({ color: new THREE.Color(rimColor).multiplyScalar(2.2), toneMapped: false, transparent: true });
  const rims = [];
  group.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } });
  const hf = group.userData.holdFx;
  if (hf) {                                                        // props with a dedicated Hold look (crate)
    hf.fx.traverse((o) => { if (o.isMesh) o.castShadow = false; });
    group.name = 'held_' + kind;
    return { group, setRim(k, t = 0) { hf.fx.visible = k > 0; hf.amber.opacity = k; if (k > 0) hf.tick(k, t); } };
  }
  group.children.filter((o) => o.isMesh).forEach((o) => {
    const r = new THREE.LineSegments(new THREE.EdgesGeometry(o.geometry, 20), rimMat); r.scale.setScalar(1.02); r.renderOrder = 16; o.add(r); rims.push(r);
  });
  group.name = 'held_' + kind;
  return { group, setRim(k) { rims.forEach((r) => { r.visible = k > 0; }); rimMat.opacity = k; } };
}

export function createChimeRing(color = '#FF9F1C') {
  const mat = new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(2.4), transparent: true, opacity: 0, depthWrite: false,
    blending: THREE.AdditiveBlending, side: THREE.DoubleSide, toneMapped: false });
  const ring = new THREE.Mesh(new THREE.TorusGeometry(1, 0.035, 8, 96), mat);
  ring.rotation.x = Math.PI / 2; ring.renderOrder = 17; ring.visible = false;
  const group = new THREE.Group(); group.add(ring);
  // k in [0,1]: brass-bell shockwave grows 0.4 -> maxR studs and fades out. Ring lies flat (horizontal) at `pos`; callers put
  // it at the crate base or at an actor's FEET (never eye height, where a flat ring reads as a bar across the face).
  return { group, set(on, pos, k = 0, maxR = 9, alpha = 0.9) { ring.visible = on; if (!on) return; group.position.copy(pos);
    const s = 0.4 + (maxR - 0.4) * (1 - Math.pow(1 - k, 3)); ring.scale.set(s, s, 1); mat.opacity = (1 - k) * alpha; } };
}
