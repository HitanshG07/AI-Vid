/**
 * StudVerse V11.1 glTF-Native Three.js WebGL2 Cinema Engine
 *
 * Matches Blender 5.2.5 LTS Eevee Next 1:1 from frame 0 at 30–60 FPS on RTX 4060:
 * - Three.js-owned calibrated lighting rig: built-in `three/addons/csm/CSM.js`
 *   (or 2048px DirectionalLight fallback) @ 1.65 + HemisphereLight('#ffe2c2','#34415a',0.40)
 *   + PMREM EXR HDRI with capped environmentIntensity <= 0.75.
 * - Any residual GLB DirectionalLights are disabled (zero double-sun), and
 *   Point/Spot lights are radiometrically capped at min(intensity/683 * 0.12, 12.0).
 * - AgX Tone Mapping with 2^exposure_ev clamped to [0.5, 1.6] + safe HDR bloom
 *   (strength 0.08, radius 0.25, threshold 1.9, GLB emissiveIntensity <= 2.2).
 * - glTF-Native FaceDecalMat_* UV-offset driver (SRGBColorSpace, flipY=false,
 *   transparent, depthWrite=false, polygonOffset=true, CONSTANT col/cols, row/rows snaps).
 * - Deterministic AnimationMixer.setTime stepping, manifest camera cuts, and VFX presets.
 */

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { EXRLoader } from 'three/addons/loaders/EXRLoader.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Reflector } from 'three/addons/objects/Reflector.js';

