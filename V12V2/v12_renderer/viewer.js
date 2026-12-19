// StudVerse V12V2 in-browser renderer. Loaded by render_v12.mjs (Playwright). Exposes window.V12 API:
//   await V12.load(manifestUrl, {width, height, post, ao})  -> report (face texture uuids, counts)
//   V12.frame(f)                                            -> renders frame f into the canvas
//   await V12.grab(quality)                                 -> base64 JPEG (or PNG when quality === 'png')
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { EXRLoader } from 'three/addons/loaders/EXRLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { createPowerVfx } from './power_vfx.js';

const V12 = {};
// Tone mapping = Blender's exact AgX, baked by tools/bake_agx_lut.py into agx_lut65.bin (brief item 12). The old
// three AgXToneMapping approximation needed a -0.15 EV fudge; with the shared LUT no offset is needed.
const AGX_PARITY_EV = 0.0;
// GI stand-ins (calibrated vs Cycles): first bounce off the street onto walls/faces, and street-canyon sky occlusion
const BOUNCE = { color: [0.55, 0.47, 0.40], intensity: 0.35 };
const GROUND_SKY = 0.65;        // street-canyon sky on the ground (calibration sweep: 0.6-0.7 best with probe)
const SHELTER_SKY = 1.0;        // with a baked probe, canopy sky-dimming measured worse (calibration sweep)
const PROP_BOUNCE_GAIN = 2.0;   // calibration sweep 2026-12-17: 1.0 -> MAE .043, 2.0 -> .038, 3.0 -> .040
window.V12 = V12;
let renderer, scene, camera, composer, mixer, M, faceMats = {}, bokeh, n8ao = null, rainMats = [], blobs = [], canopies = [], actorMats = {};
let bloomPass = null, agxPass = null, vfxMgr = null, activeKit = null;
let kitState = null, kitRoots = {}, lightMap = {}, rainMeshes = [], haloObjs = [], wetObjs = {}, stdMats = [];

