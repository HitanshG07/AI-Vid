// Post chain:
//   N8AOPass (renders the MSAA beauty itself + AO; it always samples its own beauty target, so a separate
//   RenderPass in front of it would be wasted work) -> NaN guard -> Bokeh DoF -> Bloom
//   -> ClampedGrading (max(vec3(0), c) only) -> OutputPass (ACES + sRGB, applied once) -> Finish (glitch + captions, display space)
import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { BokehPass } from 'three/examples/jsm/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { N8AOPass } from 'n8ao';

const VERT = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }';

// Linear clamp only. No tone mapping in here: OutputPass owns ACES + sRGB.
export const ClampShader = {
  name: 'ClampedGradingShader',
  uniforms: { tDiffuse: { value: null } },
  vertexShader: VERT,
  fragmentShader: `uniform sampler2D tDiffuse; varying vec2 vUv;
    void main(){ vec4 c = texture2D(tDiffuse, vUv);
      if (any(isnan(c)) || any(isinf(c))) c = vec4(0.0, 0.0, 0.0, 1.0);
      gl_FragColor = vec4(max(vec3(0.0), c.rgb), clamp(c.a, 0.0, 1.0)); }`,
};

// Display-space finish: optional CRT glitch beat, then the caption overlay on top (never glitched).
const FinishShader = {
  name: 'FinishShader',
  uniforms: { tDiffuse: { value: null }, tOverlay: { value: null }, uGlitch: { value: 0 }, uTime: { value: 0 }, uRes: { value: new THREE.Vector2(1440, 2560) } },
  vertexShader: VERT,
  fragmentShader: `uniform sampler2D tDiffuse, tOverlay; uniform float uGlitch, uTime; uniform vec2 uRes; varying vec2 vUv;
    float h(float n){ return fract(sin(n) * 43758.5453); }
    void main(){
      vec2 uv = vUv;
      if (uGlitch > 0.0) {
        float band = floor(uv.y * 48.0);
        uv.x += (h(band + floor(uTime * 24.0)) - 0.5) * 0.03 * uGlitch * step(0.7, h(band * 1.7 + floor(uTime * 12.0)));
      }
      float s = 0.004 * uGlitch;
      vec3 c = vec3(texture2D(tDiffuse, uv + vec2(s, 0.0)).r, texture2D(tDiffuse, uv).g, texture2D(tDiffuse, uv - vec2(s, 0.0)).b);
      c *= 1.0 - uGlitch * 0.18 * (0.5 + 0.5 * sin(vUv.y * uRes.y * 1.6));
      vec4 o = texture2D(tOverlay, vUv);
      // +-0.5 LSB ordered noise: breaks 8-bit banding in smooth sky gradients after tone mapping.
      c += (h(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) - 0.5) / 255.0;
      gl_FragColor = vec4(mix(c, o.rgb, o.a), 1.0);
    }`,
};

const APERTURE = 0.0021, BLUR_PER_BOKEH = 0.0024;

export function createPost(renderer, scene, camera, { width, height, bloom, overlay }) {
  const rt = new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, samples: 4 });
  const composer = new EffectComposer(renderer, rt);
  composer.setPixelRatio(1);
  composer.setSize(width, height);
  const ao = new N8AOPass(scene, camera, width, height);
  Object.assign(ao.configuration, { aoRadius: 1.4, intensity: 1.8, distanceFalloff: 1.0, halfRes: false, gammaCorrection: false, autoRenderBeauty: true, aoSamples: 16, denoiseSamples: 8, denoiseRadius: 10 });
  ao.beautyRenderTarget.samples = 4; // MSAA on the beauty (depth is resolved for the AO + DoF)
  const bokeh = new BokehPass(scene, camera, { focus: 3, aperture: APERTURE, maxblur: 0.008 });
  const bloomPass = new UnrealBloomPass(new THREE.Vector2(width, height), bloom?.strength ?? 0, bloom?.radius ?? 0, bloom?.threshold ?? 1);
  bloomPass.enabled = !!bloom?.enabled;
  const finish = new ShaderPass(FinishShader);
  finish.uniforms.tOverlay.value = overlay;
  finish.uniforms.uRes.value.set(width, height);
  const passes = [ao, new ShaderPass(ClampShader), bokeh, bloomPass, new ShaderPass(ClampShader), new OutputPass(), finish];
  passes.forEach((p) => composer.addPass(p));
  assertNoBannedEffects(passes);
  return {
    composer, ao,
    setDof(focus, bokehScale) {
      bokeh.uniforms.focus.value = focus;
      bokeh.uniforms.maxblur.value = (bokehScale ?? 0) * BLUR_PER_BOKEH;
      bokeh.enabled = (bokehScale ?? 0) > 0;
    },
    setFinish(glitch, time) { finish.uniforms.uGlitch.value = glitch; finish.uniforms.uTime.value = time; },
    render() { composer.render(); },
    dispose() { disposeOwned(ao); passes.forEach((p) => p !== ao && p.dispose?.()); composer.dispose(); rt.dispose(); },
  };
}

export function assertNoBannedEffects(passes) {
  for (const p of passes) {
    const n = `${p.constructor?.name} ${p.material?.name ?? ''} ${p.uniforms ? Object.keys(p.uniforms).join(',') : ''}`;
    if (/BrightnessContrast/i.test(n)) throw new Error('[post] banned BrightnessContrast effect in chain');
  }
}

/** N8AOPass has no full dispose(): free every render target, texture, material and fullscreen quad it owns. */
function disposeOwned(pass, depth = 0, seen = new Set()) {
  for (const v of Object.values(pass)) {
    if (!v || typeof v !== 'object' || seen.has(v) || v.isScene || v.isCamera || v.isWebGLRenderer) continue;
    seen.add(v);
    if (Array.isArray(v)) { if (depth < 2) disposeOwned(v, depth + 1, seen); continue; }
    if (v.isWebGLRenderTarget) { v.depthTexture?.dispose(); v.dispose(); continue; }
    if (v.isTexture || v.isMaterial || v.isBufferGeometry) { v.dispose(); continue; }
    for (const k of ['material', 'geometry', '_mesh', 'mesh']) {
      const o = v[k];
      if (o?.isMesh) { o.geometry?.dispose(); o.material?.dispose(); } else o?.dispose?.();
    }
    v.dispose?.();
    if (depth < 2 && v.constructor === Object) disposeOwned(v, depth + 1, seen);
  }
}
