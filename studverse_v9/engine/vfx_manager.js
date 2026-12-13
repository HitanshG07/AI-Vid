// Deterministic 3D VFX layer: everything is a pure function of time t, so any frame can be re-rendered exactly.
//   steam        soft rising wisps above PROP_stew_pot / PROP_chipped_mug (always on while the prop is in the scene)
//   motes        large warm sun-dust motes near the focus point that DoF turns into bokeh
//   pebble_drop  shot event: pebble falls onto a hub node, bounces, kicks a dust puff + debris
//   glitch_title shot event: 0.8 s CRT glitch + title card, returned to the caller for the Finish pass
import * as THREE from 'three';

export const VFX_TYPES = ['pebble_drop', 'glitch_title'];
const G = 9.8;

function softPoints(count, uniforms, vertexShader, { additive = false, color = '#ffffff' } = {}) {
  const seeds = new Float32Array(count * 4);
  for (let i = 0; i < seeds.length; i++) seeds[i] = ((Math.sin(i * 78.233 + 1.3) * 43758.5453) % 1 + 1) % 1;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(count * 3), 3));
  g.setAttribute('seed', new THREE.BufferAttribute(seeds, 4));
  const m = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
    uniforms: { uTime: { value: 0 }, uColor: { value: new THREE.Color(color) }, ...uniforms },
    vertexShader,
    fragmentShader: `uniform vec3 uColor; varying float vA;
      void main(){ float d = length(gl_PointCoord - 0.5); float a = exp(-d * d * 14.0) * vA; if (a < 0.004) discard; gl_FragColor = vec4(uColor, a); }`,
  });
  const p = new THREE.Points(g, m);
  p.frustumCulled = false;
  p.userData.noOcclude = true;
  return p;
}

const STEAM_VS = `attribute vec4 seed; uniform float uTime; uniform vec3 uOrigin; uniform float uSpread; varying float vA;
  void main(){
    float life = 2.6; float age = mod(uTime + seed.w * life, life) / life;
    vec3 p = uOrigin + vec3((seed.x - 0.5) * uSpread, 0.0, (seed.y - 0.5) * uSpread);
    p.y += age * 0.55;
    p.x += sin(uTime * 1.3 + seed.z * 20.0) * 0.05 * age + age * 0.04;
    p.z += cos(uTime * 1.1 + seed.x * 20.0) * 0.04 * age;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = (60.0 + 220.0 * age) * uSpread * 10.0 / max(0.2, -mv.z);
    vA = smoothstep(0.0, 0.15, age) * (1.0 - age) * 0.16;
  }`;

const MOTES_VS = `attribute vec4 seed; uniform float uTime; uniform vec3 uCenter; varying float vA;
  void main(){
    vec3 box = vec3(4.0, 2.6, 4.0);
    vec3 p = seed.xyz * box + vec3(sin(uTime * 0.21 + seed.w * 30.0), uTime * 0.05 + sin(uTime * 0.17 + seed.x * 9.0) * 0.3, cos(uTime * 0.19 + seed.y * 40.0)) * 0.5;
    p = mod(p, box) - box * 0.5 + uCenter + vec3(0.0, 0.6, 0.0);
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = (8.0 + 14.0 * seed.w) * 40.0 / max(0.3, -mv.z);
    vA = 0.10 + 0.14 * sin(uTime * 1.5 + seed.w * 12.0) * sin(uTime * 1.5 + seed.w * 12.0);
  }`;

const PUFF_VS = `attribute vec4 seed; uniform float uAge; uniform vec3 uOrigin; varying float vA;
  void main(){
    float a = clamp(uAge / 0.9, 0.0, 1.0);
    float ang = seed.x * 6.2831; float r = (0.05 + seed.y * 0.28) * (1.0 - pow(1.0 - a, 3.0));
    vec3 p = uOrigin + vec3(cos(ang) * r, 0.02 + seed.z * 0.18 * a, sin(ang) * r);
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    gl_PointSize = (40.0 + 140.0 * a) * (0.6 + seed.w) / max(0.2, -mv.z);
    vA = (uAge > 0.0 && uAge < 0.9) ? (1.0 - a) * 0.35 : 0.0;
  }`;