const VIGNETTE = {
  uniforms: { tDiffuse: { value: null }, amount: { value: 0.28 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float amount; varying vec2 vUv;
    void main(){ vec4 c = texture2D(tDiffuse, vUv); vec2 d = (vUv - 0.5) * vec2(0.85, 1.0);
      float v = smoothstep(0.85, 0.25, length(d)); c.rgb *= mix(1.0 - amount, 1.0, v); gl_FragColor = c; }`,
};

// Display-space grade after AgX (v3 look): saturation + contrast around a low pivot.
const GRADE = {
  uniforms: { tDiffuse: { value: null }, sat: { value: 1.25 }, con: { value: 1.2 }, pivot: { value: 0.16 },
    tint: { value: new THREE.Vector3(1, 1, 1) }, flash: { value: new THREE.Vector4(1, 1, 1, 0) },
    split: { value: 0.0 } },
  vertexShader: VIGNETTE.vertexShader,
  fragmentShader: `uniform sampler2D tDiffuse; uniform float sat, con, pivot, split; uniform vec3 tint; uniform vec4 flash;
    varying vec2 vUv;
    void main(){ vec4 c = texture2D(tDiffuse, vUv); float l = dot(c.rgb, vec3(0.2126, 0.7152, 0.0722));
      // split-tone: cool shadows/mids, warm highlights (benchmark: cool world 17-41 %, warm practicals stay warm)
      float hw = smoothstep(0.55, 0.95, l);
      c.rgb *= mix(vec3(1.0), mix(vec3(0.84, 0.94, 1.16), vec3(1.06, 1.0, 0.9), hw), split);
      c.rgb = mix(vec3(l), c.rgb, sat); c.rgb = (c.rgb - pivot) * con + pivot; c.rgb *= tint;
      c.rgb = mix(c.rgb, flash.rgb, flash.a);
      gl_FragColor = vec4(clamp(c.rgb, 0.0, 1.0), c.a); }`,
};
// per-shot grade presets (benchmark: flashbacks / other realms shift grade). sat multiplies the base saturation.
const GRADE_PRESETS = {
  none: { sat: 1.0, tint: [1, 1, 1] }, sepia: { sat: 0.15, tint: [1.08, 0.94, 0.74] }, desat: { sat: 0.45, tint: [0.98, 1.0, 1.03] },
  red_void: { sat: 0.55, tint: [1.22, 0.62, 0.58] }, cool_night: { sat: 0.85, tint: [0.86, 0.95, 1.14] },
  warm_memory: { sat: 0.8, tint: [1.1, 1.0, 0.86] },
};
let gradePass = null;

// Wet street: planar reflection masked by a puddle-ish wetness field, smeared vertically (streaky lamp reflections).
function wetShader() {
  return {
    name: 'WetReflector',
    uniforms: { color: { value: null }, tDiffuse: { value: null }, textureMatrix: { value: null }, strength: { value: 0.42 } },
    vertexShader: `uniform mat4 textureMatrix; varying vec4 vUv; varying vec3 vW;
      #include <common>
      #include <logdepthbuf_pars_vertex>
      void main(){ vUv = textureMatrix * vec4(position, 1.0); vW = (modelMatrix * vec4(position,1.0)).xyz;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        #include <logdepthbuf_vertex>
      }`,
    fragmentShader: `uniform sampler2D tDiffuse; uniform float strength; varying vec4 vUv; varying vec3 vW;
      #include <logdepthbuf_pars_fragment>
      void main(){
        #include <logdepthbuf_fragment>
        float wet = clamp(0.5 + 0.24 * sin(0.4 * vW.x + 0.2 * vW.z) + 0.26 * cos(1.0 * vW.z + sin(0.7 * vW.x)), 0.0, 1.0);
        vec2 uv = vUv.xy / vUv.w; vec3 r = vec3(0.0);
        for (int i = -3; i <= 3; i++) r += texture2D(tDiffuse, uv + vec2(0.0, float(i) * 0.006)).rgb;
        r /= 7.0;
        gl_FragColor = vec4(r * strength, 0.10 + 0.28 * wet);
      }`,
  };
}

function haloMaterial() {
  return new THREE.ShaderMaterial({
    uniforms: { color: { value: new THREE.Color(1.0, 0.72, 0.42) } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `uniform vec3 color; varying vec2 vUv; void main(){ float r = length(vUv - 0.5) * 2.0;
      gl_FragColor = vec4(color * 0.42 * exp(-9.0 * r * r) * 1.6, 1.0); }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
}

function blobMaterial() {
  return new THREE.ShaderMaterial({
    uniforms: { alpha: { value: 0.6 } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `uniform float alpha; varying vec2 vUv; void main(){ float r = length(vUv - 0.5) * 2.0;
      gl_FragColor = vec4(0.004, 0.008, 0.017, alpha * (1.0 - smoothstep(0.24, 0.98, r))); }`,
    transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4,
  });
}

function coneMaterial(color) {
  // soft additive light shaft: bright near the lamp (uv.y = 1), fades to the ground and at grazing angles
  return new THREE.ShaderMaterial({
    uniforms: { color: { value: new THREE.Color(...color) }, strength: { value: 0.14 } },
    vertexShader: `varying vec2 vUv; varying vec3 vN; varying vec3 vV; varying vec3 vW; varying vec3 vApex;
      void main(){ vUv = uv; vW = (modelMatrix * vec4(position,1.0)).xyz; vApex = modelMatrix[3].xyz; vec4 mv = modelViewMatrix * vec4(position,1.0); vN = normalize(normalMatrix * normal);
        vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `uniform vec3 color; uniform float strength; varying vec2 vUv; varying vec3 vN; varying vec3 vV; varying vec3 vW; varying vec3 vApex;
      void main(){ float edge = pow(abs(dot(normalize(vN), normalize(vV))), 1.6);
        float fall = pow(clamp(vUv.y, 0.0, 1.0), 1.8); float near = smoothstep(3.0, 9.0, distance(cameraPosition, vW)) * smoothstep(4.0, 10.0, distance(cameraPosition, vApex));
        gl_FragColor = vec4(color * strength * edge * fall * near, 1.0); }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
  });
}

const FACE_GUARD = { value: Array.from({ length: 4 }, () => new THREE.Vector3(0, 0, 1)) };
function rainFade(mat) {
  // rain fades inside 2-7 studs of the lens, and where a streak passes IN FRONT of a face (faces stay readable)
  mat.transparent = true; mat.depthWrite = false;
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.faceGuard = FACE_GUARD;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vViewP;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvViewP = mvPosition.xyz;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>',
      '#include <common>\nvarying vec3 vViewP;\nuniform vec3 faceGuard[4];')
      .replace('#include <dithering_fragment>', `#include <dithering_fragment>
        float g = 1.0;
        for (int i = 0; i < 4; i++) {
          vec3 f = faceGuard[i];
          if (f.z < -0.1 && vViewP.z > f.z) {
            float d = length(vViewP.xy / -vViewP.z - f.xy / -f.z) / (0.75 / -f.z);
            g = min(g, smoothstep(0.79, 1.25, d));
          }
        }
        gl_FragColor.a *= smoothstep(2.0, 7.0, -vViewP.z) * g;`);
  };
  rainMats.push(mat);
}

async function blenderAgxPass(exposure) {
  const meta = await (await fetch('/V12V2/v12_renderer/agx_lut65.json')).json();
  const N = meta.size;
  const data = new Uint8Array(await (await fetch('/V12V2/v12_renderer/agx_lut65.bin')).arrayBuffer());
  const lut = new THREE.Data3DTexture(data, N, N, N);
  lut.format = THREE.RGBAFormat; lut.type = THREE.UnsignedByteType;
  lut.minFilter = lut.magFilter = THREE.LinearFilter; lut.wrapS = lut.wrapT = lut.wrapR = THREE.ClampToEdgeWrapping;
  lut.unpackAlignment = 1; lut.needsUpdate = true;
  return new ShaderPass({
    uniforms: { tDiffuse: { value: null }, lut: { value: lut }, exposure: { value: exposure },
      minEv: { value: meta.min_ev }, maxEv: { value: meta.max_ev }, size: { value: N } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `precision highp sampler3D; uniform sampler2D tDiffuse; uniform sampler3D lut;
      uniform float exposure, minEv, maxEv, size; varying vec2 vUv;
      void main(){ vec3 c = max(texture2D(tDiffuse, vUv).rgb * exposure, vec3(0.0));
        vec3 t = clamp((log2(max(c / 0.18, vec3(1e-10))) - minEv) / (maxEv - minEv), 0.0, 1.0);
        vec3 uvw = (t * (size - 1.0) + 0.5) / size;
        gl_FragColor = vec4(texture(lut, uvw).rgb, 1.0); }`,
  });
}

async function loadExr(url) {
  const t = await new EXRLoader().loadAsync(url);
  t.mapping = THREE.EquirectangularReflectionMapping;
  return t;
}

let OPTS = {};
V12.load = async (manifestUrl, opts = {}) => {
  OPTS = opts;
  M = await (await fetch(manifestUrl)).json();
  const base = manifestUrl.slice(0, manifestUrl.lastIndexOf('/') + 1);
  const W = opts.width || 1080, H = opts.height || 1920;
  renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const useLut = opts.tonemap !== 'none' && opts.tonemap !== 'three-agx';
  renderer.toneMapping = useLut || opts.tonemap === 'none' ? THREE.NoToneMapping : THREE.AgXToneMapping;
  // AGX_PARITY_EV: three's AgX approximation renders brighter than Blender's AgX at equal radiance; calibrated by
  // calibration/run_calibration.py against denoised Cycles (one constant for every mode, never per-shot).
  renderer.toneMappingExposure = Math.pow(2, (M.env.exposure || 0) + (opts.ev ?? AGX_PARITY_EV));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  document.body.appendChild(renderer.domElement);

  scene = new THREE.Scene();
  const env = M.env;
  const [sharp, blur] = await Promise.all([loadExr('/assets/' + env.hdri_sharp), loadExr('/' + env.hdri_blur)]);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const probe = env.probe && opts.probe !== false ? await loadExr(base + env.probe) : null;
  scene.environment = pmrem.fromEquirectangular(probe || blur).texture;
  scene.background = sharp;
  const rot = THREE.MathUtils.degToRad(env.rotation_deg || 0);
  const yaw = (opts.envYawSign ?? -1) * rot + Math.PI / 2 + (opts.envYawOffset || 0);
  scene.environmentRotation.set(0, probe ? Math.PI / 2 + (opts.envYawOffset || 0) : yaw, 0);   // probe is baked in world frame
  scene.backgroundRotation.set(0, yaw, 0);
  scene.environmentIntensity = probe ? (opts.probeGain ?? env.probe_gain ?? 1.0) : env.strength;              // the probe already holds the set's light
  const bc = opts.bounce ?? BOUNCE;          // sky term black: only down/side-facing surfaces receive the bounce
  if (bc.intensity > 0) scene.add(new THREE.HemisphereLight(0x000000, new THREE.Color(...bc.color), bc.intensity * env.strength / 0.2));
  scene.backgroundIntensity = env.strength;
  if (env.fog && opts.fog !== false) scene.fog = new THREE.FogExp2(new THREE.Color(...env.fog.color), env.fog.density);

  const dracoLoader = new DRACOLoader();
  dracoLoader.setDecoderPath('/V12V2/v12_renderer/node_modules/three/examples/jsm/libs/draco/gltf/');
  const gltfLoader = new GLTFLoader();
  gltfLoader.setDRACOLoader(dracoLoader);
  const gltf = await gltfLoader.loadAsync(base + M.glb);
  scene.add(gltf.scene);
  const shadowSet = new Set(M.shadow_lights || []);
  lightMap = {}; rainMeshes = []; haloObjs = []; wetObjs = {}; stdMats = []; kitState = null; kitRoots = {}; activeKit = null;
  const report = { faceTexUuids: {}, meshes: 0, lights: 0, rainMeshes: 0, cones: 0, kitRoots: [] };
  gltf.scene.traverse((o) => {
    if (o.name && o.name.startsWith('kit_root_')) {
      const kr = o.name.slice(9);
      kitRoots[kr] = o;
      report.kitRoots.push(kr);
    }
    if (o.isLight) {
      report.lights++;
      lightMap[o.name] = o;
      // glTF COMPAT export gives W/4pi; Blender's radiometric point/spot response is 1/pi of three's -> match Cycles
      if (o.isPointLight || o.isSpotLight) o.intensity /= Math.PI;
      // canopy bounce lights stand in for light re-bounced off the canopy underside (2nd bounce, absent in raster)
      if (/_bounce$/.test(o.name) || /_bounce$/.test(o.parent?.name || '')) o.intensity *= OPTS.bounceGain ?? M.env.bounce_gain ?? PROP_BOUNCE_GAIN;
      const owner = o.parent && o.parent.name ? o.parent.name : o.name;
      const cast = shadowSet.has(o.name) || shadowSet.has(owner);
      o.castShadow = cast;
      if (cast) {
        o.shadow.mapSize.set(o.isDirectionalLight ? 4096 : 1024, o.isDirectionalLight ? 4096 : 1024);
        o.shadow.bias = -0.0004; o.shadow.normalBias = 0.03;
        if (o.isDirectionalLight) { const c = o.shadow.camera; c.left = -45; c.right = 45; c.top = 45; c.bottom = -45; c.near = 1; c.far = 160; o.shadow.radius = 3; }
        if (o.isPointLight || o.isSpotLight) o.shadow.radius = 4;
      }
      return;
    }
    if (!o.isMesh) return;
    report.meshes++;
    for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap']) {   // sharp grazing textures
      const t = o.material && o.material[k]; if (t) { t.anisotropy = renderer.capabilities.getMaxAnisotropy(); t.needsUpdate = true; }
    }
    const n = o.name || '';
    const mat = o.material;
    if (n.startsWith('rain')) { o.castShadow = false; o.receiveShadow = false; rainFade(mat); rainMeshes.push(o); report.rainMeshes++; return; }
    if (n.startsWith('vcone') && opts.post === false) { o.visible = false; return; }   // parity frames: no stylized shafts
    if (n.startsWith('vcone')) { o.material = coneMaterial(o.userData.v12_vcone || [1, .8, .5]); o.castShadow = false; o.receiveShadow = false; o.renderOrder = 10; report.cones++; return; }
    if (mat && mat.name && mat.name.startsWith('FaceDecalMat_')) {
      const tex = mat.map.clone();                     // OWN texture object per character (never shared)
      tex.needsUpdate = true;
      mat.map = tex; mat.transparent = true; mat.alphaTest = 0.05; mat.depthWrite = false;
      mat.polygonOffset = true; mat.polygonOffsetFactor = -2;
      mat.toneMapped = false;                        // face ink stays crisp / unshifted by AgX (v4)
      faceMats[mat.name] = mat;
      report.faceTexUuids[mat.name] = tex.uuid;
      o.castShadow = false; o.receiveShadow = true; o.renderOrder = 2;
      return;
    }
    const glassy = mat && mat.transparent && mat.opacity < 0.6;
    o.castShadow = !glassy && !n.startsWith('puddle');
    // street canyon: buildings hide ~40 % of the sky hemisphere from the ground (PMREM IBL is never occluded)
    if (/^(road|sidewalk|curb|set_M_asphalt|set_M_paving|set_M_stone)/.test(n) && mat) { o.material = mat.clone(); o.material.envMapIntensity = opts.groundSky ?? env.ground_sky ?? GROUND_SKY; report.groundMeshes = (report.groundMeshes || 0) + 1; }
    o.receiveShadow = true;
    if (n.startsWith('puddle') && mat) { mat.envMapIntensity = 1.6; mat.polygonOffset = true; mat.polygonOffsetFactor = -1; }
  });

  if (opts.post !== false) {
    const addWet = (w, key = '_default') => {
      const [cx, cy, cz] = w.center, [sx, sz] = w.size;
      const mirror = new Reflector(new THREE.PlaneGeometry(sx, sz), { textureWidth: W / 2, textureHeight: H / 2,
        clipBias: 0.003, shader: wetShader() });
      mirror.material.transparent = true; mirror.material.depthWrite = false;
      mirror.rotation.x = -Math.PI / 2; mirror.position.set(cx, cy + 0.012, cz); mirror.renderOrder = 1;
      scene.add(mirror); wetObjs[key] = mirror; report.wetReflector = true;
    };
    if (M.kits) {
      for (const [kn, kd] of Object.entries(M.kits)) {
        if (kd.env && kd.env.wet) addWet(kd.env.wet, kn);
        for (const p of kd.lamps || []) {
          const q = new THREE.Mesh(new THREE.PlaneGeometry(4, 4), haloMaterial());
          q.position.set(p[0], p[1], p[2]); q.renderOrder = 11; q.userData.billboard = true; q.userData.kit = kn;
          scene.add(q); haloObjs.push(q); report.halos = (report.halos || 0) + 1;
        }
      }
    } else {
      if (env.wet) addWet(env.wet);
      for (const p of M.lamps || []) {
        const q = new THREE.Mesh(new THREE.PlaneGeometry(4, 4), haloMaterial());
        q.position.set(p[0], p[1], p[2]); q.renderOrder = 11; q.userData.billboard = true; scene.add(q);
        haloObjs.push(q); report.halos = (report.halos || 0) + 1;
      }
    }
  }
  {   // contact occlusion under the feet: a lighting stand-in (the body blocks sky light on the ground), all modes
    const gz = (M.ground_z || 0);
    for (const a of Object.keys(M.faces)) for (const leg of ['RightLeg', 'LeftLeg']) {
      const o = gltf.scene.getObjectByName(`${a}_${leg}`);
      if (!o) continue;
      const b = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 1.4), blobMaterial());
      b.rotation.x = -Math.PI / 2; b.renderOrder = 1; scene.add(b);
      blobs.push({ leg: o, mesh: b, ground: gz + 0.02 });
    }
  }

  // dynamic shelter: an actor under an open canopy gets ~half the sky light (umbrella blocks the IBL)
  canopies = [];
  gltf.scene.traverse((o) => { if (o.isMesh && /_canopy$/.test(o.name) && !/snapped/.test(o.parent?.name || '')) canopies.push(o); });
  actorMats = {};
  for (const a of Object.keys(M.faces)) {
    const root = gltf.scene.getObjectByName(a); if (!root) continue;
    const mats = new Set(); root.traverse((o) => { if (o.isMesh) { o.material = o.material.clone(); mats.add(o.material); } });
    const fm = faceMats[`FaceDecalMat_${a}`];
    actorMats[a] = { head: gltf.scene.getObjectByName(`${a}_Head`), mats: [...mats] };
    if (fm) { const nm = [...mats].find((m) => m.name === fm.name); if (nm) { nm.map = fm.map; faceMats[fm.name] = nm; } }
  }

  // three r170 ignores material.envMapIntensity for scene.environment, so per-material sky scaling (ground canyon,
  // actors under canopies) needs an explicit envMap on each lit material: k * base, same texture + rotation.
  const envBase = scene.environmentIntensity;
  scene.traverse((o) => {
    if (!o.isMesh || !o.material || !o.material.isMeshStandardMaterial) return;
    const k = o.material.envMapIntensity ?? 1;
    o.material.envMap = scene.environment;
    o.material.envMapRotation.copy(scene.environmentRotation);
    o.material.envMapIntensity = envBase * k;
    o.material.userData.envK = k;
    o.material.needsUpdate = true;
    stdMats.push(o.material);
  });
  V12.envBase = envBase;

  if (M.kits) {
    kitState = {};
    for (const [kn, kd] of Object.entries(M.kits)) {
      const ke = kd.env;
      const [ks, kb] = await Promise.all([loadExr('/assets/' + ke.hdri_sharp), loadExr('/' + ke.hdri_blur)]);
      const kp = ke.probe && opts.probe !== false ? await loadExr(base + ke.probe) : null;
      const krot = THREE.MathUtils.degToRad(ke.rotation_deg || 0);
      const kyaw = (opts.envYawSign ?? -1) * krot + Math.PI / 2 + (opts.envYawOffset || 0);
      kitState[kn] = {
        env: ke, bgTex: ks, envTex: pmrem.fromEquirectangular(kp || kb).texture,
        envRotY: kp ? Math.PI / 2 + (opts.envYawOffset || 0) : kyaw, bgRotY: kyaw,
        envBase: kp ? (opts.probeGain ?? ke.probe_gain ?? 1.0) : ke.strength,
        lightNames: new Set(kd.lights || []),
      };
    }
  }

  mixer = new THREE.AnimationMixer(gltf.scene);
  if (gltf.animations.length) gltf.animations.forEach((a) => { const act = mixer.clipAction(a); act.setLoop(THREE.LoopOnce); act.clampWhenFinished = true; act.play(); });   // never wrap to frame 0 at the clip end

  camera = new THREE.PerspectiveCamera(40, W / H, 0.1, 600);
  composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples: 4 }));
  composer.addPass(new RenderPass(scene, camera));
  const post = M.post || {};
  // with a baked probe, occlusion is already in the IBL; screen-space AO only adds halos (calibration: SSIM .900 -> .916)
  if (opts.ao === true || (opts.ao !== false && !probe)) {
    try {
      const { N8AOPass } = await import('n8ao');
      n8ao = new N8AOPass(scene, camera, W, H);
      n8ao.configuration.aoRadius = 1.6; n8ao.configuration.distanceFalloff = 0.6; n8ao.configuration.intensity = 2.2;
      n8ao.configuration.gammaCorrection = false; n8ao.setQualityMode('Medium');
      composer.passes[0] = n8ao; // N8AOPass renders the scene itself
    } catch (e) { report.aoError = String(e); }
  }
  bokeh = new BokehPass(scene, camera, { focus: 10, aperture: 0.0002, maxblur: 0.006 });
  bokeh.enabled = false;
  composer.addPass(bokeh);
  bloomPass = null;
  if (opts.post !== false) {
    const b = post.bloom || {};
    bloomPass = new UnrealBloomPass(new THREE.Vector2(W, H), b.strength ?? 0.22, b.radius ?? 0.4, b.threshold ?? 0.9);
    composer.addPass(bloomPass);
    const v = new ShaderPass(VIGNETTE); v.uniforms.amount.value = post.vignette ?? 0.28; composer.addPass(v);
  }
  const exposure = Math.pow(2, (M.env.exposure || 0) + (opts.ev ?? AGX_PARITY_EV));
  agxPass = null;
  if (useLut) { agxPass = await blenderAgxPass(exposure); composer.addPass(agxPass); }     // linear HDR -> Blender AgX -> sRGB display
  else composer.addPass(new OutputPass());
  if (opts.post !== false) {
    const g = new ShaderPass(GRADE); const pg = post.grade || {};
    g.uniforms.sat.value = pg.sat ?? 1.25; g.uniforms.con.value = pg.con ?? 1.2; g.uniforms.pivot.value = pg.pivot ?? 0.16;
    g.uniforms.split.value = pg.split ?? 0.0;
    g.userData = { baseSat: g.uniforms.sat.value };
    composer.addPass(g); gradePass = g;
  }
  vfxMgr = (M.vfx_cues && M.vfx_cues.length && opts.post !== false)
    ? createPowerVfx(scene, gltf.scene, M, { bloomPass, agxPass, gradePass, camera, renderer })
    : null;
  // warm-up: compile every program now (was ~4.2 s stalled inside the first rendered frame)
  V12.frame(0); renderer.getContext().finish();
  report.ready = true;
  V12.report = report;
  return report;
};

