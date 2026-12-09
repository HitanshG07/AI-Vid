// Renderer, sun + soft 4K shadows, PMREM sky/ground studio environment.
import * as THREE from 'three';

export const ASPECT = new URLSearchParams(globalThis.location?.search || '').get('aspect') === '16:9' ? '16:9' : '9:16';
export const W = ASPECT === '16:9' ? 2560 : 1440;
export const H = ASPECT === '16:9' ? 1440 : 2560;

export function makeRenderer(canvas) {
  const r = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance',
    preserveDrawingBuffer: true, stencil: false });
  r.setPixelRatio(1);
  r.setSize(W, H, false);
  r.shadowMap.enabled = true;
  r.shadowMap.type = THREE.PCFSoftShadowMap;
  r.toneMapping = THREE.NoToneMapping;          // AgX happens ONCE, in the composer (no double tonemapping)
  r.outputColorSpace = THREE.SRGBColorSpace;
  canvas.addEventListener('webglcontextlost', (e) => {
    window.__contextLost = true;
    console.error('WEBGL_CONTEXT_LOST');
    throw new Error('WebGL context lost - refusing to render black frames');
  });
  return r;
}

// cinematic sun: ~38 deg elevation, ~35 deg from the camera axis (front-left) -> diagonal shadows across the sidewalk
export const SUN_DIR = new THREE.Vector3(-Math.sin(0.61) * Math.cos(0.66), Math.sin(0.66), Math.cos(0.61) * Math.cos(0.66)).normalize();

export function makeLights(scene) {
  const sun = new THREE.DirectionalLight(0xfff3d6, 3.8);
  sun.position.copy(SUN_DIR).multiplyScalar(40).add(new THREE.Vector3(0, 0, -1));
  sun.target.position.set(0, 0, -1);
  sun.castShadow = true;
  sun.shadow.mapSize.set(4096, 4096);
  const c = sun.shadow.camera;                  // tight frustum fitted to the street = crisp, acne-free shadows
  c.left = -11; c.right = 11; c.top = 11; c.bottom = -9; c.near = 10; c.far = 80;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.025;
  sun.shadow.radius = 4;
  scene.add(sun, sun.target);
  scene.add(new THREE.HemisphereLight(0xb5d9ff, 0xd9be9e, 0.5));        // dialled back: keep the shadow side
  const fill = new THREE.DirectionalLight(0xfff2dc, 0.4);                // subtle 45-deg face fill, no shadow
  fill.position.set(9.0, 7.5, 12.0); fill.target.position.set(0, 4.2, 0.6); fill.castShadow = false;
  scene.add(fill, fill.target);
  return sun;
}

export function makeEnvironment(renderer, scene) {
  // TRUE float HDR equirect sky: cerulean zenith, warm sunlit horizon, solar disc ~11.0, warm sidewalk bounce below
  const w = 512, h = 256, data = new Float32Array(w * h * 4);
  const zen = [0.10, 0.32, 0.85], hor = [0.95, 0.88, 0.78], gnd = [0.62, 0.50, 0.38];
  const d = new THREE.Vector3();
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const th = (x / w) * Math.PI * 2 - Math.PI, ph = (0.5 - (y + 0.5) / h) * Math.PI;   // lon, lat
    d.set(Math.cos(ph) * Math.sin(th), Math.sin(ph), Math.cos(ph) * Math.cos(th));
    const up = d.y;
    let col;
    if (up >= 0) { const k = Math.pow(up, 0.45); col = hor.map((hv, i) => hv + (zen[i] - hv) * k); }
    else { const k = Math.min(1, -up * 4); col = hor.map((hv, i) => hv + (gnd[i] - hv) * k); }
    const sd = d.dot(SUN_DIR);
    const disc = sd > 0.9995 ? 11.0 : 0, glow = Math.pow(Math.max(0, sd), 64) * 2.5;
    const i = (y * w + x) * 4;
    data[i] = col[0] * 1.6 + disc + glow; data[i + 1] = col[1] * 1.6 + disc * 0.95 + glow * 0.9;
    data[i + 2] = col[2] * 1.6 + disc * 0.85 + glow * 0.7; data[i + 3] = 1;
  }
  const eq = new THREE.DataTexture(data, w, h, THREE.RGBAFormat, THREE.FloatType);
  eq.mapping = THREE.EquirectangularReflectionMapping; eq.colorSpace = THREE.LinearSRGBColorSpace;
  eq.magFilter = eq.minFilter = THREE.LinearFilter; eq.needsUpdate = true;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const tex = pmrem.fromEquirectangular(eq).texture;
  scene.environment = tex;
  scene.environmentIntensity = 0.55;
  pmrem.dispose(); eq.dispose();
  return tex;
}
