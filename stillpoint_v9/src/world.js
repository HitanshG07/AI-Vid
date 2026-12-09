// Vibrant StudVerse street: gradient sky dome + clouds, asphalt + crosswalk, curbs, hydrant, 3 detailed shops
// (canvas brick/plaster colour + normal maps, recessed windows, glossy glass, glowing shelves, HDR CAFE sign, striped
// awnings), procedural tree + bench, REAL KayKit restaurant .gltf props, 250 instanced leaves with camera clearance.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

const STUDS_PER_M = 1 / 0.28;
function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

function canvas(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  return c;
}
function colorTex(c, rep = [1, 1]) {
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16;
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...rep); return t;
}
function normalFromHeight(hc, strength = 2.5, rep = [1, 1]) {
  // Sobel on a height canvas -> tangent-space normal map (linear data, NOT sRGB)
  const { width: w, height: h } = hc;
  const src = hc.getContext('2d').getImageData(0, 0, w, h).data;
  const out = canvas(w, h, () => {});
  const g = out.getContext('2d'); const img = g.createImageData(w, h);
  const H = (x, y) => src[(((y + h) % h) * w + ((x + w) % w)) * 4] / 255;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const dx = (H(x + 1, y) - H(x - 1, y)) * strength, dy = (H(x, y + 1) - H(x, y - 1)) * strength;
    const inv = 1 / Math.sqrt(dx * dx + dy * dy + 1), i = (y * w + x) * 4;
    img.data[i] = (-dx * inv * 0.5 + 0.5) * 255; img.data[i + 1] = (dy * inv * 0.5 + 0.5) * 255; img.data[i + 2] = (inv * 0.5 + 0.5) * 255; img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(out); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...rep); return t;
}

function linearTex(c, rep = [1, 1]) {
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...rep); return t;   // data, not sRGB
}

function brick(base, mortar, seed) {
  const r = rng(seed);
  const draw = (g, w, h, height) => {
    g.fillStyle = height ? '#000' : mortar; g.fillRect(0, 0, w, h);
    const bh = 32, bw = 72;
    for (let y = 0, row = 0; y < h; y += bh, row++) for (let x = -(row % 2) * bw / 2; x < w; x += bw) {
      if (height) g.fillStyle = '#fff';
      else { const k = 0.88 + r() * 0.2; const c = new THREE.Color(base).multiplyScalar(k); g.fillStyle = `#${c.getHexString()}`; }
      g.fillRect(x + 3, y + 3, bw - 6, bh - 6);
    }
  };
  const height = canvas(512, 512, (g, w, h) => draw(g, w, h, true));
  const rough = canvas(512, 512, (g, w, h) => {                   // matte mortar 0.95, smoother clay brick 0.72
    g.drawImage(height, 0, 0); const im = g.getImageData(0, 0, w, h);
    for (let i = 0; i < im.data.length; i += 4) { const v = im.data[i] > 128 ? 184 : 242; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; }
    g.putImageData(im, 0, 0);
  });
  return { map: colorTex(canvas(512, 512, (g, w, h) => draw(g, w, h, false)), [2, 3]),
    bumpMap: linearTex(height, [2, 3]), bumpScale: 4.5, roughnessMap: linearTex(rough, [2, 3]), roughness: 1.0 };
}

function plaster(base, seed) {
  const r = rng(seed);
  const c = canvas(256, 256, (g, w, h) => {
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 2500; i++) { g.fillStyle = r() > 0.5 ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.05)'; g.fillRect(r() * w, r() * h, 2, 2); }
  });
  const hgt = canvas(256, 256, (g, w, h) => {
    g.fillStyle = '#808080'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 3000; i++) { const v = Math.floor(100 + r() * 60); g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(r() * w, r() * h, 3, 3); }
  });
  return { map: colorTex(c, [2, 2]), bumpMap: linearTex(hgt, [2, 2]), bumpScale: 1.6, roughness: 0.9 };
}

const std = (p) => new THREE.MeshStandardMaterial({ roughness: 0.75, ...p });
function rbox(w, h, d, mat, r = 0.06) {
  const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, r), mat); m.castShadow = true; m.receiveShadow = true; return m;
}
function bx(w, h, d, mat) { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.castShadow = true; m.receiveShadow = true; return m; }