function applyFaces(f) {
  for (const [, tr] of Object.entries(M.faces)) {
    const mat = faceMats[tr.material];
    if (!mat) continue;
    let k = tr.keys[0];
    for (const key of tr.keys) if (key[0] <= f) k = key;
    mat.map.offset.set(k[1], k[2]);
  }
}

function switchKit(kname) {
  if (!kitState || !kitState[kname] || activeKit === kname) return;
  activeKit = kname;
  const ks = kitState[kname];
  scene.background = ks.bgTex;
  scene.backgroundIntensity = ks.env.strength;
  scene.backgroundRotation.set(0, ks.bgRotY, 0);
  scene.environment = ks.envTex;
  scene.environmentRotation.set(0, ks.envRotY, 0);
  scene.environmentIntensity = ks.envBase;
  V12.envBase = ks.envBase;
  for (const m of stdMats) {
    m.envMap = ks.envTex;
    m.envMapRotation.copy(scene.environmentRotation);
    m.envMapIntensity = ks.envBase * (m.userData.envK ?? 1);
  }
  for (const [krk, kro] of Object.entries(kitRoots)) kro.visible = (krk === kname);
  for (const [ln, lo] of Object.entries(lightMap)) {
    if (/^(rim_main|.*_bounce)$/.test(ln)) continue;
    lo.visible = ks.lightNames.has(ln);
  }
  for (const ro of rainMeshes) ro.visible = !!ks.env.rain;
  for (const ho of haloObjs) ho.visible = !ho.userData.kit || ho.userData.kit === kname;
  for (const [wk, wm] of Object.entries(wetObjs)) wm.visible = wk === kname;
  if (scene.fog && scene.fog.isFogExp2 && ks.env.fog) {
    scene.fog.color.set(...ks.env.fog.color);
  }
}

