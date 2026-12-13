// GLB loading with zero-NaN PBR sanitization + a disposal registry that proves gpu_memory_leak: false.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js';

const TEX_KEYS = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap', 'alphaMap',
  'bumpMap', 'displacementMap', 'lightMap', 'envMap', 'clearcoatMap', 'clearcoatNormalMap', 'sheenColorMap'];

export function createLoader(renderer) {
  const draco = new DRACOLoader().setDecoderPath('/node_modules/three/examples/jsm/libs/draco/gltf/');
  const ktx2 = new KTX2Loader().setTranscoderPath('/node_modules/three/examples/jsm/libs/basis/').detectSupport(renderer);
  const gltf = new GLTFLoader().setDRACOLoader(draco).setKTX2Loader(ktx2);
  return {
    async load(url) {
      const g = await gltf.loadAsync(url);
      sanitize(g.scene);
      return g;
    },
    dispose() { draco.dispose(); ktx2.dispose(); },
  };
}

/** Clamp PBR ranges, repair NaN geometry, enable shadows. Returns the number of repairs made. */
export function sanitize(root) {
  let repairs = 0;
  root.traverse((o) => {
    if (!o.isMesh && !o.isPoints) return;
    if (o.isMesh) { o.castShadow = o.userData.noShadow ? false : true; o.receiveShadow = true; }
    const geo = o.geometry;
    for (const name of ['position', 'normal']) {
      const attr = geo?.attributes?.[name];
      if (!attr) continue;
      const a = attr.array;
      let bad = false;
      for (let i = 0; i < a.length; i++) if (!Number.isFinite(a[i])) { a[i] = 0; bad = true; }
      if (bad) { attr.needsUpdate = true; repairs++; if (name === 'position') geo.computeBoundingBox(); }
    }
    if (geo?.attributes?.normal) {
      // Zero-length normals turn into NaN once the shader normalizes them, so recompute when one shows up.
      const n = geo.attributes.normal.array;
      for (let i = 0; i < n.length; i += 3) {
        if (n[i] * n[i] + n[i + 1] * n[i + 1] + n[i + 2] * n[i + 2] < 1e-12) { geo.computeVertexNormals(); repairs++; break; }
      }
    }
    if (o.isMesh) {
      // Soft matte skin (roughness 0.82, specular 0.25): no wet-plastic hotspot.
      const matte = (m) => (/_skin$/.test(m.name) && !m.isMeshPhysicalMaterial)
        ? (m.dispose(), new THREE.MeshPhysicalMaterial({ name: m.name, color: m.color, map: m.map, roughness: 0.82, metalness: 0, specularIntensity: 0.25 }))
        : m;
      o.material = Array.isArray(o.material) ? o.material.map(matte) : matte(o.material);
    }
    for (const m of [].concat(o.material || [])) {
      if ('roughness' in m) m.roughness = THREE.MathUtils.clamp(Number.isFinite(m.roughness) ? m.roughness : 1, 0.04, 1);
      if ('metalness' in m) m.metalness = THREE.MathUtils.clamp(Number.isFinite(m.metalness) ? m.metalness : 0, 0, 1);
    }
  });
  return repairs;
}

/** Tracks every GPU resource outside the scene graph, and traverses the scene at dispose time. */
export class DisposalRegistry {
  constructor(renderer) {
    this.renderer = renderer;
    this.extra = new Set();
    this.baseline = { ...renderer.info.memory };
  }
  track(x) { if (x) this.extra.add(x); return x; }
  disposeObject(root) {
    root.traverse((o) => {
      o.geometry?.dispose();
      for (const m of [].concat(o.material || [])) {
        for (const k of TEX_KEYS) m[k]?.dispose?.();
        for (const u of Object.values(m.uniforms || {})) u.value?.isTexture && u.value.dispose();
        m.dispose();
      }
      if (o.isSkinnedMesh) o.skeleton?.dispose();
      if (o.isLight) { o.shadow?.map?.dispose(); o.dispose(); } // shadow-map render targets
    });
  }
  disposeAll(scene) {
    if (scene) {
      if (scene.environment?.isTexture) scene.environment.dispose();
      if (scene.background?.isTexture) scene.background.dispose();
      this.disposeObject(scene);
    }
    for (const x of this.extra) x.dispose?.();
    this.extra.clear();
    this.renderer.renderLists.dispose();
    // The renderer owns internals (e.g. the HDRI background box mesh) that only renderer.dispose() frees.
    this.renderer.dispose();
    const mem = { ...this.renderer.info.memory };
    return {
      baseline: this.baseline,
      after: mem,
      gpu_memory_leak: mem.geometries > this.baseline.geometries || mem.textures > this.baseline.textures,
    };
  }
}
