// Cinema stack: N8AO contact AO -> DoF (shot 2) -> selective bloom -> AgX -> saturation -> SMAA.
// One convolution effect per EffectPass (postprocessing rule). ONE persistent camera is shared by every pass.
import * as THREE from 'three';
import { EffectComposer, RenderPass, EffectPass, BloomEffect, ToneMappingEffect, ToneMappingMode,
  HueSaturationEffect, BrightnessContrastEffect, SMAAEffect, DepthOfFieldEffect, SSAOEffect, NormalPass } from 'postprocessing';
import { N8AOPostPass } from 'n8ao';
import { Effect } from 'postprocessing';

// NaN/Inf guard: a single non-finite HDR pixel (half-float overflow from a grazing glossy highlight, or a degenerate
// normal) is blown into black rectangles by the bloom mip chain. Sanitise + clamp BEFORE bloom.
class HdrSanitizeEffect extends Effect {
  constructor(maxValue = 64.0) {
    super('HdrSanitize', `uniform float uMax;
      void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
        vec3 c = inputColor.rgb;
        c = min(max(c, vec3(0.0)), vec3(uMax));       // HLSL max/min drop NaN (isnan() is optimised away on D3D)
        outputColor = vec4(c, inputColor.a);
      }`, { uniforms: new Map([['uMax', new THREE.Uniform(maxValue)]]) });
  }
}
import { W, H } from './renderer.js';
import { createOverlay } from './vfx_2d.js';

export function makeComposer(renderer, scene, camera) {
  const composer = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType, multisampling: 4 });
  composer.setSize(W, H, false);
  composer.addPass(new RenderPass(scene, camera));

  let aoMode = 'n8ao';
  try {
    const ao = new N8AOPostPass(scene, camera, W, H);
    Object.assign(ao.configuration, { aoRadius: 0.45, distanceFalloff: 1.0, intensity: 2.2, halfRes: true,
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
  composer.addPass(new EffectPass(camera, dof));

  composer.addPass(new EffectPass(camera, new HdrSanitizeEffect(64.0)));
  // (black blocks were NaN from pow(negative) in Fresnel shaders, now clamped; mipmap bloom is safe again)
  const bloom = new BloomEffect({ mipmapBlur: true, luminanceThreshold: 1.4, luminanceSmoothing: 0.25, intensity: 0.75 });
  composer.addPass(new EffectPass(camera, bloom));
  composer.addPass(new EffectPass(camera, new ToneMappingEffect({ mode: ToneMappingMode.AGX }),
    new BrightnessContrastEffect({ contrast: 0.10 }), new HueSaturationEffect({ saturation: 0.18 })));
  composer.addPass(new EffectPass(camera, new SMAAEffect()));
  const overlay = createOverlay();                     // 2D comic layer: last GPU pass -> captured by WebCodecs
  composer.addPass(new EffectPass(camera, overlay.effect));
  return { composer, dof, aoMode, overlay };
}