V12.frame = (f) => {
  f = Math.max(0, Math.min(M.total_frames - 1, f | 0));
  const hsTime = vfxMgr ? vfxMgr.getHitStopTime(f) : null;
  mixer.setTime(hsTime !== null ? hsTime : f / M.fps);
  const c = M.camera.frames[f];
  camera.position.set(c[0], c[1], c[2]);
  camera.quaternion.set(c[3], c[4], c[5], c[6]);
  camera.fov = c[7];
  camera.updateProjectionMatrix();
  applyFaces(f);
  const shot = M.shots.find((s) => s.f0 <= f && f <= s.f1) || M.shots[0];
  if (kitState && shot.kit) switchKit(shot.kit);
  const activeFog = (kitState && shot.kit && kitState[shot.kit]) ? kitState[shot.kit].env.fog : M.env.fog;
  if (scene.fog && scene.fog.isFogExp2) scene.fog.density = shot.fog ?? activeFog.density;   // per-act haze
  if (gradePass) {
    const gp = GRADE_PRESETS[shot.grade || 'none'] || GRADE_PRESETS.none;
    gradePass.uniforms.sat.value = gradePass.userData.baseSat * gp.sat;
    gradePass.uniforms.tint.value.set(...gp.tint);
    const tr = shot.transition, k = f - shot.f0;               // flash_white / flash_black on the cut (2-6 f)
    const n = tr ? Math.max(2, Math.min(6, tr.frames || 3)) : 0;
    if (tr && tr.type && tr.type.startsWith('flash') && k < n) {
      const c = tr.type === 'flash_white' ? 1 : 0;
      gradePass.uniforms.flash.value.set(c, c, c, 1 - k / n);
    } else gradePass.uniforms.flash.value.w = 0;
  }
  const fstop = c[9];
  bokeh.enabled = fstop > 0;
  if (bokeh.enabled) { bokeh.uniforms.focus.value = c[8]; bokeh.uniforms.aperture.value = 0.00045 / fstop; bokeh.uniforms.maxblur.value = 0.007; }
  scene.updateMatrixWorld(true);
  const box = new THREE.Box3();
  for (const b of blobs) {                      // contact shadow follows the sole, fades as the foot lifts
    box.setFromObject(b.leg);
    const sole = box.min.y - b.ground;
    const vis = box.max.x - box.min.x > 1e-3;
    b.mesh.visible = vis;
    b.mesh.position.set((box.min.x + box.max.x) / 2, b.ground, (box.min.z + box.max.z) / 2);
    b.mesh.material.uniforms.alpha.value = 0.62 * Math.exp(-4 * Math.max(0, sole));
  }
  scene.traverse((o) => { if (o.userData.billboard) o.quaternion.copy(camera.quaternion); });
  camera.updateMatrixWorld();
  const fv = new THREE.Vector3(); let fi = 0;
  for (const am of Object.values(actorMats)) {
    if (!am.head || fi >= 4) continue;
    am.head.getWorldPosition(fv); fv.y += 0.5; fv.applyMatrix4(camera.matrixWorldInverse);
    FACE_GUARD.value[fi++].copy(fv);
  }
  for (; fi < 4; fi++) FACE_GUARD.value[fi].set(0, 0, 1);
  const hp = new THREE.Vector3(), cp = new THREE.Vector3(), ws = new THREE.Vector3();
  for (const [, am] of Object.entries(actorMats)) {
    if (!am.head) continue;
    am.head.getWorldPosition(hp);
    let under = false;
    for (const c of canopies) {
      c.getWorldScale(ws); if (ws.x < 1e-3) continue;
      new THREE.Box3().setFromObject(c).getCenter(cp);      // canopy origin is the grip; use the canopy itself
      if (cp.y > hp.y && Math.hypot(cp.x - hp.x, cp.z - hp.z) < 2.6) { under = true; break; }
    }
    for (const m of am.mats) m.envMapIntensity = V12.envBase * (m.userData.envK ?? 1) * (under ? (OPTS.shelterSky ?? SHELTER_SKY) : 1.0);
  }
  if (vfxMgr) {
    if (agxPass) {
      const kitExp = (kitState && shot.kit && kitState[shot.kit]) ? (kitState[shot.kit].env.exposure || 0) : (M.env.exposure || 0);
      agxPass.uniforms.exposure.value = Math.pow(2, kitExp + (OPTS.ev ?? AGX_PARITY_EV));
    }
    vfxMgr.update(f, activeKit);
  } else if (agxPass && kitState && shot.kit && kitState[shot.kit]) {
    agxPass.uniforms.exposure.value = Math.pow(2, (kitState[shot.kit].env.exposure || 0) + (OPTS.ev ?? AGX_PARITY_EV));
  }
  composer.render();
};