const DEG2RAD = Math.PI / 180;
const RAD2DEG = 180 / Math.PI;

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function smoothstep(edge0, edge1, x) {
  const t = clamp((x - edge0) / Math.max(1e-6, edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

function hash11(p) {
  const s = Math.sin(p * 127.1 + 311.7) * 43758.5453123;
  return s - Math.floor(s);
}

function toVec3(arr, fallback = [0, 0, 0]) {
  if (Array.isArray(arr) && arr.length >= 3) {
    return new THREE.Vector3(Number(arr[0]), Number(arr[1]), Number(arr[2]));
  }
  if (arr && typeof arr === 'object' && 'x' in arr) {
    return new THREE.Vector3(Number(arr.x), Number(arr.y), Number(arr.z));
  }
  return new THREE.Vector3(fallback[0], fallback[1], fallback[2]);
}

function resolveAssetUrl(rawPath, defaultPrefix = '/assets/') {
  if (!rawPath || typeof rawPath !== 'string') return '';
  if (/^(https?:)?\/\//i.test(rawPath) || (rawPath.startsWith('/') && !rawPath.includes('/assets/'))) {
    return rawPath;
  }
  const normalized = rawPath.replace(/\\/g, '/').replace(/^\.\//, '');
  const assetsIdx = normalized.lastIndexOf('/assets/');
  if (assetsIdx >= 0) {
    return normalized.slice(assetsIdx);
  }
  if (normalized.startsWith('assets/')) {
    return `/${normalized}`;
  }
  if (normalized.startsWith('v11_export/')) {
    return `/export/${normalized.slice('v11_export/'.length)}`;
  }
  return `${defaultPrefix}${normalized}`;
}

/**
 * Convert Blender focal length (mm) & sensor dimensions to Three.js vertical FOV (degrees).
 * Handles portrait 9:16 (1080x1920) where Blender's AUTO sensor fit fits the larger dimension.
 */
function blenderLensToVerticalFov(lensMm, aspect, sensorWidth = 36, sensorHeight = 24, sensorFit = 'AUTO') {
  const lens = Number(lensMm) || 35;
  let effectiveHeight = sensorHeight;
  if (sensorFit === 'HORIZONTAL' || (sensorFit === 'AUTO' && aspect >= 1)) {
    effectiveHeight = sensorWidth / aspect;
  } else if (sensorFit === 'AUTO' && aspect < 1) {
    effectiveHeight = sensorWidth;
  }
  return 2 * Math.atan(effectiveHeight / (2 * lens)) * RAD2DEG;
}

/**
 * Load Three.js built-in CSM (`three/addons/csm/CSM.js`) directly.
 * Never loads the external `three-csm` package (incompatible with three r170 GeometricContext).
 */
async function loadCSMClass() {
  try {
    const mod = await import('three/addons/csm/CSM.js');
    if (typeof mod.CSM === 'function') return mod.CSM;
  } catch (err) {
    console.warn('[V11.1 Engine] Built-in CSM unavailable, using DirectionalLight fallback:', err?.message || err);
  }
  return null;
}

/**
 * Dynamically load optional N8AOPass if installed and available.
 */
async function loadN8AOClass() {
  try {
    const mod = await import('n8ao');
    const N8AOPass = mod.N8AOPass || mod.N8AOPostPass || mod.default;
    if (typeof N8AOPass === 'function') return N8AOPass;
  } catch {
    // Graceful fallback: EffectComposer continues without N8AO
  }
  return null;
}

/**
 * Build a warm dusk gradient sky dome shader so Act-1 skies stay rich amber
 * with smooth horizon blending and zero seam artifacts.
 */
function createSkyDome() {
  const geometry = new THREE.SphereGeometry(420, 48, 32);
  const uniforms = {
    uZenithColor: { value: new THREE.Color('#2a3558') },
    uMidColor: { value: new THREE.Color('#c86d42') },
    uHorizonColor: { value: new THREE.Color('#ffae52') },
    uNadirColor: { value: new THREE.Color('#1d1820') },
    uSunDirection: { value: new THREE.Vector3(-0.55, 0.22, -0.8).normalize() },
    uSunGlowColor: { value: new THREE.Color('#ffd99a') },
    uSunGlowStrength: { value: 0.55 },
    uHorizonBlend: { value: 0.14 },
  };

  const material = new THREE.ShaderMaterial({
    name: 'V11_SkyDome',
    uniforms,
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    vertexShader: /* glsl */ `
      varying vec3 vWorldDir;
      void main() {
        vec4 worldPos = modelMatrix * vec4(position, 1.0);
        vWorldDir = normalize(position);
        gl_Position = projectionMatrix * viewMatrix * worldPos;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uZenithColor;
      uniform vec3 uMidColor;
      uniform vec3 uHorizonColor;
      uniform vec3 uNadirColor;
      uniform vec3 uSunDirection;
      uniform vec3 uSunGlowColor;
      uniform float uSunGlowStrength;
      uniform float uHorizonBlend;
      varying vec3 vWorldDir;

      void main() {
        vec3 dir = normalize(vWorldDir);
        float h = dir.y;

        float upperT = clamp(h, 0.0, 1.0);
        vec3 sky = mix(uHorizonColor, uMidColor, smoothstep(0.0, 0.28, upperT));
        sky = mix(sky, uZenithColor, smoothstep(0.22, 0.88, upperT));

        float lowerT = smoothstep(0.0, -uHorizonBlend, h);
        vec3 col = mix(sky, uNadirColor, lowerT);

        float sunDot = max(dot(dir, normalize(uSunDirection)), 0.0);
        float halo = pow(sunDot, 6.0) * 0.45 + pow(sunDot, 48.0) * 0.85;
        col += uSunGlowColor * halo * uSunGlowStrength * smoothstep(-0.12, 0.15, h);

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });

  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = 'V11_SkyDome';
  mesh.renderOrder = -1000;
  mesh.frustumCulled = false;
  return { mesh, uniforms };
}

/**
 * Procedurally generate a soft-alpha billowing cloud puff texture (zero external file dependency).
 */
function createSoftCloudTexture(size = 256) {
  const c = document.createElement('canvas');
  c.width = size;
  c.height = size;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, size, size);

  const puffs = [
    [0.50, 0.50, 0.46, 0.55],
    [0.34, 0.54, 0.34, 0.42],
    [0.66, 0.52, 0.35, 0.44],
    [0.46, 0.38, 0.30, 0.38],
    [0.58, 0.40, 0.28, 0.34],
    [0.42, 0.62, 0.30, 0.32],
    [0.60, 0.60, 0.28, 0.30],
  ];

  for (const [px, py, r, alpha] of puffs) {
    const gx = px * size;
    const gy = py * size;
    const gr = r * size;
    const grad = ctx.createRadialGradient(gx, gy, 0, gx, gy, gr);
    grad.addColorStop(0.0, `rgba(255, 255, 255, ${alpha})`);
    grad.addColorStop(0.45, `rgba(235, 240, 248, ${alpha * 0.52})`);
    grad.addColorStop(0.78, `rgba(210, 220, 236, ${alpha * 0.14})`);
    grad.addColorStop(1.0, 'rgba(210, 220, 236, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);
  }

  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Native Three.js VFX Preset 1:
 * InstancedMesh lantern ring (3,200 lanterns) with deterministic domino extinction wave.
 */
function buildLanternRingVFX(cfg = {}) {
  const count = Math.max(1, Math.min(8000, Number(cfg.count ?? 3200)));
  const innerRadius = Number(cfg.inner_radius ?? cfg.radius ?? 22);
  const outerRadius = Number(cfg.outer_radius ?? innerRadius + 68);
  const baseY = Number(cfg.base_y ?? 3.8);
  const yVariance = Number(cfg.y_variance ?? 5.5);
  const center = toVec3(cfg.center, [0, 0, 0]);
  const scale = Number(cfg.scale ?? 0.42);
  const warmColor = new THREE.Color(cfg.color || '#ffb347');
  const darkColor = new THREE.Color(cfg.extinguished_color || '#1a1512');
  const hdrBoost = Math.min(Number(cfg.hdr_boost ?? 2.0), 2.2);

  const geo = new THREE.BoxGeometry(0.48 * scale, 0.72 * scale, 0.48 * scale);
  const mat = new THREE.MeshBasicMaterial({
    color: 0xffffff,
    toneMapped: false,
  });

  const mesh = new THREE.InstancedMesh(geo, mat, count);
  mesh.name = 'V11_VFX_LanternRing';
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.frustumCulled = false;

  const basePositions = new Float32Array(count * 3);
  const angles = new Float32Array(count);
  const phases = new Float32Array(count);
  const dummy = new THREE.Object3D();
  const colorTmp = new THREE.Color();

  for (let i = 0; i < count; i++) {
    const t = i / count;
    const ringBias = Math.pow(hash11(i * 1.37 + 0.1), 0.75);
    const r = lerp(innerRadius, outerRadius, ringBias);
    const theta = t * Math.PI * 2 * 13 + hash11(i * 2.91) * 0.45;
    const normAngle = ((theta % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2);
    const y = baseY + hash11(i * 4.13) * yVariance + ringBias * 3.5;

    const x = center.x + Math.cos(theta) * r;
    const z = center.z + Math.sin(theta) * r;

    basePositions[i * 3 + 0] = x;
    basePositions[i * 3 + 1] = center.y + y;
    basePositions[i * 3 + 2] = z;
    angles[i] = normAngle / (Math.PI * 2);
    phases[i] = hash11(i * 7.73) * Math.PI * 2;

    dummy.position.set(x, center.y + y, z);
    dummy.rotation.set(0, -theta, 0);
    dummy.scale.setScalar(1);
    dummy.updateMatrix();
    mesh.setMatrixAt(i, dummy.matrix);

    colorTmp.copy(warmColor).multiplyScalar(hdrBoost);
    mesh.setColorAt(i, colorTmp);
  }
  mesh.instanceMatrix.needsUpdate = true;
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;

  const waveStart = Number(cfg.extinction_start_frame ?? cfg.wave_start_frame ?? -1);
  const waveEnd = Number(cfg.extinction_end_frame ?? cfg.wave_end_frame ?? (waveStart >= 0 ? waveStart + 180 : -1));
  const relightStart = Number(cfg.relight_start_frame ?? -1);
  const relightEnd = Number(cfg.relight_end_frame ?? (relightStart >= 0 ? relightStart + 120 : -1));
  const visibleStart = Number(cfg.start_frame ?? 0);
  const visibleEnd = Number(cfg.end_frame ?? 1e9);

  return {
    object: mesh,
    update(frameIdx, timeSec) {
      const visible = frameIdx >= visibleStart && frameIdx <= visibleEnd;
      mesh.visible = visible;
      if (!visible) return;

      const waveProgress =
        waveStart >= 0 && waveEnd > waveStart
          ? clamp((frameIdx - waveStart) / (waveEnd - waveStart), 0, 1.15)
          : 0;
      const relightProgress =
        relightStart >= 0 && relightEnd > relightStart
          ? clamp((frameIdx - relightStart) / (relightEnd - relightStart), 0, 1.15)
          : 0;

      for (let i = 0; i < count; i++) {
        const px = basePositions[i * 3 + 0];
        const py = basePositions[i * 3 + 1];
        const pz = basePositions[i * 3 + 2];
        const phase = phases[i];

        const bob = Math.sin(timeSec * 1.4 + phase) * 0.12;
        const sway = Math.sin(timeSec * 0.9 + phase * 1.3) * 0.08;
        dummy.position.set(px, py + bob, pz);
        dummy.rotation.set(sway, phase, sway * 0.6);

        let lit = 1.0;
        if (waveStart >= 0 && frameIdx >= waveStart) {
          const order = angles[i];
          const extinguished = smoothstep(order - 0.04, order + 0.04, waveProgress);
          lit = 1.0 - extinguished;
        }
        if (relightStart >= 0 && frameIdx >= relightStart) {
          const order = angles[i];
          const relit = smoothstep(order - 0.04, order + 0.04, relightProgress);
          lit = Math.max(lit, relit);
        }

        const flicker = 0.88 + 0.12 * Math.sin(timeSec * 7.5 + phase * 3.1);
        const intensity = lit * flicker;

        dummy.scale.setScalar(0.85 + 0.15 * lit);
        dummy.updateMatrix();
        mesh.setMatrixAt(i, dummy.matrix);

        colorTmp.copy(darkColor).lerp(warmColor, intensity);
        if (intensity > 0.05) {
          colorTmp.multiplyScalar(1.0 + (hdrBoost - 1.0) * intensity);
        }
        mesh.setColorAt(i, colorTmp);
      }

      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    },
    dispose() {
      geo.dispose();
      mat.dispose();
    },
  };
}

/**
 * Native Three.js VFX Preset 2:
 * InstancedMesh rain streaks animated deterministically during the storm window.
 */
function buildRainStreaksVFX(cfg = {}) {
  const count = Math.max(1, Math.min(8000, Number(cfg.count ?? 2400)));
  const area = Number(cfg.area ?? 46);
  const height = Number(cfg.height ?? 34);
  const speed = Number(cfg.speed ?? 38);
  const slantX = Number(cfg.slant_x ?? 0.16);
  const slantZ = Number(cfg.slant_z ?? 0.06);
  const streakLength = Number(cfg.streak_length ?? 1.15);
  const startFrame = Number(cfg.start_frame ?? 0);
  const endFrame = Number(cfg.end_frame ?? 1e9);
  const fadeFrames = Number(cfg.fade_frames ?? 18);
  const baseOpacity = Number(cfg.opacity ?? 0.36);

  const geo = new THREE.BoxGeometry(0.018, streakLength, 0.018);
  const mat = new THREE.MeshBasicMaterial({
    color: new THREE.Color(cfg.color || '#c8dcff'),
    transparent: true,
    opacity: baseOpacity,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });

  const mesh = new THREE.InstancedMesh(geo, mat, count);
  mesh.name = 'V11_VFX_RainStreaks';
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.frustumCulled = false;

  const seeds = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) {
    seeds[i * 4 + 0] = (hash11(i * 1.13 + 1) - 0.5) * area;
    seeds[i * 4 + 1] = hash11(i * 2.71 + 3) * height;
    seeds[i * 4 + 2] = (hash11(i * 3.97 + 7) - 0.5) * area;
    seeds[i * 4 + 3] = 0.8 + hash11(i * 5.23 + 11) * 0.45;
  }

  const dummy = new THREE.Object3D();
  const tiltZ = -Math.atan2(slantX, 1);
  const tiltX = Math.atan2(slantZ, 1);

  return {
    object: mesh,
    update(frameIdx, timeSec, activeCamera) {
      if (frameIdx < startFrame || frameIdx > endFrame) {
        mesh.visible = false;
        return;
      }
      mesh.visible = true;

      const fadeIn = fadeFrames > 0 ? clamp((frameIdx - startFrame) / fadeFrames, 0, 1) : 1;
      const fadeOut = fadeFrames > 0 ? clamp((endFrame - frameIdx) / fadeFrames, 0, 1) : 1;
      mat.opacity = baseOpacity * Math.min(fadeIn, fadeOut);

      const anchorX = activeCamera ? activeCamera.position.x : 0;
      const anchorY = activeCamera ? activeCamera.position.y : 4;
      const anchorZ = activeCamera ? activeCamera.position.z : 0;

      for (let i = 0; i < count; i++) {
        const sx = seeds[i * 4 + 0];
        const sy = seeds[i * 4 + 1];
        const sz = seeds[i * 4 + 2];
        const sp = seeds[i * 4 + 3];

        const fall = (sy - timeSec * speed * sp) % height;
        const yWrapped = fall < 0 ? fall + height : fall;
        const x = anchorX + sx + (height - yWrapped) * slantX;
        const y = anchorY - height * 0.25 + yWrapped;
        const z = anchorZ + sz + (height - yWrapped) * slantZ;

        dummy.position.set(x, y, z);
        dummy.rotation.set(tiltX, 0, tiltZ);
        dummy.scale.set(1, sp, 1);
        dummy.updateMatrix();
        mesh.setMatrixAt(i, dummy.matrix);
      }
      mesh.instanceMatrix.needsUpdate = true;
    },
    dispose() {
      geo.dispose();
      mat.dispose();
    },
  };
}

/**
 * Native Three.js VFX Preset 3:
 * Multi-layered soft-alpha billowing cloud bank.
 */
function buildCloudBankVFX(cfg = {}) {
  const group = new THREE.Group();
  group.name = 'V11_VFX_CloudBank';

  const layerCount = Math.max(4, Math.min(48, Number(cfg.layers ?? 18)));
  const center = toVec3(cfg.center, [0, 12, -55]);
  const spreadX = Number(cfg.spread_x ?? 95);
  const spreadY = Number(cfg.spread_y ?? 16);
  const spreadZ = Number(cfg.spread_z ?? 24);
  const baseScale = Number(cfg.scale ?? 34);
  const baseOpacity = Number(cfg.opacity ?? 0.42);
  const driftSpeed = Number(cfg.drift_speed ?? 0.65);
  const startFrame = Number(cfg.start_frame ?? 0);
  const endFrame = Number(cfg.end_frame ?? 1e9);
  const fadeFrames = Number(cfg.fade_frames ?? 24);

  const cloudTex = createSoftCloudTexture(256);
  const tintColor = new THREE.Color(cfg.color || '#5e6b82');
  const planes = [];
  const sharedGeo = new THREE.PlaneGeometry(1, 1);

  for (let i = 0; i < layerCount; i++) {
    const mat = new THREE.MeshLambertMaterial({
      map: cloudTex,
      color: tintColor.clone().offsetHSL(0, 0, (hash11(i * 3.1) - 0.5) * 0.08),
      transparent: true,
      opacity: baseOpacity * (0.65 + hash11(i * 4.7) * 0.5),
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    const plane = new THREE.Mesh(sharedGeo, mat);
    const ox = (hash11(i * 1.9 + 2) - 0.5) * spreadX;
    const oy = (hash11(i * 2.3 + 5) - 0.5) * spreadY;
    const oz = (hash11(i * 3.7 + 9) - 0.5) * spreadZ;
    const sx = baseScale * (0.85 + hash11(i * 6.1) * 0.75);
    const sy = sx * (0.55 + hash11(i * 7.3) * 0.28);

    plane.position.set(center.x + ox, center.y + oy, center.z + oz);
    plane.scale.set(sx, sy, 1);
    plane.renderOrder = 2;
    group.add(plane);

    planes.push({
      mesh: plane,
      mat,
      baseX: center.x + ox,
      baseY: center.y + oy,
      baseZ: center.z + oz,
      baseOpacity: mat.opacity,
      phase: hash11(i * 9.13) * Math.PI * 2,
      speed: driftSpeed * (0.6 + hash11(i * 5.41) * 0.8),
    });
  }

  return {
    object: group,
    update(frameIdx, timeSec, activeCamera) {
      if (frameIdx < startFrame || frameIdx > endFrame) {
        group.visible = false;
        return;
      }
      group.visible = true;
      const fadeIn = fadeFrames > 0 ? clamp((frameIdx - startFrame) / fadeFrames, 0, 1) : 1;
      const fadeOut = fadeFrames > 0 ? clamp((endFrame - frameIdx) / fadeFrames, 0, 1) : 1;
      const fade = Math.min(fadeIn, fadeOut);

      for (const p of planes) {
        p.mesh.position.x = p.baseX + Math.sin(timeSec * 0.12 * p.speed + p.phase) * 4.5;
        p.mesh.position.y = p.baseY + Math.cos(timeSec * 0.09 * p.speed + p.phase) * 1.2;
        p.mat.opacity = p.baseOpacity * fade;
        if (activeCamera) {
          p.mesh.lookAt(activeCamera.position.x, p.mesh.position.y, activeCamera.position.z);
        }
      }
    },
    dispose() {
      sharedGeo.dispose();
      cloudTex.dispose();
      for (const p of planes) p.mat.dispose();
    },
  };
}

/**
 * Native Three.js VFX Preset 4:
 * Feathered additive rainbow prism light shafts.
 */
function buildRainbowPrismShaftsVFX(cfg = {}) {
  const group = new THREE.Group();
  group.name = 'V11_VFX_RainbowPrismShafts';

  const count = Math.max(1, Math.min(24, Number(cfg.count ?? 6)));
  const center = toVec3(cfg.center, [0, 14, -8]);
  const spread = Number(cfg.spread ?? 16);
  const length = Number(cfg.length ?? 28);
  const topRadius = Number(cfg.top_radius ?? 0.65);
  const bottomRadius = Number(cfg.bottom_radius ?? 3.6);
  const baseOpacity = Number(cfg.opacity ?? 0.28);
  const startFrame = Number(cfg.start_frame ?? 0);
  const endFrame = Number(cfg.end_frame ?? 1e9);
  const fadeFrames = Number(cfg.fade_frames ?? 24);

  const sharedGeo = new THREE.CylinderGeometry(topRadius, bottomRadius, length, 24, 1, true);
  const shafts = [];

  for (let i = 0; i < count; i++) {
    const uniforms = {
      uTime: { value: 0 },
      uOpacity: { value: baseOpacity },
      uHueOffset: { value: i / count },
    };

    const mat = new THREE.ShaderMaterial({
      uniforms,
      transparent: true,
      depthWrite: false,
      side: THREE.DoubleSide,
      blending: THREE.AdditiveBlending,
      vertexShader: /* glsl */ `
        varying vec2 vUv;
        varying vec3 vNormalView;
        varying vec3 vViewDir;
        void main() {
          vUv = uv;
          vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
          vNormalView = normalize(normalMatrix * normal);
          vViewDir = normalize(-mvPos.xyz);
          gl_Position = projectionMatrix * mvPos;
        }
      `,
      fragmentShader: /* glsl */ `
        uniform float uTime;
        uniform float uOpacity;
        uniform float uHueOffset;
        varying vec2 vUv;
        varying vec3 vNormalView;
        varying vec3 vViewDir;

        vec3 spectralColor(float t) {
          vec3 a = vec3(0.55, 0.55, 0.60);
          vec3 b = vec3(0.45, 0.45, 0.40);
          vec3 c = vec3(1.0, 1.0, 1.0);
          vec3 d = vec3(0.00, 0.33, 0.67);
          return a + b * cos(6.28318 * (c * t + d));
        }

        void main() {
          float endFade = smoothstep(0.0, 0.24, vUv.y) * smoothstep(1.0, 0.72, vUv.y);
          float edgeSoft = pow(abs(dot(normalize(vNormalView), normalize(vViewDir))), 1.65);
          float bands = 0.75 + 0.25 * sin(vUv.x * 18.8495 + uTime * 1.2 + uHueOffset * 6.2831);
          vec3 prism = spectralColor(fract(vUv.x * 1.2 + vUv.y * 0.35 + uHueOffset + uTime * 0.05));
          vec3 col = mix(vec3(1.0, 0.96, 0.88), prism, 0.68);
          float alpha = endFade * edgeSoft * bands * uOpacity;
          gl_FragColor = vec4(col, alpha);
        }
      `,
    });

    const mesh = new THREE.Mesh(sharedGeo, mat);
    const frac = count > 1 ? i / (count - 1) - 0.5 : 0;
    mesh.position.set(
      center.x + frac * spread,
      center.y + (hash11(i * 3.7) - 0.5) * 2.5,
      center.z + (hash11(i * 5.9) - 0.5) * 6.0
    );
    mesh.rotation.set(
      (hash11(i * 2.1) - 0.5) * 0.14,
      0,
      -0.22 + frac * 0.18
    );
    mesh.renderOrder = 4;
    group.add(mesh);
    shafts.push({ mesh, mat, uniforms });
  }

  return {
    object: group,
    update(frameIdx, timeSec) {
      if (frameIdx < startFrame || frameIdx > endFrame) {
        group.visible = false;
        return;
      }
      group.visible = true;
      const fadeIn = fadeFrames > 0 ? clamp((frameIdx - startFrame) / fadeFrames, 0, 1) : 1;
      const fadeOut = fadeFrames > 0 ? clamp((endFrame - frameIdx) / fadeFrames, 0, 1) : 1;
      const opacity = baseOpacity * Math.min(fadeIn, fadeOut);
      for (const s of shafts) {
        s.uniforms.uTime.value = timeSec;
        s.uniforms.uOpacity.value = opacity;
      }
    },
    dispose() {
      sharedGeo.dispose();
      for (const s of shafts) s.mat.dispose();
    },
  };
}

/**
 * Native Three.js VFX Preset 5:
 * Planar Reflector on hero mirror puddles.
 */
function buildMirrorPuddlesVFX(puddlesCfg, sceneRoot, renderWidth, renderHeight) {
  const group = new THREE.Group();
  group.name = 'V11_VFX_MirrorPuddles';
  const reflectors = [];

  const configs = Array.isArray(puddlesCfg)
    ? puddlesCfg
    : puddlesCfg && typeof puddlesCfg === 'object'
      ? [puddlesCfg]
      : [];

  const texW = Math.min(1024, Math.max(256, Math.round(renderWidth * 0.5)));
  const texH = Math.min(1024, Math.max(256, Math.round(renderHeight * 0.5)));

  const createReflectorAt = (geo, pos, rot, colorHex, startFrame, endFrame) => {
    const reflector = new Reflector(geo, {
      clipBias: 0.003,
      textureWidth: texW,
      textureHeight: texH,
      color: new THREE.Color(colorHex || '#7a8a99'),
    });
    reflector.position.copy(pos);
    reflector.rotation.copy(rot);
    reflector.name = `V11_MirrorPuddle_${reflectors.length}`;
    group.add(reflector);
    reflectors.push({ reflector, geo, startFrame, endFrame });
  };

  for (const cfg of configs) {
    if (cfg.enabled === false) continue;
    const startFrame = Number(cfg.start_frame ?? 0);
    const endFrame = Number(cfg.end_frame ?? 1e9);

    if (cfg.mesh_name && sceneRoot) {
      const target = sceneRoot.getObjectByName(cfg.mesh_name);
      if (target && target.isMesh) {
        const box = new THREE.Box3().setFromObject(target);
        const size = box.getSize(new THREE.Vector3());
        const center = box.getCenter(new THREE.Vector3());
        const geo = new THREE.CircleGeometry(Math.max(size.x, size.z) * 0.5, 40);
        createReflectorAt(
          geo,
          new THREE.Vector3(center.x, box.max.y + 0.012, center.z),
          new THREE.Euler(-Math.PI / 2, 0, 0),
          cfg.color,
          startFrame,
          endFrame
        );
        target.visible = false;
        continue;
      }
    }

    const pos = toVec3(cfg.position, [0, 0.02, 0]);
    const radius = Number(cfg.radius ?? 3.5);
    const geo =
      cfg.width && cfg.depth
        ? new THREE.PlaneGeometry(Number(cfg.width), Number(cfg.depth))
        : new THREE.CircleGeometry(radius, 40);
    createReflectorAt(
      geo,
      pos,
      new THREE.Euler(-Math.PI / 2, 0, 0),
      cfg.color,
      startFrame,
      endFrame
    );
  }

  if (reflectors.length === 0 && sceneRoot) {
    sceneRoot.traverse((obj) => {
      if (obj.isMesh && /mirror.?puddle/i.test(obj.name)) {
        const box = new THREE.Box3().setFromObject(obj);
        const size = box.getSize(new THREE.Vector3());
        const center = box.getCenter(new THREE.Vector3());
        const geo = new THREE.CircleGeometry(Math.max(size.x, size.z, 1.5) * 0.5, 40);
        createReflectorAt(
          geo,
          new THREE.Vector3(center.x, box.max.y + 0.012, center.z),
          new THREE.Euler(-Math.PI / 2, 0, 0),
          '#7a8a99',
          0,
          1e9
        );
        obj.visible = false;
      }
    });
  }

  return {
    object: group,
    update(frameIdx) {
      for (const r of reflectors) {
        r.reflector.visible = frameIdx >= r.startFrame && frameIdx <= r.endFrame;
      }
    },
    dispose() {
      for (const r of reflectors) {
        r.geo.dispose();
        r.reflector.dispose?.();
      }
    },
  };
}

/**
 * Factory creating the StudVerse V11.1 Cinema Engine instance.
 */
export function createCinemaEngine({
  canvas,
  width = 1080,
  height = 1920,
  enableAO = true,
} = {}) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    powerPreference: 'high-performance',
    preserveDrawingBuffer: true,
    alpha: false,
  });

  renderer.setPixelRatio(1);
  renderer.setSize(width, height, false);
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#141720');
  scene.fog = new THREE.FogExp2('#c9875a', 0.0045);
  if ('environmentIntensity' in scene) {
    scene.environmentIntensity = Math.min(0.55 * 0.45, 0.75);
  }

  const defaultCamera = new THREE.PerspectiveCamera(45, width / height, 0.1, 600);
  defaultCamera.position.set(0, 4.5, 14);
  defaultCamera.lookAt(0, 2.2, 0);
  let activeCamera = defaultCamera;

  // Sky dome with warm dusk gradient blending
  const skyDome = createSkyDome();
  scene.add(skyDome.mesh);

  // V11.1 calibrated hemisphere fill light
  const hemiLight = new THREE.HemisphereLight('#ffe2c2', '#34415a', 0.40);
  scene.add(hemiLight);

  // V11.1 calibrated fallback directional key light (replaced by built-in CSM during init)
  const fallbackSun = new THREE.DirectionalLight('#ffd59e', 1.65);
  fallbackSun.position.set(-40, 52, -30);
  fallbackSun.castShadow = true;
  fallbackSun.shadow.mapSize.set(2048, 2048);
  fallbackSun.shadow.camera.near = 1;
  fallbackSun.shadow.camera.far = 220;
  const d = 75;
  fallbackSun.shadow.camera.left = -d;
  fallbackSun.shadow.camera.right = d;
  fallbackSun.shadow.camera.top = d;
  fallbackSun.shadow.camera.bottom = -d;
  fallbackSun.shadow.bias = -0.00045;
  fallbackSun.shadow.normalBias = 0.03;
  scene.add(fallbackSun);

  const pmremGenerator = new THREE.PMREMGenerator(renderer);
  pmremGenerator.compileEquirectangularShader();

  const gltfLoader = new GLTFLoader();
  const exrLoader = new EXRLoader();

  // HDR HalfFloat EffectComposer -> RenderPass -> [N8AOPass] -> Safe UnrealBloomPass -> OutputPass
  const renderTarget = new THREE.WebGLRenderTarget(width, height, {
    type: THREE.HalfFloatType,
    samples: 4,
  });
  const composer = new EffectComposer(renderer, renderTarget);
  const renderPass = new RenderPass(scene, activeCamera);
  composer.addPass(renderPass);

  // V11.1 calibrated subtle bloom (never blows frames to white)
  const bloomPass = new UnrealBloomPass(
    new THREE.Vector2(width, height),
    0.08, // strength
    0.25, // radius
    1.9   // threshold
  );
  const outputPass = new OutputPass();

  let n8aoPass = null;
  let csm = null;
  let manifest = null;
  let gltfScene = null;
  let mixer = null;
  let glbCameras = new Map();
  let faceMaterials = new Map(); // material/mesh/char key -> { material, texture, mesh, isFaceDecal }
  let hdriCache = new Map();     // url -> { env: PMREM texture (lighting), bg: raw 2K equirect EXR (sharp backdrop) }
  let vfxSystems = [];

  let fps = 30;
  let totalFrames = 1;
  let currentWidth = width;
  let currentHeight = height;
  let currentActId = null;
  let activeHdriUrl = null;
  let lastRenderInfo = { frame: 0, time: 0, camera: 'default', act: 1 };

  function getGpuInfo() {
    const gl = renderer.getContext();
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    const vendor = dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR);
    const gpuRenderer = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
    const rendererStr = String(gpuRenderer || 'Unknown');
    const isSwiftShader = /swiftshader|llvmpipe|software|microsoft basic render/i.test(rendererStr);
    return {
      vendor: String(vendor || 'Unknown'),
      renderer: rendererStr,
      webglVersion: String(gl.getParameter(gl.VERSION) || 'WebGL2'),
      isSwiftShader,
      maxTextureSize: gl.getParameter(gl.MAX_TEXTURE_SIZE),
    };
  }

  async function loadHdriTexture(url) {
    if (!url) return null;
    if (hdriCache.has(url)) return hdriCache.get(url);
    try {
      const rawTex = await exrLoader.loadAsync(url);
      rawTex.mapping = THREE.EquirectangularReflectionMapping;
      const pmremRT = pmremGenerator.fromEquirectangular(rawTex);
      const entry = { env: pmremRT.texture, bg: rawTex };      // raw EXR kept for a razor-sharp background
      hdriCache.set(url, entry);
      return entry;
    } catch (err) {
      console.warn(`[V11.1 Engine] Failed to load EXR HDRI (${url}):`, err?.message || err);
      hdriCache.set(url, null);
      return null;
    }
  }

  function indexSceneObjects(root) {
    glbCameras.clear();
    faceMaterials.clear();

    root.traverse((obj) => {
      if (obj.isCamera) {
        glbCameras.set(obj.name, obj);
      }

      // V11.1 Three.js-owned lighting rig safety:
      // Disable any residual GLB DirectionalLights (never double-sun),
      // and radiometrically cap residual PointLight / SpotLight candela.
      if (obj.isDirectionalLight) {
        obj.visible = false;
        obj.intensity = 0;
      } else if ((obj.isPointLight || obj.isSpotLight) && !obj.userData.v11Radiometric) {
        obj.intensity = Math.min((obj.intensity / 683) * 0.12, 12.0);
        obj.userData.v11Radiometric = true;
      }

      if (obj.isMesh) {
        const isSkyOrVfx = /sky|vfx|fog|cloud|prism|beam|facedecal|rain/i.test(obj.name);   // rain never casts shadows
        if (!isSkyOrVfx) {
          obj.castShadow = true;
          obj.receiveShadow = true;
        }
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const mat of mats) {
          if (!mat) continue;

          // Safe HDR emissive clamp so bloom never blows out
          if (mat.emissiveIntensity != null) {
            mat.emissiveIntensity = Math.min(Number(mat.emissiveIntensity), 2.2);
          }

          if (csm && typeof csm.setupMaterial === 'function') {
            try {
              csm.setupMaterial(mat);
            } catch {
              // Ignore custom shaders not compatible with CSM
            }
          }

          const isV11FaceDecal = /^FaceDecalMat_/i.test(mat.name || '') || /^FaceDecal_/i.test(obj.name || '');
          const isFaceMat =
            isV11FaceDecal ||
            /face.?atlas|face.?decal|roblox.?face/i.test(mat.name || '') ||
            /face.?atlas|face.?plate|head.?face/i.test(obj.name || '');

          if (isFaceMat && mat.map) {
            // GLTFLoader dedupes the shared atlas into ONE Texture; per-character UV offsets would overwrite each other.
            // Clone per material (image source stays shared) so every character snaps independently.
            if (!mat.userData.v11OwnFaceMap) {
              mat.map = mat.map.clone();
              mat.userData.v11OwnFaceMap = true;
            }
            // V11.1 glTF-native FaceDecal material & texture configuration
            mat.map.colorSpace = THREE.SRGBColorSpace;
            mat.map.flipY = false;
            mat.map.magFilter = THREE.NearestFilter;
            mat.map.minFilter = THREE.LinearFilter;
            mat.map.generateMipmaps = false;
            mat.map.wrapS = THREE.ClampToEdgeWrapping;
            mat.map.wrapT = THREE.ClampToEdgeWrapping;
            mat.map.needsUpdate = true;

            if (isV11FaceDecal) {
              mat.transparent = true;
              mat.depthWrite = false;
              mat.polygonOffset = true;
              mat.polygonOffsetFactor = -1;
              mat.polygonOffsetUnits = -1;
              mat.needsUpdate = true;
              obj.castShadow = false;
            }

            const entry = {
              material: mat,
              texture: mat.map,
              mesh: obj,
              isFaceDecal: isV11FaceDecal,
            };
            if (mat.name) {
              faceMaterials.set(mat.name, entry);
              const strippedMat = mat.name.replace(/^FaceDecalMat_/i, '');
              if (strippedMat && !faceMaterials.has(strippedMat)) {
                faceMaterials.set(strippedMat, entry);
              }
            }
            if (obj.name) {
              faceMaterials.set(obj.name, entry);
              const strippedObj = obj.name.replace(/^FaceDecal_/i, '');
              if (strippedObj && !faceMaterials.has(strippedObj)) {
                faceMaterials.set(strippedObj, entry);
              }
            }
            if (obj.parent?.name && !faceMaterials.has(obj.parent.name)) {
              faceMaterials.set(obj.parent.name, entry);
            }
          }
        }
      }
    });
  }

  function findFaceEntry(track) {
    const candidates = [
      track.material_name,
      track.mesh_name,
      track.character ? `FaceDecalMat_${track.character}` : null,
      track.character,
      track.character_id,
      track.target,
    ].filter(Boolean);

    for (const key of candidates) {
      if (faceMaterials.has(key)) return faceMaterials.get(key);
      const lower = String(key).toLowerCase();
      for (const [k, v] of faceMaterials.entries()) {
        if (k.toLowerCase() === lower || k.toLowerCase().includes(lower)) {
          return v;
        }
      }
    }
    return null;
  }

  function applyCameraCut(frameIdx) {
    const cuts = manifest?.camera_cuts || manifest?.cameras || [];
    if (!Array.isArray(cuts) || cuts.length === 0) {
      if (glbCameras.size > 0) {
        const first = glbCameras.values().next().value;
        syncActiveCameraFromObject(first);
        return first.name || 'glb_camera';
      }
      return 'default';
    }

    let chosen = cuts[0];
    for (const cut of cuts) {
      const start = Number(cut.start_frame ?? cut.frame ?? 0);
      const end = Number(cut.end_frame ?? 1e9);
      if (frameIdx >= start && frameIdx <= end) {
        chosen = cut;
      }
    }

    const aspect = currentWidth / currentHeight;
    const camName = chosen.camera_name || chosen.camera || chosen.name || 'default';
    const glbCam = glbCameras.get(camName);

    if (glbCam) {
      syncActiveCameraFromObject(glbCam, chosen);
    } else {
      activeCamera = defaultCamera;
      if (chosen.position) {
        activeCamera.position.copy(toVec3(chosen.position));
      }
      if (chosen.quaternion && Array.isArray(chosen.quaternion) && chosen.quaternion.length >= 4) {
        activeCamera.quaternion.set(
          Number(chosen.quaternion[0]),
          Number(chosen.quaternion[1]),
          Number(chosen.quaternion[2]),
          Number(chosen.quaternion[3])
        );
      } else if (chosen.target || chosen.look_at) {
        activeCamera.lookAt(toVec3(chosen.target || chosen.look_at));
      } else if (chosen.rotation) {
        const r = toVec3(chosen.rotation);
        activeCamera.rotation.set(r.x, r.y, r.z);
      }

      if (chosen.fov != null) {
        activeCamera.fov = Number(chosen.fov);
      } else if (chosen.focal_length_mm != null || chosen.lens_mm != null) {
        activeCamera.fov = blenderLensToVerticalFov(
          chosen.focal_length_mm ?? chosen.lens_mm,
          aspect,
          chosen.sensor_width_mm ?? 36,
          chosen.sensor_height_mm ?? 24,
          chosen.sensor_fit || 'AUTO'
        );
      }
      activeCamera.aspect = aspect;
      activeCamera.updateProjectionMatrix();
      activeCamera.updateMatrixWorld(true);
    }

    renderPass.camera = activeCamera;
    if (n8aoPass) n8aoPass.camera = activeCamera;
    if (csm) csm.camera = activeCamera;
    return camName;
  }

  function syncActiveCameraFromObject(srcCam, cutOverride = null) {
    const aspect = currentWidth / currentHeight;
    srcCam.updateMatrixWorld(true);
    defaultCamera.position.setFromMatrixPosition(srcCam.matrixWorld);
    defaultCamera.quaternion.setFromRotationMatrix(srcCam.matrixWorld);

    if (cutOverride?.fov != null) {
      defaultCamera.fov = Number(cutOverride.fov);
    } else if (cutOverride?.focal_length_mm != null || cutOverride?.lens_mm != null) {
      defaultCamera.fov = blenderLensToVerticalFov(
        cutOverride.focal_length_mm ?? cutOverride.lens_mm,
        aspect,
        cutOverride.sensor_width_mm ?? 36,
        cutOverride.sensor_height_mm ?? 24,
        cutOverride.sensor_fit || 'AUTO'
      );
    } else if (srcCam.isPerspectiveCamera && srcCam.fov) {
      defaultCamera.fov = srcCam.fov;
    }

    defaultCamera.near = srcCam.near || 0.1;
    defaultCamera.far = Math.max(srcCam.far || 500, 500);
    defaultCamera.aspect = aspect;
    defaultCamera.updateProjectionMatrix();
    defaultCamera.updateMatrixWorld(true);
    activeCamera = defaultCamera;
  }

  /**
   * CONSTANT UV offset snapping for V11.1 `FaceDecalMat_*` and legacy FaceAtlas decals.
   * For glTF-native `FaceDecalMat_*` (mesh UVs pre-mapped to cell (0,0) with flipY=false),
   * `map.offset.set(col / cols, row / rows)` lands cleanly on the exact atlas cell.
   */
  function applyFaceTracks(frameIdx) {
    const tracks = manifest?.face_tracks;
    if (!tracks) return;

    const trackList = Array.isArray(tracks)
      ? tracks
      : Object.entries(tracks).map(([character, keys]) => ({ character, keyframes: keys }));

    for (const track of trackList) {
      const entry = findFaceEntry(track);
      if (!entry || !entry.texture) continue;

      const keyframes = track.keyframes || track.keys || track.events || [];
      if (!Array.isArray(keyframes) || keyframes.length === 0) continue;

      // CONSTANT step evaluation: latest keyframe with frame <= frameIdx
      let activeKey = keyframes[0];
      for (const kf of keyframes) {
        const f = Number(kf.frame ?? kf.start_frame ?? 0);
        if (f <= frameIdx) {
          activeKey = kf;
        } else {
          break;
        }
      }

      const cols = Math.max(1, Number(activeKey.cols ?? track.cols ?? 8));
      const rows = Math.max(1, Number(activeKey.rows ?? track.rows ?? 6));
      const tex = entry.texture;

      if (entry.isFaceDecal || track.mode === 'decal_offset') {
        tex.repeat.set(1, 1);
        if (activeKey.col != null && activeKey.row != null) {
          tex.offset.set(Number(activeKey.col) / cols, Number(activeKey.row) / rows);
        } else if (activeKey.u_offset != null && activeKey.v_offset != null) {
          tex.offset.set(Number(activeKey.u_offset), Number(activeKey.v_offset));
        }
      } else if (activeKey.u != null && activeKey.v != null) {
        tex.offset.set(Number(activeKey.u), Number(activeKey.v));
      } else if (activeKey.uv && Array.isArray(activeKey.uv)) {
        tex.offset.set(Number(activeKey.uv[0]), Number(activeKey.uv[1]));
      } else if (activeKey.col != null && activeKey.row != null) {
        tex.repeat.set(1 / cols, 1 / rows);
        tex.offset.set(Number(activeKey.col) / cols, Number(activeKey.row) / rows);
      }

      if (activeKey.repeat && Array.isArray(activeKey.repeat)) {
        tex.repeat.set(Number(activeKey.repeat[0]), Number(activeKey.repeat[1]));
      }
      tex.needsUpdate = true;
    }
  }

  /**
   * Apply Act 1/2/3 HDRI swap, calibrated environmentIntensity, AgX exposure,
   * FogExp2, key_light, and sky dome palette.
   */
  function applyWorldTracks(frameIdx) {
    const tracks = manifest?.world_tracks || manifest?.acts || [];
    if (!Array.isArray(tracks) || tracks.length === 0) return 1;

    let activeTrack = tracks[0];
    for (const wt of tracks) {
      const start = Number(wt.start_frame ?? wt.frame ?? 0);
      if (frameIdx >= start) {
        activeTrack = wt;
      }
    }

    const actId = activeTrack.act ?? activeTrack.name ?? 1;
    const hdriUrl = resolveAssetUrl(activeTrack.hdri_path || activeTrack.hdri || activeTrack.exr || '');
    if (hdriUrl && hdriUrl !== activeHdriUrl && hdriCache.has(hdriUrl)) {
      const hdri = hdriCache.get(hdriUrl);
      if (hdri) {
        scene.environment = hdri.env;
        if (activeTrack.use_hdri_background !== false) {   // match Blender's HDRI backdrop by default
          scene.background = hdri.bg;
          scene.backgroundBlurriness = 0.0;
          skyDome.mesh.visible = false;
        }
      }
      activeHdriUrl = hdriUrl;
    }

    // V11.1 calibrated PMREM environmentIntensity cap
    if ('environmentIntensity' in scene) {
      const rawEnv = Number(activeTrack.env_intensity ?? activeTrack.bg_strength ?? 0.55);
      scene.environmentIntensity = Math.min(rawEnv * 0.45, 0.75);
    }

    // V11.1 calibrated AgX exposure: 2^exposure_ev clamped to [0.5, 1.6]
    const exposureEv = Number(activeTrack.exposure_ev ?? activeTrack.exposure ?? 0.0);
    renderer.toneMappingExposure = clamp(Math.pow(2, exposureEv), 0.5, 1.6);

    // FogExp2 updates
    if (activeTrack.fog_color || activeTrack.fog_density != null) {
      if (!(scene.fog instanceof THREE.FogExp2)) {
        scene.fog = new THREE.FogExp2('#c9875a', 0.0045);
      }
      if (activeTrack.fog_color) scene.fog.color.set(activeTrack.fog_color);
      if (activeTrack.fog_density != null) scene.fog.density = Number(activeTrack.fog_density);
    }

    // Sky dome gradient palette
    if (activeTrack.sky_zenith) skyDome.uniforms.uZenithColor.value.set(activeTrack.sky_zenith);
    if (activeTrack.sky_mid) skyDome.uniforms.uMidColor.value.set(activeTrack.sky_mid);
    if (activeTrack.sky_horizon) skyDome.uniforms.uHorizonColor.value.set(activeTrack.sky_horizon);
    if (activeTrack.sky_nadir) skyDome.uniforms.uNadirColor.value.set(activeTrack.sky_nadir);
    if (activeTrack.sun_glow_color) skyDome.uniforms.uSunGlowColor.value.set(activeTrack.sun_glow_color);
    if (activeTrack.sun_glow_strength != null) {
      skyDome.uniforms.uSunGlowStrength.value = Number(activeTrack.sun_glow_strength);
    }

    // Key light warmth & direction (supports V11.1 `key_light` object or flat fields)
    const kl = activeTrack.key_light || {};
    const keyColorRaw = kl.color ?? activeTrack.key_light_color;
    const keyIntensityRaw = kl.intensity ?? activeTrack.key_light_intensity;
    const keyDirRaw = kl.direction ?? activeTrack.key_light_direction;

    const keyColor = keyColorRaw ? new THREE.Color(keyColorRaw) : null;
    const keyIntensity = keyIntensityRaw != null ? clamp(Number(keyIntensityRaw), 0.4, 2.4) : null;
    const keyDir = keyDirRaw ? toVec3(keyDirRaw).normalize() : null;

    if (csm && Array.isArray(csm.lights)) {
      if (keyDir) csm.lightDirection.copy(keyDir);
      for (const l of csm.lights) {
        if (keyColor) l.color.copy(keyColor);
        if (keyIntensity != null) l.intensity = keyIntensity;
      }
    } else {
      if (keyColor) fallbackSun.color.copy(keyColor);
      if (keyIntensity != null) fallbackSun.intensity = keyIntensity;
      if (keyDir) fallbackSun.position.copy(keyDir).multiplyScalar(-80);
    }

    if (keyDir) {
      skyDome.uniforms.uSunDirection.value.copy(keyDir).negate().normalize();
    }

    if (activeTrack.bloom_strength != null) {
      bloomPass.strength = clamp(Number(activeTrack.bloom_strength), 0.0, 0.25);
    }
    if (activeTrack.bloom_threshold != null) {
      bloomPass.threshold = Math.max(1.2, Number(activeTrack.bloom_threshold));
    }
    if (activeTrack.bloom_radius != null) {
      bloomPass.radius = clamp(Number(activeTrack.bloom_radius), 0.05, 0.6);
    }

    currentActId = actId;
    return actId;
  }

  function setupVFXFromManifest() {
    for (const vfx of vfxSystems) {
      scene.remove(vfx.object);
      vfx.dispose?.();
    }
    vfxSystems = [];

    const vfxCfg = manifest?.vfx_tracks || manifest?.vfx || {};
    const glbHasRing = Boolean(gltfScene && gltfScene.getObjectByName('LanternRing'));
    if (vfxCfg.lantern_ring && vfxCfg.lantern_ring.enabled === true && !glbHasRing) {
      const sys = buildLanternRingVFX(vfxCfg.lantern_ring);
      scene.add(sys.object);
      vfxSystems.push(sys);
    }
    if (vfxCfg.rain_streaks && vfxCfg.rain_streaks.enabled !== false) {
      const sys = buildRainStreaksVFX(vfxCfg.rain_streaks);
      scene.add(sys.object);
      vfxSystems.push(sys);
    }
    if (vfxCfg.cloud_bank && vfxCfg.cloud_bank.enabled !== false) {
      const sys = buildCloudBankVFX(vfxCfg.cloud_bank);
      scene.add(sys.object);
      vfxSystems.push(sys);
    }
    if (vfxCfg.rainbow_prism_shafts && vfxCfg.rainbow_prism_shafts.enabled !== false) {
      const sys = buildRainbowPrismShaftsVFX(vfxCfg.rainbow_prism_shafts);
      scene.add(sys.object);
      vfxSystems.push(sys);
    }

    const puddlesSys = buildMirrorPuddlesVFX(
      vfxCfg.mirror_puddles,
      gltfScene,
      currentWidth,
      currentHeight
    );
    if (puddlesSys.object.children.length > 0) {
      scene.add(puddlesSys.object);
      vfxSystems.push(puddlesSys);
    }
  }

  async function init({ manifestUrl = '/export/v11_manifest.json', glbUrl } = {}) {
    // 1. Load v11_manifest.json
    try {
      const res = await fetch(manifestUrl);
      if (res.ok) {
        manifest = await res.json();
      } else {
        console.warn(`[V11.1 Engine] Manifest ${manifestUrl} returned ${res.status}; using defaults.`);
        manifest = {};
      }
    } catch (err) {
      console.warn(`[V11.1 Engine] Could not fetch manifest (${manifestUrl}):`, err?.message || err);
      manifest = {};
    }

    fps = Number(manifest.fps ?? manifest.timeline?.fps ?? 30);
    const frameStart = Number(manifest.frame_start ?? manifest.timeline?.frame_start ?? 0);
    const frameEnd = Number(manifest.frame_end ?? manifest.timeline?.frame_end ?? 0);
    totalFrames = Number(
      manifest.total_frames ??
      manifest.timeline?.total_frames ??
      (frameEnd > frameStart ? frameEnd - frameStart + 1 : 300)
    );

    // 2. Setup built-in Three.js CSM (`three/addons/csm/CSM.js`) calibrated at intensity 1.65
    const CSMClass = await loadCSMClass();
    if (CSMClass) {
      try {
        const keyLight = manifest.key_light || {};
        csm = new CSMClass({
          maxFar: Number(manifest.csm?.max_far ?? 180),
          cascades: Number(manifest.csm?.cascades ?? 3),
          mode: manifest.csm?.mode || 'practical',
          parent: scene,
          shadowMapSize: Number(manifest.csm?.shadow_map_size ?? 2048),
          lightDirection: toVec3(
            manifest.csm?.light_direction ?? keyLight.direction,
            [-0.55, -0.78, -0.35]
          ).normalize(),
          lightIntensity: Number(manifest.csm?.light_intensity ?? keyLight.intensity ?? 1.65),
          lightColor: new THREE.Color(manifest.csm?.light_color || keyLight.color || '#ffd59e'),
          camera: activeCamera,
          shadowBias: -0.0004,
        });
        csm.fade = true;
        // normal-offset bias: stops self-shadow acne bands on bevelled R6 parts (Blender showed none)
        for (const l of csm.lights) l.shadow.normalBias = 0.04;
        fallbackSun.visible = false;
      } catch (err) {
        console.warn('[V11.1 Engine] Built-in CSM init failed, using 2048px DirectionalLight:', err?.message || err);
        csm = null;
        fallbackSun.visible = true;
      }
    }

    // 3. Post-Processing stack: RenderPass -> [optional N8AO] -> Subtle UnrealBloomPass -> OutputPass
    if (enableAO && manifest.post?.enable_ao !== false) {
      const N8AOClass = await loadN8AOClass();
      if (N8AOClass) {
        try {
          n8aoPass = new N8AOClass(scene, activeCamera, currentWidth, currentHeight);
          if (n8aoPass.configuration) {
            n8aoPass.configuration.aoRadius = Number(manifest.post?.ao_radius ?? 1.8);
            n8aoPass.configuration.distanceFalloff = 1.0;
            n8aoPass.configuration.intensity = Number(manifest.post?.ao_intensity ?? 1.6);
            n8aoPass.configuration.halfRes = Boolean(manifest.post?.ao_half_res ?? true);
          }
          composer.addPass(n8aoPass);
        } catch (err) {
          console.warn('[V11.1 Engine] N8AO pass skipped:', err?.message || err);
          n8aoPass = null;
        }
      }
    }
    composer.addPass(bloomPass);
    composer.addPass(outputPass);

    // 4. Preload all 2K EXR HDRIs referenced by manifest / world_tracks
    const worldTracks = manifest.world_tracks || manifest.acts || [];
    const hdriUrls = new Set();
    if (manifest.hdri_path || manifest.hdri) {
      hdriUrls.add(resolveAssetUrl(manifest.hdri_path || manifest.hdri));
    }
    for (const wt of worldTracks) {
      const u = resolveAssetUrl(wt.hdri_path || wt.hdri || wt.exr || '');
      if (u) hdriUrls.add(u);
    }
    await Promise.all([...hdriUrls].map((u) => loadHdriTexture(u)));
    if (hdriUrls.size > 0) {
      const firstUrl = [...hdriUrls][0];
      const firstHdri = hdriCache.get(firstUrl);
      if (firstHdri) {
        scene.environment = firstHdri.env;
        activeHdriUrl = firstUrl;
        // per-frame track code skips an already-active HDRI, so the Blender-matching backdrop must be set here too
        scene.background = firstHdri.bg;
        scene.backgroundBlurriness = 0.0;
        skyDome.mesh.visible = false;
      }
    }

    // 5. Load GLB (honors `manifest.glb_file` or `manifest.glb`)
    const targetGlb = glbUrl || resolveAssetUrl(manifest.glb_file || manifest.glb || 'scene_v11.glb', '/export/');
    try {
      const gltf = await gltfLoader.loadAsync(targetGlb);
      gltfScene = gltf.scene;
      scene.add(gltfScene);
      indexSceneObjects(gltfScene);

      if (gltf.animations && gltf.animations.length > 0) {
        mixer = new THREE.AnimationMixer(gltfScene);
        for (const clip of gltf.animations) {
          const action = mixer.clipAction(clip);
          action.clampWhenFinished = true;
          action.play();
        }
      }
    } catch (err) {
      console.warn(`[V11.1 Engine] Could not load GLB (${targetGlb}):`, err?.message || err);
    }

    // 6. Build native Three.js VFX presets
    setupVFXFromManifest();

    // Prime frame 0 so shaders compile before timing starts
    renderFrame(0);

    return {
      totalFrames,
      fps,
      width: currentWidth,
      height: currentHeight,
      gpuInfo: getGpuInfo(),
      hasCSM: Boolean(csm),
      hasN8AO: Boolean(n8aoPass),
      cameras: [...glbCameras.keys()],
      vfxCount: vfxSystems.length,
    };
  }

  function resize(w, h) {
    currentWidth = Math.max(16, Math.round(w));
    currentHeight = Math.max(16, Math.round(h));
    renderer.setSize(currentWidth, currentHeight, false);
    composer.setSize(currentWidth, currentHeight);
    bloomPass.setSize(currentWidth, currentHeight);
    if (n8aoPass && typeof n8aoPass.setSize === 'function') {
      n8aoPass.setSize(currentWidth, currentHeight);
    }
    activeCamera.aspect = currentWidth / currentHeight;
    activeCamera.updateProjectionMatrix();
    if (csm && typeof csm.updateFrustums === 'function') {
      csm.updateFrustums();
    }
  }

  /**
   * Exact deterministic frame stepping (never relies on requestAnimationFrame drift).
   */
  function renderFrame(frameIdx) {
    const idx = Math.max(0, Math.round(Number(frameIdx) || 0));
    const timeSec = idx / fps;

    // 1. Deterministic AnimationMixer evaluation
    if (mixer) {
      mixer.setTime(timeSec);
    }
    scene.updateMatrixWorld(true);

    // 2. Camera cuts + FOV
    const camName = applyCameraCut(idx);

    // 3. CONSTANT FaceDecal / FaceAtlas UV snaps
    applyFaceTracks(idx);

    // 4. Act 1/2/3 world tracks (HDRI, env_intensity, exposure_ev, FogExp2, key_light, sky dome)
    const actId = applyWorldTracks(idx);

    // Keep sky dome centered on active camera so horizon never clips
    skyDome.mesh.position.copy(activeCamera.position);

    // 5. Update native Three.js VFX presets
    for (const vfx of vfxSystems) {
      vfx.update(idx, timeSec, activeCamera);
    }

    // 6. Update Cascaded Shadow Maps for current camera frustum
    if (csm && typeof csm.update === 'function') {
      csm.update();
    }

    // 7. Render through AgX EffectComposer
    composer.render();

    lastRenderInfo = { frame: idx, time: timeSec, camera: camName, act: actId };
    return lastRenderInfo;
  }

  function captureFrame(format = 'jpeg', quality = 0.96) {
    const mime = format === 'png' ? 'image/png' : 'image/jpeg';
    const dataUrl = canvas.toDataURL(mime, quality);
    const commaIdx = dataUrl.indexOf(',');
    return commaIdx >= 0 ? dataUrl.slice(commaIdx + 1) : dataUrl;
  }

  return {
    init,
    renderFrame,
    resize,
    captureFrame,
    getGpuInfo,
    getManifest: () => manifest,
    getState: () => ({ ...lastRenderInfo, totalFrames, fps, width: currentWidth, height: currentHeight }),
  };
}
