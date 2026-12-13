// Atmosphere presets: HDRI (or a procedural fallback sky), sun + fill, FogExp2, bloom settings, GPU particles.
import * as THREE from 'three';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

const PARTICLE_TYPE = { none: -1, dust_motes: 0, rain: 1, static_sparks: 2 };

async function exists(url) {
  try { const r = await fetch(url, { method: 'HEAD' }); return r.ok && !(r.headers.get('content-type') || '').includes('text/html'); }
  catch { return false; }
}

export async function applyAtmosphere({ renderer, scene, registry, key, preset, log = console.log }) {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = preset.tone_mapping_exposure ?? 1;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const pmrem = new THREE.PMREMGenerator(renderer);
  const hdriUrl = `/assets/hdris/${key}.hdr`;
  let sky = null;
  if (await exists(hdriUrl)) {
    const hdr = await new RGBELoader().loadAsync(hdriUrl);
    const env = registry.track(pmrem.fromEquirectangular(hdr)).texture;
    scene.environment = env;
    // HDRI drives reflections + soft fill; the sun stays the key light, so the env is kept well under it.
    scene.environmentIntensity = 0.45 * (preset.hdri_intensity ?? 1);
    // Background on our own sky sphere, not scene.background: three r170's WebGLBackground keeps an internal
    // box mesh it never disposes, which would break the gpu_memory_leak check.
    sky = new THREE.Mesh(new THREE.SphereGeometry(500, 64, 32), new THREE.MeshBasicMaterial({
      map: hdr, side: THREE.BackSide, depthWrite: false, fog: false, dithering: true,
      color: new THREE.Color(1, 1, 1).multiplyScalar(0.8 * (preset.hdri_intensity ?? 1)),
    }));
    sky.scale.x = -1; // seen from inside: un-mirror the panorama
    sky.name = 'sky_hdri'; sky.renderOrder = -1; sky.userData.noShadow = true; sky.userData.noOcclude = true;
    scene.add(sky);
  } else {
    log(`[WARN] HDRI ${hdriUrl} not found, using procedural gradient sky + RoomEnvironment`);
    const room = new RoomEnvironment();
    scene.environment = registry.track(pmrem.fromScene(room, 0.04)).texture;
    room.traverse((o) => { o.geometry?.dispose(); [].concat(o.material || []).forEach((m) => m.dispose()); });
    scene.environmentIntensity = 0.35 * (preset.hdri_intensity ?? 1);
    sky = gradientSky(preset);
    scene.add(sky);
  }
  pmrem.dispose();

  const sunCfg = preset.sun_light;
  const sun = new THREE.DirectionalLight(sunCfg.color, sunCfg.intensity);
  sun.castShadow = !!sunCfg.cast_shadow;
  sun.shadow.mapSize.set(sunCfg.shadow_map_size, sunCfg.shadow_map_size);
  Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 0.5, far: 80 });
  sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02; sun.shadow.radius = 3;
  sun.userData.offset = new THREE.Vector3(...sunCfg.position);
  scene.add(sun, sun.target);
  const fill = new THREE.HemisphereLight(preset.fill_light.color, '#3a2c22', preset.fill_light.intensity);
  scene.add(fill);
  scene.fog = new THREE.FogExp2(preset.fog.color, preset.fog.density);

  const particles = makeParticles(preset.particles);
  if (particles) scene.add(particles);

  return {
    sun, sky, particles, bloom: preset.bloom,
    /** Keep the 2048 shadow map dense: centre the sun frustum on what the shot looks at. */
    focus(point, t) {
      sun.target.position.copy(point);
      sun.position.copy(point).add(sun.userData.offset);
      if (particles) { particles.material.uniforms.uCenter.value.copy(point); particles.material.uniforms.uTime.value = t; }
    },
  };
}

function gradientSky(preset) {
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: {
      top: { value: new THREE.Color(preset.fill_light.color).multiplyScalar(0.9) },
      horizon: { value: new THREE.Color(preset.fog.color) },
      sun: { value: new THREE.Color(preset.sun_light.color) },
      sunDir: { value: new THREE.Vector3(...preset.sun_light.position).normalize() },
    },
    vertexShader: 'varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
    fragmentShader: `uniform vec3 top, horizon, sun, sunDir; varying vec3 vDir;
      void main(){ float h = clamp(vDir.y, 0.0, 1.0);
        vec3 c = mix(horizon, top, pow(h, 0.55));
        c += sun * pow(max(dot(normalize(vDir), sunDir), 0.0), 64.0) * 1.5;
        gl_FragColor = vec4(max(vec3(0.0), c), 1.0); }`,
  });
  const m = new THREE.Mesh(new THREE.SphereGeometry(400, 32, 16), mat);
  m.userData.noShadow = true; m.renderOrder = -1; m.name = 'sky_fallback';
  return m;
}

function makeParticles(cfg) {
  const type = PARTICLE_TYPE[cfg?.type] ?? -1;
  if (type < 0 || !cfg.count) return null;
  const n = cfg.count, seeds = new Float32Array(n * 4);
  for (let i = 0; i < n * 4; i++) seeds[i] = ((Math.sin(i * 12.9898) * 43758.5453) % 1 + 1) % 1; // deterministic
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  g.setAttribute('seed', new THREE.BufferAttribute(seeds, 4));
  const color = { 0: '#FFE2B0', 1: '#B8C8DA', 2: '#9FE6FF' }[type];
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uCenter: { value: new THREE.Vector3() }, uSpeed: { value: cfg.speed }, uType: { value: type }, uColor: { value: new THREE.Color(color) } },
    vertexShader: `attribute vec4 seed; uniform float uTime, uSpeed; uniform int uType; uniform vec3 uCenter; varying float vA;
      void main(){
        vec3 box = vec3(9.0, 5.0, 9.0);
        vec3 p = seed.xyz * box;
        float t = uTime * uSpeed;
        if (uType == 1) p.y -= uTime * 9.0 * (0.8 + seed.w * 0.4);
        else { p += vec3(sin(t * 2.1 + seed.w * 40.0), sin(t * 1.3 + seed.x * 30.0) * 0.6 + t * 0.3, cos(t * 1.7 + seed.y * 50.0)); }
        p = mod(p, box) - box * 0.5 + uCenter + vec3(0.0, 1.5, 0.0);
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        gl_Position = projectionMatrix * mv;
        float base = uType == 1 ? 6.0 : (uType == 2 ? 10.0 : 12.0);
        gl_PointSize = base * (0.5 + seed.w) * (1200.0 / max(1.0, -mv.z)) / 100.0;
        vA = uType == 2 ? step(0.8, fract(uTime * 3.0 + seed.w * 7.0)) : 0.55;
      }`,
    fragmentShader: `uniform vec3 uColor; varying float vA;
      void main(){ vec2 d = gl_PointCoord - 0.5; float a = smoothstep(0.5, 0.0, length(d)) * vA; if (a < 0.01) discard; gl_FragColor = vec4(uColor * a, a); }`,
  });
  const pts = new THREE.Points(g, mat);
  pts.frustumCulled = false; pts.name = 'particles';
  return pts;
}