V12.faceOffset = (matName) => { const m = faceMats[matName]; return m ? [m.map.offset.x, m.map.offset.y, m.map.uuid] : null; };

// Batch: render frames back-to-back; toBlob snapshots each canvas immediately and encodes off-thread, so JPEG
// encoding overlaps rendering. One page.evaluate per batch instead of two per frame.
// JPEG encoding is the bottleneck (~25 ms/frame serial at 1080x1920): snapshot with createImageBitmap (taken at call
// time) and encode in a worker pool so encodes run in parallel with rendering.
const ENC_SRC = `onmessage = async (e) => { const { id, bmp, q } = e.data;
  const oc = new OffscreenCanvas(bmp.width, bmp.height); oc.getContext('bitmaprenderer').transferFromImageBitmap(bmp);
  const blob = await oc.convertToBlob({ type: 'image/jpeg', quality: q });
  postMessage({ id, b64: new FileReaderSync().readAsDataURL(blob).split(',')[1] }); };`;
let encPool = null, encSeq = 0;
const encWait = new Map();
function encoders() {
  if (encPool) return encPool;
  const url = URL.createObjectURL(new Blob([ENC_SRC], { type: 'text/javascript' }));
  encPool = Array.from({ length: Math.max(2, Math.min(8, (navigator.hardwareConcurrency || 4) - 2)) }, () => {
    const w = new Worker(url); w.onmessage = (e) => { encWait.get(e.data.id)(e.data.b64); encWait.delete(e.data.id); }; return w;
  });
  return encPool;
}
V12.renderBatch = async (frames, quality) => {
  const pool = encoders();
  const jobs = [];
  for (const f of frames) {
    V12.frame(f);
    const id = encSeq++;                                  // snapshot is taken at call time; don't stall on it
    jobs.push(new Promise((res) => encWait.set(id, res)));
    createImageBitmap(renderer.domElement).then((bmp) => pool[id % pool.length].postMessage({ id, bmp, q: quality }, [bmp]));
  }
  return Promise.all(jobs);
};

V12.grab = (quality) => new Promise((res) => {
  const type = quality === 'png' ? 'image/png' : 'image/jpeg';
  renderer.domElement.toBlob((b) => { const r = new FileReader(); r.onload = () => res(r.result.split(',')[1]); r.readAsDataURL(b); },
    type, quality === 'png' ? undefined : (quality || 0.95));
});

V12.gpu = () => {
  const gl = renderer.getContext(); const ext = gl.getExtension('WEBGL_debug_renderer_info');
  return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown';
};
window.__v12_loaded = true;
