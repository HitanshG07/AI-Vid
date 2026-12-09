// Cinema stack: N8AO contact AO -> DoF (shot 2) -> selective bloom -> AgX -> saturation -> SMAA.
// One convolution effect per EffectPass (postprocessing rule). ONE persistent camera is shared by every pass.
import * as THREE from 'three';
import { EffectComposer, RenderPass, EffectPass, BloomEffect, ToneMappingEffect, ToneMappingMode,
  SMAAEffect, DepthOfFieldEffect, SSAOEffect, NormalPass } from 'postprocessing';
import { N8AOPostPass } from 'n8ao';
import { Effect } from 'postprocessing';

// NaN/Inf guard: a single non-finite HDR pixel (half-float overflow from a grazing glossy highlight, or a degenerate
// normal) is blown into black rectangles by the bloom mip chain. Sanitise + clamp BEFORE bloom.
class HdrSanitizeEffect extends Effect {
  constructor(maxValue = 64.0) {
    super('HdrSanitize', `uniform float uMax;
      void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
        vec3 c = inputColor.rgb;                       // IEEE bit test: isnan() and min/max(NaN) are optimised away on D3D
        bvec3 bad = equal(floatBitsToUint(c) & uvec3(0x7f800000u), uvec3(0x7f800000u));
        c = vec3(bad.x ? 0.0 : c.x, bad.y ? 0.0 : c.y, bad.z ? 0.0 : c.z);
        c = clamp(c, vec3(0.0), vec3(uMax));
        outputColor = vec4(c, inputColor.a);
      }`, { uniforms: new Map([['uMax', new THREE.Uniform(maxValue)]]) });
  }
}
class ColorGradeEffect extends Effect {
  constructor() {
    // contrast + saturation live HERE (not BrightnessContrast/HueSaturation): those pivot at 0.5 in LINEAR space, pushed
    // near-black below 0 and the next pass's sRGB decode pow(negative) = NaN -> the 'white streaks'. Power curve + clamp >= 0.
    super('ColorGrade', `uniform vec3 uShadowTint; uniform vec3 uHighlightTint; uniform float uVignette;
      void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
        vec3 c = 0.18 * pow(max(inputColor.rgb, vec3(0.0)) / 0.18, vec3(1.08));   // linear-space contrast around mid-grey (never < 0)
        float luma = dot(c, vec3(0.2126, 0.7152, 0.0722));
        c = max(mix(vec3(luma), c, 1.16), vec3(0.0));                              // saturation +0.16
        c *= mix(uShadowTint, uHighlightTint, smoothstep(0.06, 0.48, luma));
        float d = length((uv - vec2(0.5)) * vec2(1.15, 1.0));
        c *= 1.0 - smoothstep(0.36, 0.86, d) * uVignette;
        outputColor = vec4(clamp(c, 0.0, 1.0), inputColor.a);
      }`, { uniforms: new Map([
        ['uShadowTint', new THREE.Uniform(new THREE.Vector3(1, 1, 1))],
        ['uHighlightTint', new THREE.Uniform(new THREE.Vector3(1, 1, 1))],
        ['uVignette', new THREE.Uniform(0.0)],
      ]) });
  }
  setGrade(sh, hi, vig) {
    this.uniforms.get('uShadowTint').value.set(...sh);
    this.uniforms.get('uHighlightTint').value.set(...hi);
    this.uniforms.get('uVignette').value = vig;
  }
}
import { W, H } from './renderer.js';
import { createOverlay } from './vfx_2d.js';

const NOPOST = new URLSearchParams(location.search).get('nopost')?.split(',') || [];   // debug bisect: ao,dof,san,bloom,grade,smaa
export function makeComposer(renderer, scene, camera) {
  const composer = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType, multisampling: NOPOST.includes('msaa') ? 0 : 4 });
  composer.setSize(W, H, false);
  composer.addPass(new RenderPass(scene, camera));

  let aoMode = 'n8ao';
  if (!NOPOST.includes('ao')) try {
    const ao = new N8AOPostPass(scene, camera, W, H);
    Object.assign(ao.configuration, { aoRadius: 0.52, distanceFalloff: 0.95, intensity: 2.2, halfRes: true,
      depthAwareUpsampling: true, gammaCorrection: false, aoSamples: 16, denoiseSamples: 8, color: new THREE.Color(0x1a1420) });
    composer.addPass(ao);
  } catch (e) {
    console.warn('N8AO unavailable, falling back to SSAO:', e.message);
    aoMode = 'ssao';
    const normalPass = new NormalPass(scene, camera);
    composer.addPass(normalPass);
    composer.addPass(new EffectPass(camera, new SSAOEffect(camera, normalPass.texture, { intensity: 2.0, radius: 0.06 })));
  }

  const dof = new DepthOfFieldEffect(camera, { worldFocusRange: 2.2, bokehScale: 0 });
  dof.target = new THREE.Vector3();
  if (!NOPOST.includes('dof')) composer.addPass(new EffectPass(camera, dof));

  if (!NOPOST.includes('san')) composer.addPass(new EffectPass(camera, new HdrSanitizeEffect(64.0)));
  // (black blocks were NaN from pow(negative) in Fresnel shaders, now clamped; mipmap bloom is safe again)
  const bloom = new BloomEffect({ mipmapBlur: true, luminanceThreshold: 1.65, luminanceSmoothing: 0.22, intensity: 0.68 });
  if (!NOPOST.includes('bloom')) composer.addPass(new EffectPass(camera, bloom));
  const grade = new ColorGradeEffect();
  composer.addPass(new EffectPass(camera, new ToneMappingEffect({ mode: ToneMappingMode.AGX }), grade));
  if (!NOPOST.includes('smaa')) composer.addPass(new EffectPass(camera, new SMAAEffect()));
  const overlay = createOverlay();                     // 2D comic layer: last GPU pass -> captured by WebCodecs
  composer.addPass(new EffectPass(camera, overlay.effect));
  return { composer, dof, aoMode, overlay, grade };
}