function skyDome() {
  const geo = new THREE.SphereGeometry(400, 48, 24);
  const mat = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false,
    uniforms: { top: { value: new THREE.Color('#1A75D2') }, hor: { value: new THREE.Color('#8AD4FF') } },
    vertexShader: 'varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: 'uniform vec3 top; uniform vec3 hor; varying vec3 vP; void main(){ float k = smoothstep(-0.02, 0.55, vP.y); gl_FragColor = vec4(mix(hor, top, k), 1.0); }' });
  const m = new THREE.Mesh(geo, mat); m.renderOrder = -1; return m;
}

function sunsetDome() {
  const geo = new THREE.SphereGeometry(400, 48, 24);
  const mat = new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false,
    uniforms: { sunDir: { value: new THREE.Vector3(-0.32, 0.14, -0.94).normalize() } },
    vertexShader: 'varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `uniform vec3 sunDir; varying vec3 vP;
      float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
      float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
        return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
      float fbm(vec2 p){ float a = 0.5, s = 0.0; for (int i = 0; i < 6; i++) { s += a * vn(p); p = p * 2.03 + 17.1; a *= 0.5; } return s; }
      void main(){ vec3 d = normalize(vP); float y = max(d.y, 0.0);
        vec3 gold = vec3(1.05, 0.52, 0.12), coral = vec3(0.80, 0.24, 0.12), dusk = vec3(0.30, 0.09, 0.28), zen = vec3(0.06, 0.03, 0.17);
        vec3 col = mix(gold, coral, smoothstep(0.0, 0.15, y));
        col = mix(col, dusk, smoothstep(0.12, 0.36, y));
        col = mix(col, zen, smoothstep(0.34, 0.74, y));
        float sd = max(0.0, dot(d, sunDir));
        col += vec3(1.0, 0.55, 0.16) * exp(-y * 14.0) * 0.55;                  // rich warm horizon glow band
        // V9 layered FBM sunset clouds: stretched streaks on a flat sky plane, horizon + mid-sky
        vec2 uv = d.xz / (y + 0.12) * vec2(1.1, 2.6);
        float n = fbm(uv * 1.3 + vec2(3.0, 0.0)), n2 = fbm(uv * 1.3 + vec2(3.0, 0.0) + vec2(0.0, 0.12));
        float band = smoothstep(0.02, 0.10, y) * (1.0 - smoothstep(0.42, 0.62, y));
        float cov = smoothstep(0.50, 0.78, n) * band;
        float under = clamp((n - n2) * 6.0 + 0.5, 0.0, 1.0);                    // lit underside vs shadowed top
        vec3 lit = mix(vec3(0.42, 0.14, 0.30), vec3(1.25, 0.58, 0.30), under);  // plum-violet tops -> coral-gold undersides
        lit += vec3(1.2, 0.6, 0.2) * pow(sd, 6.0) * under * 1.2;                // backlit silver lining toward the sun
        col = mix(col, lit, cov * 0.9);
        float halo = pow(sd, 22.0) * 0.42 + pow(sd, 180.0) * 0.95;
        float disc = smoothstep(0.9992, 0.9996, sd) * 2.1 * (1.0 - cov);
        col += vec3(1.0, 0.62, 0.18) * (halo + disc);
        gl_FragColor = vec4(col, 1.0); }` });
  const m = new THREE.Mesh(geo, mat); m.renderOrder = -1; m.visible = false; return m;
}

function cloud(r, x, y, z) {
  const g = new THREE.Group();
  const mat = std({ color: '#FFFFFF', roughness: 0.95, emissive: '#FFFFFF', emissiveIntensity: 0.25 });
  const n = 5 + Math.floor(r() * 3);
  for (let i = 0; i < n; i++) {
    const s = new THREE.Mesh(new THREE.IcosahedronGeometry(1.6 + r() * 1.4, 3), mat);
    s.position.set(i * 1.9 - n, r() * 1.0, r() * 1.2); s.scale.y = 0.8; g.add(s);
  }
  g.position.set(x, y, z); g.scale.setScalar(1.2 + r() * 0.8);
  return g;
}

function awning(width, colA, colB) {
  const t = colorTex(canvas(512, 64, (g, w, h) => {
    const n = 10; for (let i = 0; i < n; i++) { g.fillStyle = i % 2 ? colB : colA; g.fillRect((i * w) / n, 0, w / n, h); }
  }));
  const mat = std({ map: t, roughness: 0.5 });
  const grp = new THREE.Group();
  const canopy = bx(width, 0.08, 2.2, mat); canopy.rotation.x = 0.42; canopy.position.set(0, 0, 1.0); grp.add(canopy);
  const val = bx(width, 0.45, 0.06, mat); val.position.set(0, -0.62, 2.02); grp.add(val);
  return grp;
}

function glintTex() {
  // two soft diagonal white specular glints across the pane
  return colorTex(canvas(256, 256, (g, w, h) => {
    g.translate(w / 2, h / 2); g.rotate(-0.7); g.translate(-w / 2, -h / 2);
    for (const [x, wd, a] of [[70, 34, 0.55], [128, 12, 0.35]]) {
      const gr = g.createLinearGradient(x - wd, 0, x + wd, 0);
      gr.addColorStop(0, 'rgba(255,255,255,0)'); gr.addColorStop(0.5, `rgba(255,255,255,${a})`); gr.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = gr; g.fillRect(x - wd, -100, wd * 2, h + 200);
    }
  }));
}

function skyGlassTex() {
  // deep vibrant sky-blue glass: vertical #5AB4FF -> #1E78D8 -> #0D4A9A gradient, recessed dark frame border (never lavender)
  return colorTex(canvas(128, 256, (g, w, h) => {
    const gr = g.createLinearGradient(0, 0, 0, h);
    gr.addColorStop(0, '#6CBEFF'); gr.addColorStop(0.45, '#1E78D8'); gr.addColorStop(1, '#0B3F86');
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
    g.strokeStyle = '#0A1626'; g.lineWidth = 14; g.strokeRect(0, 0, w, h);
    g.strokeStyle = 'rgba(0,0,0,0.35)'; g.lineWidth = 5; g.strokeRect(10, 10, w - 20, h - 20);
  }));
}

function signTex(text) {
  return colorTex(canvas(512, 160, (g, w, h) => {
    g.fillStyle = '#2A0F06'; g.fillRect(0, 0, w, h);
    g.font = '900 118px "Segoe UI", system-ui, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillStyle = '#FFE7A8'; g.fillText(text, w / 2, h / 2 + 6);
  }));
}

export function shop(x, wallKind, wallCol, awnA, awnB, seed, sign) {
  const grp = new THREE.Group(); grp.position.set(x, 0, -9);
  const tex = wallKind === 'brick' ? brick(wallCol, '#E9DDCC', seed) : plaster(wallCol, seed);
  const wall = bx(8.6, 12, 4, std({ roughness: 0.85, ...tex })); wall.position.set(0, 6, 0); grp.add(wall);
  // warm ambient darkening along the base so walls feel anchored to the sidewalk
  const base = new THREE.Mesh(new THREE.PlaneGeometry(8.6, 1.6), new THREE.MeshBasicMaterial({ color: 0x2a1a10, transparent: true,
    opacity: 0.22, depthWrite: false, alphaMap: linearTex(canvas(4, 64, (g, w, h) => {
      const gr = g.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#000'); gr.addColorStop(1, '#fff'); g.fillStyle = gr; g.fillRect(0, 0, w, h);
    })) }));
  base.position.set(0, 0.8, 2.012); grp.add(base);
  const frameMat = std({ color: '#F7F3EA', roughness: 0.5 });
  // cool sky-blue glass: cyan-navy base, cool reflection, never lavender
  const skyTex = skyGlassTex();
  const glassMat = new THREE.MeshPhysicalMaterial({ map: skyTex, emissiveMap: skyTex, emissive: 0xffffff, emissiveIntensity: 0.55,
    roughness: 0.06, metalness: 0.0, clearcoat: 1.0, clearcoatRoughness: 0.04, envMapIntensity: 0.5, transparent: true, opacity: 0.97,
    depthWrite: false });
  const glint = new THREE.MeshBasicMaterial({ map: glintTex(), transparent: true, depthWrite: false, opacity: 0.55,
    blending: THREE.AdditiveBlending });
  // ground-floor shop window: recessed, frame + sill, warm glowing shelves behind the glass
  const recess = bx(5.4, 3.4, 0.6, std({ color: '#3B2A22' })); recess.position.set(0, 2.6, 1.75); grp.add(recess);
  for (let i = 0; i < 3; i++) {
    const shelf = bx(4.8, 0.12, 0.3, std({ color: '#FFB86B', emissive: '#FFB060', emissiveIntensity: 1.6 }));
    shelf.position.set(0, 1.5 + i * 0.95, 2.02); grp.add(shelf);
    for (let k = 0; k < 6; k++) {
      const item = rbox(0.4, 0.45, 0.25, std({ color: ['#FF6B6B', '#FFD93D', '#6BCB77', '#4D96FF'][(k + i) % 4], roughness: 0.4 }), 0.05);
      item.position.set(-2 + k * 0.8, 1.8 + i * 0.95, 2.05); grp.add(item);
    }
  }
  const glass = new THREE.Mesh(new THREE.PlaneGeometry(5.2, 3.2), glassMat); glass.position.set(0, 2.6, 2.08); glass.renderOrder = 5; grp.add(glass);
  glass.material = glassMat.clone(); glass.material.opacity = 0.42; glass.material.emissiveIntensity = 0.06;   // shop interior stays visible
  const gg = new THREE.Mesh(new THREE.PlaneGeometry(5.2, 3.2), glint); gg.position.set(0, 2.6, 2.09); gg.renderOrder = 6; grp.add(gg);
  for (const [w, h, px, py] of [[5.8, 0.25, 0, 4.4], [5.8, 0.25, 0, 0.8], [0.25, 3.8, -2.8, 2.6], [0.25, 3.8, 2.8, 2.6]]) {
    const f = rbox(w, h, 0.3, frameMat, 0.05); f.position.set(px, py, 2.12); grp.add(f);
  }
  const sill = rbox(6.2, 0.18, 0.55, frameMat, 0.05); sill.position.set(0, 0.65, 2.3); grp.add(sill);
  // upper floor: recessed warm-lit rooms (0.25 behind the frame: back wall, curtain, lamp glow) behind glossy glass
  for (const wx of [-2.1, 2.1]) {
    const room = bx(2.0, 2.4, 0.06, std({ color: '#12243A', roughness: 0.9 }));
    room.position.set(wx, 8.4, 1.77); grp.add(room);
    const curtain = bx(0.55, 2.3, 0.05, std({ color: '#F2E3C6', roughness: 0.9 })); curtain.position.set(wx - 0.7, 8.4, 1.84); grp.add(curtain);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.16, 16, 12), new THREE.MeshBasicMaterial({ color: new THREE.Color(3.0, 2.2, 1.2) }));
    lamp.position.set(wx + 0.45, 8.9, 1.86); grp.add(lamp);
    const up = new THREE.Mesh(new THREE.PlaneGeometry(2.0, 2.4), glassMat);
    up.position.set(wx, 8.4, 2.03); up.renderOrder = 5; grp.add(up);
    const gl = new THREE.Mesh(new THREE.PlaneGeometry(2.0, 2.4), glint); gl.position.set(wx, 8.4, 2.04); gl.renderOrder = 6; grp.add(gl);
    for (const [w, h, px, py] of [[2.4, 0.2, wx, 9.7], [2.4, 0.2, wx, 7.1], [0.2, 2.8, wx - 1.1, 8.4], [0.2, 2.8, wx + 1.1, 8.4]]) {
      const f = rbox(w, h, 0.25, frameMat, 0.04); f.position.set(px, py, 2.1); grp.add(f);
    }
    const s = rbox(2.6, 0.15, 0.45, frameMat, 0.04); s.position.set(wx, 7.0, 2.25); grp.add(s);
  }
  const aw = awning(6.6, awnA, awnB); aw.position.set(0, 5.0, 2.0); aw.traverse((o) => { if (o.isMesh) o.castShadow = true; }); grp.add(aw);
  if (sign) {
    const sg = grp.userData.sign = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 1.0), new THREE.MeshStandardMaterial({ map: signTex(sign),
      emissiveMap: signTex(sign), emissive: '#FFFFFF', emissiveIntensity: 3.0 }));
    sg.position.set(0, 6.25, 2.06); grp.add(sg);
  }
  return grp;
}

export function tree(x, z, seed = 1) {
  // fuller stylised tree: tapered trunk + 2 branches, 11 clustered canopy blobs in 3 greens (light top, deep underside)
  const r = rng(seed), g = new THREE.Group(), bark = std({ color: '#6E4527', roughness: 0.9 });
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.42, 3.6, 12), bark); trunk.position.y = 1.8; g.add(trunk);
  for (const s of [-1, 1]) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.16, 1.6, 8), bark);
    b.position.set(s * 0.45, 3.4, 0); b.rotation.z = -s * 0.7; g.add(b); }
  const greens = ['#2F8F3E', '#45B04E', '#6CCB5F'].map((c) => std({ color: c, roughness: 0.75 }));
  for (let i = 0; i < 11; i++) {
    const a = r() * Math.PI * 2, rr = i < 3 ? 0.3 : 1.1 + r() * 0.5, py = 4.0 + r() * 1.9;
    const rad = 0.85 + r() * 0.6, shade = py > 5.0 ? 2 : py > 4.4 ? 1 : 0;
    const s = new THREE.Mesh(new THREE.IcosahedronGeometry(rad, 3), greens[shade]); s.position.set(Math.cos(a) * rr, py, Math.sin(a) * rr * 0.8);
    s.scale.y = 0.85; g.add(s);
  }
  g.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  g.position.set(x, 0.3, z);
  return g;
}

export function streetLamp(x, z) {
  const g = new THREE.Group(), metal = std({ color: '#26303D', roughness: 0.35, metalness: 0.6 });
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.16, 7.2, 12), metal); pole.position.y = 3.6; g.add(pole);
  const base = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.34, 0.6, 12), metal); base.position.y = 0.3; g.add(base);
  const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1.2, 8), metal); arm.rotation.z = Math.PI / 2; arm.position.set(0.5, 7.0, 0); g.add(arm);
  const hood = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.4, 16), metal); hood.position.set(1.05, 6.95, 0); g.add(hood);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.2, 16, 10), new THREE.MeshBasicMaterial({ color: new THREE.Color(3.2, 2.5, 1.5) }));
  bulb.position.set(1.05, 6.72, 0); g.add(bulb);
  g.traverse((o) => { if (o.isMesh && o !== bulb) o.castShadow = true; });
  g.position.set(x, 0.3, z);
  return g;
}

export function bench(x, z) {
  const g = new THREE.Group(); const wood = std({ color: '#B5703A', roughness: 0.6 }); const metal = std({ color: '#2E3440', roughness: 0.4, metalness: 0.6 });
  for (let i = 0; i < 3; i++) { const s = rbox(3.2, 0.12, 0.32, wood, 0.03); s.position.set(0, 1.3, -0.4 + i * 0.36); g.add(s); }
  for (let i = 0; i < 2; i++) { const b = rbox(3.2, 0.3, 0.1, wood, 0.03); b.position.set(0, 1.85 + i * 0.4, -0.6); b.rotation.x = -0.15; g.add(b); }
  for (const lx of [-1.4, 1.4]) { const l = bx(0.12, 1.3, 1.0, metal); l.position.set(lx, 0.65, -0.1); g.add(l); }
  g.position.set(x, 0.3, z); g.rotation.y = 0.08;
  return g;
}

function hydrant(x, z) {
  const g = new THREE.Group(); const red = new THREE.MeshPhysicalMaterial({ color: '#E3262E', roughness: 0.3, clearcoat: 0.6 });
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.36, 1.3, 20), red); body.position.y = 0.65; g.add(body);
  const top = new THREE.Mesh(new THREE.SphereGeometry(0.34, 20, 12, 0, Math.PI * 2, 0, Math.PI / 2), red); top.position.y = 1.3; g.add(top);
  for (const s of [-1, 1]) { const n = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.3, 12), red); n.rotation.z = Math.PI / 2; n.position.set(s * 0.4, 0.9, 0); g.add(n); }
  g.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  g.position.set(x, 0.3, z);
  return g;
}

async function kitProp(path, pos, rotY = 0) {
  try {
    const gltf = await new GLTFLoader().loadAsync(path);
    const o = gltf.scene;
    o.scale.setScalar(STUDS_PER_M);
    o.traverse((m) => {
      if (m.isMesh) { m.castShadow = m.receiveShadow = true; if (m.material.map) m.material.map.colorSpace = THREE.SRGBColorSpace; }
    });
    o.position.set(...pos); o.rotation.y = rotY;
    return { obj: o, loaded: true };
  } catch (e) {
    console.warn('kit prop missing, procedural fallback:', path, e.message);
    return { obj: rbox(1.2, 1.2, 1.2, std({ color: '#C8A27A' })), loaded: false };
  }
}

const LEAF_N = 250;
export async function makeWorld(scene) {
  const r = rng(11);
  const daySky = new THREE.Group(); scene.add(daySky); daySky.add(skyDome());
  const sunsetSky = sunsetDome();
  [[-40, 34, -110], [-5, 40, -130], [32, 30, -105], [60, 44, -150], [-70, 42, -140]].forEach(([x, y, z]) => daySky.add(cloud(r, x, y, z)));

  const asphalt = colorTex(canvas(512, 512, (g, w, h) => {
    g.fillStyle = '#3B4150'; g.fillRect(0, 0, w, h);
    const rr = rng(5); for (let i = 0; i < 9000; i++) { const v = 40 + rr() * 50; g.fillStyle = `rgba(${v},${v},${v + 8},0.35)`; g.fillRect(rr() * w, rr() * h, 2, 2); }
  }), [12, 12]);
  const road = new THREE.Mesh(new THREE.PlaneGeometry(160, 160), std({ map: asphalt, roughness: 0.9 }));
  road.rotation.x = -Math.PI / 2; road.receiveShadow = true; scene.add(road);
  const white = std({ color: '#F4F4F2', roughness: 0.6 });
  for (let i = 0; i < 8; i++) { const s = bx(0.9, 0.02, 5, white); s.position.set(-6.3 + i * 1.8, 0.01, 7.5); s.castShadow = false; scene.add(s); }
  const curbTex = plaster('#D9CDBE', 3);
  const walk = bx(70, 0.3, 5.5, std({ roughness: 0.85, ...curbTex })); walk.position.set(0, 0.15, -4.25); scene.add(walk);
  const curb = rbox(70, 0.36, 0.4, std({ color: '#BFB5A8', roughness: 0.7 }), 0.08); curb.position.set(0, 0.18, -1.4); scene.add(curb);
  const plaza = bx(70, 0.3, 8, std({ roughness: 0.85, ...plaster('#E8C9A2', 9) })); plaza.position.set(0, 0.15, 2.6); scene.add(plaza);

  scene.add(shop(-9.2, 'brick', '#C4553A', '#2EC4B6', '#FFFFFF', 21, null));
  const cafe = shop(0, 'plaster', '#FFB13B', '#FF3B5C', '#FFFFFF', 22, 'CAFE'); scene.add(cafe);
  scene.add(shop(9.2, 'brick', '#5C7CFA', '#FFC300', '#FFFFFF', 23, null));
  scene.add(tree(-13, -3.2, 3), tree(13.5, -3.0, 4), tree(-19, -3.4, 5), tree(19.5, -3.1, 6), bench(-6.0, -4.6), hydrant(6.2, -2.4),
    streetLamp(-4.6, -2.2), streetLamp(11.6, -2.2));

  const kits = await Promise.all([
    kitProp('/kits/kaykit-restaurant/table_round_A_small_decorated.gltf', [3.4, 0.3, -4.4]),
    kitProp('/kits/kaykit-restaurant/chair_A.gltf', [2.2, 0.3, -4.4], Math.PI / 2),
    kitProp('/kits/kaykit-restaurant/chair_A.gltf', [4.6, 0.3, -4.4], -Math.PI / 2),
  ]);
  kits.forEach((k) => scene.add(k.obj));

  // 250 instanced leaves (one draw call); motion is a pure function of t; camera clearance applied per frame
  // painted stylised leaf: curved blade, midrib + veins, alpha cutout; per-instance gold / amber / soft-green tint
  const leafTex = colorTex(canvas(128, 192, (g, w, h) => {
    g.beginPath(); g.moveTo(w / 2, 8);
    g.bezierCurveTo(w * 1.02, h * 0.28, w * 0.92, h * 0.72, w / 2, h - 18);
    g.bezierCurveTo(w * 0.08, h * 0.72, -w * 0.02, h * 0.28, w / 2, 8); g.closePath();
    const gr = g.createLinearGradient(0, 0, w, 0); gr.addColorStop(0, '#E8E8E8'); gr.addColorStop(0.5, '#FFFFFF'); gr.addColorStop(1, '#CFCFCF');
    g.fillStyle = gr; g.fill(); g.lineWidth = 3; g.strokeStyle = 'rgba(80,50,20,0.45)'; g.stroke();
    g.strokeStyle = 'rgba(90,55,20,0.55)'; g.lineWidth = 3; g.beginPath(); g.moveTo(w / 2, 14); g.lineTo(w / 2, h - 4); g.stroke();
    g.lineWidth = 1.5; for (let k = 1; k < 6; k++) { const y = h * (0.15 + k * 0.12);
      g.beginPath(); g.moveTo(w / 2, y); g.lineTo(w * 0.22, y - 18); g.moveTo(w / 2, y); g.lineTo(w * 0.78, y - 18); g.stroke(); }
  }));
  const leafGeo = new THREE.PlaneGeometry(0.42, 0.63);
  const leafMat = new THREE.MeshStandardMaterial({ map: leafTex, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.55,
    emissive: '#FF8A00', emissiveIntensity: 0.12 });
  const leaves = new THREE.InstancedMesh(leafGeo, leafMat, LEAF_N);
  const tints = ['#FFB627', '#F07B1E', '#E85D2A', '#FFD25A', '#9CC75A'].map((c) => new THREE.Color(c));
  for (let i = 0; i < LEAF_N; i++) leaves.setColorAt(i, tints[i % tints.length]);
  leaves.instanceColor.needsUpdate = true;
  leaves.castShadow = false;
  const seeds = Array.from({ length: LEAF_N }, () => [r() * 30 - 15, r() * 12 + 0.5, r() * 22 - 12, r() * 6.28, 0.18 + r() * 0.14, 0.6 + r() * 0.8]);
  const tmp = new THREE.Object3D(), toCam = new THREE.Vector3(), fwd = new THREE.Vector3();
  const updateLeaves = (t, camera, clearance = 3.5) => {
    camera.getWorldDirection(fwd);
    seeds.forEach(([x, y, z, ph, s, sp], i) => {
      const yy = ((y - t * sp + 13) % 13 + 13) % 13 + 0.3;
      tmp.position.set(x + Math.sin(t * 1.3 + ph) * 0.8, yy, z + Math.cos(t * 0.9 + ph) * 0.5);
      tmp.rotation.set(t * 2 + ph, t * 1.4 + ph, ph);
      toCam.subVectors(tmp.position, camera.position);
      const along = toCam.dot(fwd);
      const lateral = Math.sqrt(Math.max(0, toCam.lengthSq() - along * along));
      const blocked = toCam.length() < clearance || (along > 0 && along < 12 && lateral < 1.2);   // never on a face line
      tmp.scale.setScalar(blocked ? 0 : s);
      tmp.updateMatrix(); leaves.setMatrixAt(i, tmp.matrix);
    });
    leaves.instanceMatrix.needsUpdate = true;
  };
  scene.add(leaves);
  return { road, updateLeaves, leaves, daySky, sunsetSky, cafeSign: cafe.userData.sign, kitsLoaded: kits.filter((k) => k.loaded).length, kitObjects: kits.filter((k) => k.loaded).map((k) => k.obj) };
}