export class VfxManager {
  constructor(scene, story, { props, hub, atmosphereKey }) {
    this.story = story;
    this.objects = [];
    const add = (o) => { scene.add(o); this.objects.push(o); return o; };
    this.steams = [];
    for (const [name, spread] of [['stew_pot', 0.22], ['chipped_mug', 0.06]]) {
      const p = props[name];
      if (!p) continue;
      const origin = p.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, name === 'stew_pot' ? 0.2 : 0.09, 0));
      this.steams.push(add(softPoints(name === 'stew_pot' ? 70 : 24, { uOrigin: { value: origin }, uSpread: { value: spread } }, STEAM_VS, { color: '#F4F1EC' })));
    }
    this.motes = atmosphereKey === 'golden_dust' ? add(softPoints(60, { uCenter: { value: new THREE.Vector3() } }, MOTES_VS, { additive: true, color: '#FFD9A0' })) : null;

    // Shot events.
    this.events = [];
    story.shots.forEach((s) => (s.vfx || []).forEach((v) => this.events.push({ ...v, t0: s.start_s + (v.start_offset_s ?? 0), shot: s.shot })));
    this.pebbles = this.events.filter((e) => e.type === 'pebble_drop').map((e) => {
      const node = hub.getObjectByName(e.node || 'pebble_land');
      const land = node ? node.getWorldPosition(new THREE.Vector3()) : new THREE.Vector3();
      const rockMat = new THREE.MeshStandardMaterial({ color: '#8E4B32', roughness: 0.9 });
      const pebble = add(new THREE.Mesh(new THREE.DodecahedronGeometry(0.035, 0), rockMat));
      pebble.castShadow = true;
      const debris = Array.from({ length: 6 }, (_, i) => {
        const d = add(new THREE.Mesh(new THREE.DodecahedronGeometry(0.008 + (i % 3) * 0.004, 0), rockMat));
        d.userData.v = new THREE.Vector3(Math.cos(i * 1.7) * 0.5, 0.9 + (i % 3) * 0.35, Math.sin(i * 1.7) * 0.5);
        return d;
      });
      const puff = add(softPoints(60, { uAge: { value: -1 }, uOrigin: { value: land.clone() } }, PUFF_VS, { color: '#C99A72' }));
      const h = e.height ?? 4.0;
      return { e, land, pebble, debris, puff, h, fall: Math.sqrt((2 * h) / G) };
    });
    this.titles = this.events.filter((e) => e.type === 'glitch_title');
  }

  /** @returns {{glitch: number, title: {text, k}|null}} for the Finish pass + caption overlay. */
  update(t, shotIdx, focusPoint) {
    for (const s of this.steams) s.material.uniforms.uTime.value = t;
    if (this.motes) { this.motes.material.uniforms.uTime.value = t; this.motes.material.uniforms.uCenter.value.copy(focusPoint); }
    for (const p of this.pebbles) {
      const a = t - p.e.t0;
      const on = a >= 0 && a < p.fall + 1.5;
      p.pebble.visible = on;
      if (on) {
        if (a < p.fall) p.pebble.position.copy(p.land).add(new THREE.Vector3(0, p.h - 0.5 * G * a * a + 0.035, 0));
        else { // one small bounce, then rest
          const b = a - p.fall, vb = 1.1, tb = (2 * vb) / G;
          const y = b < tb ? vb * b - 0.5 * G * b * b : 0;
          p.pebble.position.copy(p.land).add(new THREE.Vector3(Math.min(b, tb) * 0.25, y + 0.035, Math.min(b, tb) * 0.1));
        }
        p.pebble.rotation.set(a * 9, a * 6, 0);
      }
      const ia = a - p.fall;
      for (const d of p.debris) {
        d.visible = ia >= 0 && ia < 1.2;
        if (!d.visible) continue;
        const tt = Math.min(ia, (2 * d.userData.v.y) / G);
        d.position.copy(p.land).add(new THREE.Vector3(d.userData.v.x * tt, Math.max(0, d.userData.v.y * tt - 0.5 * G * tt * tt) + 0.01, d.userData.v.z * tt));
      }
      p.puff.material.uniforms.uAge.value = ia;
    }
    let glitch = 0, title = null;
    for (const e of this.titles) {
      const dur = e.duration_s ?? 0.8, a = t - e.t0;
      if (a >= 0 && a < dur) {
        const k = a / dur;
        glitch = Math.max(glitch, Math.sin(Math.PI * k) * (0.6 + 0.4 * Math.sin(a * 60)));
        title = { text: e.text ?? 'STUDVERSE // EP 01', k };
      }
    }
    return { glitch: Math.max(0, glitch), title };
  }

  dispose() { for (const o of this.objects) { o.geometry.dispose(); o.material.dispose(); o.removeFromParent(); } }
}
