// StudVerse V12V2 procedural Three.js elemental VFX + 4-beat impact formula.
// Purely deterministic as a function of frame f (supports random-access --frames & batch rendering).
import * as THREE from 'three';

function hash(n) {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

function clamp(x, a = 0, b = 1) { return Math.max(a, Math.min(b, x)); }
function smooth(t) { t = clamp(t); return t * t * (3 - 2 * t); }

function actorSocketPos(gltfScene, actor, hand = 'R', fallback = [0, 2, 0]) {
  if (!actor) return new THREE.Vector3(...fallback);
  const sock = gltfScene.getObjectByName(`${actor}_Grip${hand}`) || gltfScene.getObjectByName(`${actor}_Head`) || gltfScene.getObjectByName(actor);
  if (!sock) return new THREE.Vector3(...fallback);
  const v = new THREE.Vector3();
  sock.getWorldPosition(v);
  return v;
}

function actorGroundPos(gltfScene, actor, fallback = [0, 0, 0]) {
  if (!actor) return new THREE.Vector3(...fallback);
  const root = gltfScene.getObjectByName(actor);
  if (!root) return new THREE.Vector3(...fallback);
  const v = new THREE.Vector3();
  root.getWorldPosition(v);
  return v;
}

// ----------------------------------------------------------------------------- element builders
function makeTorusMat(colorHex, opacity = 0.9) {
  return new THREE.MeshBasicMaterial({
    color: new THREE.Color(colorHex),
    transparent: true,
    opacity,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
}

function makeGlowSphere(colorHex, radius = 1.0, opacity = 0.85) {
  const mat = new THREE.ShaderMaterial({
    uniforms: {
      color: { value: new THREE.Color(colorHex) },
      opacity: { value: opacity },
      time: { value: 0 },
    },
    vertexShader: `varying vec3 vN; varying vec3 vV; varying vec2 vUv;
      void main(){ vUv = uv; vec4 mv = modelViewMatrix * vec4(position, 1.0);
        vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `uniform vec3 color; uniform float opacity; uniform float time;
      varying vec3 vN; varying vec3 vV; varying vec2 vUv;
      void main(){
        float ndv = clamp(abs(dot(normalize(vN), normalize(vV))), 0.0, 1.0);
        float core = pow(ndv, 1.15);
        float pulse = 0.9 + 0.1 * sin(time * 8.0 + vUv.y * 12.0);
        gl_FragColor = vec4(color * (0.65 + 1.15 * core) * pulse, opacity * pow(ndv, 0.7));
      }`,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  return new THREE.Mesh(new THREE.SphereGeometry(radius, 28, 20), mat);
}

function makeBoltGeometry(start, end, seed, jitter = 0.75, segs = 12) {
  const pts = [];
  const dir = new THREE.Vector3().subVectors(end, start);
  const up = new THREE.Vector3(0, 1, 0);
  const side = new THREE.Vector3().crossVectors(dir, up).normalize();
  if (side.lengthSq() < 0.01) side.set(1, 0, 0);
  const ortho = new THREE.Vector3().crossVectors(dir, side).normalize();
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const p = new THREE.Vector3().lerpVectors(start, end, t);
    if (i > 0 && i < segs) {
      const env = Math.sin(t * Math.PI);
      const j1 = (hash(seed * 31 + i * 7.3) - 0.5) * 2 * jitter * env;
      const j2 = (hash(seed * 53 + i * 11.7) - 0.5) * 2 * jitter * env;
      p.addScaledVector(side, j1).addScaledVector(ortho, j2);
    }
    pts.push(p);
  }
  const curve = new THREE.CatmullRomCurve3(pts);
  return new THREE.TubeGeometry(curve, segs * 2, 0.08, 5, false);
}

function makeParticles(count, colorHex, size = 0.16) {
  const geom = new THREE.BufferGeometry();
  const pos = new Float32Array(count * 3);
  geom.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const mat = new THREE.PointsMaterial({
    color: new THREE.Color(colorHex),
    size,
    transparent: true,
    opacity: 0.9,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    sizeAttenuation: true,
  });
  return new THREE.Points(geom, mat);
}

// ----------------------------------------------------------------------------- presets
const IMPACT_COLORS = {
  mint_sparks: [0.29, 0.87, 0.50],
  ice_lance: [0.88, 0.96, 1.00],
  fire_blast: [1.00, 0.55, 0.12],
  lightning_charge: [0.76, 0.90, 1.0],
  lightning_strike: [0.75, 0.95, 1.0],
  lightning_sparks: [0.76, 0.90, 1.0],
  lightning_fade: [0.70, 0.88, 1.0],
  solar_calm_gold: [1.0, 0.88, 0.40],
  solar_overload: [1.0, 0.96, 0.82],
  solar_overload_max: [1.0, 0.98, 0.90],
  solar_overload_pulse: [1.0, 0.92, 0.65],
  solar_tremble: [1.0, 0.88, 0.40],
  // Mira's reverse dark-indigo #1E1B4B impact pulse
  dimmer_pulse_subtle: [0.118, 0.106, 0.294],
  dimmer_pulse_step1: [0.118, 0.106, 0.294],
  dimmer_pulse_step2: [0.118, 0.106, 0.294],
  dimmer_pulse_step3: [0.118, 0.106, 0.294],
  dimmer_pulse_calm: [1.0, 0.84, 0.45],
};

export function createPowerVfx(scene, gltfScene, manifest, refs) {
  const cues = manifest.vfx_cues || [];
  const root = new THREE.Group();
  root.name = 'V12_PowerVFX';
  scene.add(root);

  // Reusable shared primitives per cue
  const instances = cues.map((cue, idx) => {
    const g = new THREE.Group();
    root.add(g);
    const p = cue.preset;

    // 1. Anticipation ring around caster fist
    const antMat = makeTorusMat(p.startsWith('dimmer') ? '#6366F1' : (p === 'fire_blast' ? '#FDE047' : p.startsWith('ice') ? '#38BDF8' : p.startsWith('mint') ? '#4ADE80' : '#00F0FF'), 0.85);
    const antRing = new THREE.Mesh(new THREE.TorusGeometry(0.6, 0.045, 8, 28), antMat);
    antRing.visible = false;
    g.add(antRing);

    // 2. Ground shockwave torus
    const shockColor = p.startsWith('dimmer') ? '#312E81' : p === 'fire_blast' ? '#FF6B00' : p === 'ice_lance' ? '#38BDF8' : p.startsWith('solar') ? '#FFE066' : '#00F0FF';
    const shockMat = makeTorusMat(shockColor, 0.85);
    const shockRing = new THREE.Mesh(new THREE.TorusGeometry(1.0, 0.08, 8, 36), shockMat);
    shockRing.rotation.x = Math.PI / 2;
    shockRing.visible = false;
    g.add(shockRing);

    // 3. Secondary concentric ring / dimmer ripple
    const ring2Mat = makeTorusMat(p.startsWith('dimmer') ? '#6366F1' : '#FFFFFF', 0.75);
    const ring2 = new THREE.Mesh(new THREE.TorusGeometry(1.0, 0.055, 8, 36), ring2Mat);
    ring2.visible = false;
    g.add(ring2);

    // 4. Radial / rising spark particles
    const partColor = p === 'mint_sparks' ? '#4ADE80' : p === 'fire_blast' ? '#FDE047' : p === 'ice_lance' ? '#E0F2FE' : p.startsWith('dimmer') ? '#6366F1' : p.startsWith('solar') ? '#FFE066' : '#00F0FF';
    const pts = makeParticles(p.startsWith('solar') ? 90 : 48, partColor, p === 'mint_sparks' ? 0.14 : 0.22);
    pts.visible = false;
    g.add(pts);

    // 5. Colored PointLight for wet cobblestone reflections
    const lightCol = new THREE.Color(...(IMPACT_COLORS[p] || [1, 0.9, 0.7]));
    const ptLight = new THREE.PointLight(lightCol, 0, 28, 1.5);
    ptLight.castShadow = false;
    g.add(ptLight);

    // 6. Preset-specific hero geometry
    const extras = {};
    if (p === 'ice_lance') {
      const iceMat = new THREE.MeshStandardMaterial({
        color: 0x38bdf8, emissive: 0x1d8cf8, emissiveIntensity: 1.05,
        roughness: 0.12, metalness: 0.1, transparent: true, opacity: 0.9,
      });
      const spikes = [];
      for (let k = 0; k < 7; k++) {
        const h = 1.8 + hash(idx * 17 + k) * 2.2;
        const m = new THREE.Mesh(new THREE.ConeGeometry(0.32 + 0.12 * (k % 2), h, 5), iceMat);
        m.geometry.translate(0, h / 2, 0);
        g.add(m);
        spikes.push(m);
      }
      const beamMat = new THREE.MeshBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false });
      const iceBeam = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.14, 1.0, 12, 1, true), beamMat);
      iceBeam.geometry.translate(0, 0.5, 0);
      iceBeam.rotation.x = Math.PI / 2;
      iceBeam.visible = false;
      g.add(iceBeam);
      extras.spikes = spikes;
      extras.iceBeam = iceBeam;
    } else if (p === 'fire_blast') {
      const coneMat = new THREE.ShaderMaterial({
        uniforms: { c1: { value: new THREE.Color('#FF6B00') }, c2: { value: new THREE.Color('#FDE047') }, alpha: { value: 0.85 }, time: { value: 0 } },
        vertexShader: `varying vec2 vUv; varying vec3 vN; varying vec3 vV;
          void main(){ vUv = uv; vec4 mv = modelViewMatrix * vec4(position,1.0);
            vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
        fragmentShader: `uniform vec3 c1, c2; uniform float alpha, time; varying vec2 vUv; varying vec3 vN, vV;
          void main(){ float edge = pow(abs(dot(normalize(vN), normalize(vV))), 0.8);
            float flick = 0.78 + 0.22 * sin(vUv.y * 18.0 - time * 12.0);
            vec3 col = mix(c1, c2, vUv.y);
            gl_FragColor = vec4(col * flick * 1.4, alpha * edge * (1.0 - vUv.y * 0.35)); }`,
        transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
      });
      const cone = new THREE.Mesh(new THREE.CylinderGeometry(1.35, 0.2, 5.2, 16, 1, true), coneMat);
      cone.geometry.translate(0, 2.6, 0);
      cone.rotation.x = Math.PI / 2;
      g.add(cone);
      extras.flameCone = cone;
    } else if (p.startsWith('lightning')) {
      const boltMat = new THREE.MeshBasicMaterial({ color: 0x00f0ff, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending });
      const coreMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending });
      const bolts = new THREE.Group();
      g.add(bolts);
      extras.bolts = bolts;
      extras.boltMat = boltMat;
      extras.coreMat = coreMat;
      extras.lastSeed = -1;
    } else if (p.startsWith('solar')) {
      const isSoft = p === 'solar_calm_gold' || p === 'solar_tremble';
      const isMax = p === 'solar_overload_max';
      const core = makeGlowSphere('#FFFFFF', 1.0, p === 'solar_tremble' ? 0.08 : (isSoft ? 0.16 : (isMax ? 0.65 : 0.85)));
      const aura = makeGlowSphere('#FFE066', 1.45, p === 'solar_tremble' ? 0.14 : (isSoft ? 0.22 : (isMax ? 0.42 : 0.58)));
      const pillarMat = new THREE.ShaderMaterial({
        uniforms: { color: { value: new THREE.Color('#FFE066') }, alpha: { value: p === 'solar_tremble' ? 0.14 : (isSoft ? 0.22 : (isMax ? 0.30 : 0.40)) } },
        vertexShader: `varying vec2 vUv; varying vec3 vN, vV;
          void main(){ vUv = uv; vec4 mv = modelViewMatrix * vec4(position,1.0);
            vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
        fragmentShader: `uniform vec3 color; uniform float alpha; varying vec2 vUv; varying vec3 vN, vV;
          void main(){ float e = pow(abs(dot(normalize(vN), normalize(vV))), 1.4);
            float f = sin(vUv.y * 3.14159);
            gl_FragColor = vec4(color * 1.5, alpha * e * f); }`,
        transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
      });
      const pillar = new THREE.Mesh(new THREE.CylinderGeometry(1.4, 2.2, 16, 20, 1, true), pillarMat);
      pillar.position.y = 8.0;
      const halo1 = new THREE.Mesh(new THREE.TorusGeometry(2.8, 0.09, 8, 48), makeTorusMat('#FFE066', p === 'solar_tremble' ? 0.28 : 0.72));
      const halo2 = new THREE.Mesh(new THREE.TorusGeometry(3.4, 0.07, 8, 48), makeTorusMat('#FFFFFF', p === 'solar_tremble' ? 0.20 : 0.55));
      halo1.rotation.set(0.65, 0.3, 0.2);
      halo2.rotation.set(-0.5, 0.8, 0.4);
      g.add(core, aura, pillar, halo1, halo2);
      extras.core = core; extras.aura = aura; extras.pillar = pillar; extras.halo1 = halo1; extras.halo2 = halo2;
    } else if (p.startsWith('dimmer')) {
      const orb = makeGlowSphere('#312E81', 0.55, 0.55);
      const r3 = new THREE.Mesh(new THREE.TorusGeometry(0.95, 0.055, 8, 40), makeTorusMat('#6366F1', 0.9));
      const r4 = new THREE.Mesh(new THREE.TorusGeometry(1.35, 0.04, 8, 40), makeTorusMat('#312E81', 0.75));
      g.add(orb, r3, r4);
      extras.orb = orb; extras.r3 = r3; extras.r4 = r4;
    }

    if (cue.storm_target) {
      const sCore = makeGlowSphere('#FFFFFF', 0.9, 0.85);
      const sAura = makeGlowSphere('#FFE066', 1.45, 0.55);
      g.add(sCore, sAura);
      extras.stormCore = sCore;
      extras.stormAura = sAura;
    }

    return { cue, idx, g, antRing, shockRing, ring2, pts, ptLight, extras };
  });

  // Base bloom & exposure saved from manifest/composer
  const baseBloom = refs.bloomPass ? refs.bloomPass.strength : 0.22;
  const baseExposure = refs.agxPass ? refs.agxPass.uniforms.exposure.value : 1.0;

  // Locate night street foreground lamp for Shot 36 dimmed amber cue
  const lamp0Obj = gltfScene.getObjectByName('ns_lamp_0_lamp_head') || gltfScene.getObjectByName('ds_lamp_0_lamp_head');
  const lamp0Light = gltfScene.getObjectByName('ns_lamp_0');

  return {
    getHitStopTime(f) {
      for (const cue of cues) {
        const hs = cue.hit_stop || 0;
        const hf = cue.hit_frame;
        if (hs > 0 && hf !== undefined && f >= hf && f < hf + hs) {
          return hf / manifest.fps;
        }
      }
      return null;
    },

    update(f, currentKit) {
      let evDelta = 0.0;
      let bloomMul = 1.0;
      let impactFlash = null;
      const shake = new THREE.Vector3();

      // Default lamp0 intensity + warm amber emissive tint on Shot 36 dimmed lamp
      if (lamp0Light && lamp0Light.userData._baseInt === undefined) {
        lamp0Light.userData._baseInt = lamp0Light.intensity;
      }
      if (lamp0Light) {
        const isLastShot = manifest.shots.length && f >= manifest.shots[manifest.shots.length - 1].f0;
        lamp0Light.intensity = isLastShot ? lamp0Light.userData._baseInt * 0.22 : lamp0Light.userData._baseInt;
      }
      if (lamp0Obj && lamp0Obj.material && lamp0Obj.material.emissiveIntensity !== undefined) {
        if (lamp0Obj.userData._baseEm === undefined) {
          // Clone shared M_lamp_glass so only foreground lamp0 dims warm amber while down-street lamps stay bright
          lamp0Obj.material = lamp0Obj.material.clone();
          lamp0Obj.userData._baseEm = lamp0Obj.material.emissiveIntensity;
          lamp0Obj.userData._baseEmCol = lamp0Obj.material.emissive ? lamp0Obj.material.emissive.clone() : null;
        }
        const isLastShot = manifest.shots.length && f >= manifest.shots[manifest.shots.length - 1].f0;
        lamp0Obj.material.emissiveIntensity = isLastShot ? 0.65 : lamp0Obj.userData._baseEm;
        if (lamp0Obj.userData._baseEmCol) {
          if (isLastShot) lamp0Obj.material.emissive.setRGB(1.0, 0.45, 0.08);
          else lamp0Obj.material.emissive.copy(lamp0Obj.userData._baseEmCol);
        }
      }

      for (const inst of instances) {
        const { cue, g, antRing, shockRing, ring2, pts, ptLight, extras } = inst;
        const active = f >= cue.f0 && f <= cue.f1;
        g.visible = active;
        if (!active) continue;

        const p = cue.preset;
        const hf = cue.hit_frame ?? Math.round((cue.f0 + cue.f1) * 0.45);
        const df = f - hf;
        const antFrames = cue.anticipation_frames ?? 8;
        const impFrames = cue.impact_frames ?? 0;
        const afterFrames = cue.afterglow_frames ?? 16;

        const handPos = actorSocketPos(gltfScene, cue.actor, cue.hand || 'R', cue.target_pos || [0, 3, 0]);
        const groundPos = actorGroundPos(gltfScene, cue.actor, cue.target_pos || [0, 0.25, 0]);
        const tgtPos = cue.target_pos ? new THREE.Vector3(...cue.target_pos) : handPos.clone().add(new THREE.Vector3(0, 0.5, 4.0));
        if (extras.stormCore) {
          const sc = (p === 'fire_blast' && df >= 0) ? 1.45 : 1.15;
          const pulse = 1.0 + 0.08 * Math.sin(f * 0.4);
          extras.stormCore.position.copy(tgtPos);
          extras.stormAura.position.copy(tgtPos);
          extras.stormCore.scale.setScalar(sc * pulse);
          extras.stormAura.scale.setScalar(sc * 1.25 * pulse);
          extras.stormCore.material.uniforms.time.value = f / manifest.fps;
          extras.stormAura.material.uniforms.time.value = f / manifest.fps;
        }

        // --- Beat 1: Anticipation (inward-pulling charge ring + -0.15 EV dip)
        const inAnt = impFrames > 0 && df >= -antFrames && df < 0;
        antRing.visible = inAnt;
        if (inAnt) {
          const u = (df + antFrames) / antFrames; // 0 -> 1
          const sc = 1.6 - 1.25 * smooth(u);
          antRing.position.copy(handPos);
          antRing.lookAt(refs.camera.position);
          antRing.scale.setScalar(sc);
          antRing.material.opacity = 0.35 + 0.6 * u;
          evDelta -= 0.15 * Math.sin(u * Math.PI);
        }

        // --- Beat 2: Impact Frame (1-4f high-contrast silhouette/color flash)
        if (impFrames > 0 && df >= 0 && df < impFrames) {
          const ic = IMPACT_COLORS[p] || [1, 1, 1];
          const alpha = p.startsWith('dimmer') ? 0.72 : (df === 0 ? 0.85 : 0.55);
          impactFlash = [ic[0], ic[1], ic[2], alpha];
        }

        // --- Beat 4: Shockwave + Afterglow + PointLight + Shake
        const inAfter = df >= 0 && df <= afterFrames;
        shockRing.visible = inAfter && !p.startsWith('mint') && p !== 'solar_calm_gold' && p !== 'lightning_fade';
        if (shockRing.visible) {
          const u = clamp(df / afterFrames);
          const sc = p.startsWith('dimmer') ? (5.5 - 5.1 * smooth(u)) : (0.2 + 5.8 * smooth(u));
          shockRing.position.set(tgtPos.x, (manifest.ground_z || 0.25) + 0.06, tgtPos.z);
          if (p === 'ice_lance' || p === 'fire_blast' || p === 'lightning_strike') {
            shockRing.position.set(groundPos.x, (manifest.ground_z || 0.25) + 0.06, groundPos.z);
          }
          shockRing.scale.setScalar(sc);
          shockRing.material.opacity = (1.0 - u) * 0.9;
        }

        // Camera shake on impact
        if (impFrames > 0 && df >= 0 && df < 10) {
          const k = 0.22 * Math.pow(1 - df / 10, 2);
          shake.set(Math.sin(df * 2.7 + inst.idx) * k, Math.cos(df * 3.4 + inst.idx) * k * 0.7, 0);
        }

        // Preset-specific visuals
        ptLight.position.copy(handPos);
        if (p === 'mint_sparks') {
          pts.visible = true;
          ptLight.intensity = 18;
          const pos = pts.geometry.attributes.position.array;
          for (let i = 0; i < pos.length / 3; i++) {
            const ph = ((f * 0.04 + hash(i * 13.7)) % 1.0);
            const a = hash(i * 7.1) * Math.PI * 2 + f * 0.06;
            const r = 0.2 + 0.7 * ph;
            pos[i * 3] = handPos.x + Math.cos(a) * r;
            pos[i * 3 + 1] = handPos.y + ph * 2.1;
            pos[i * 3 + 2] = handPos.z + Math.sin(a) * r;
          }
          pts.geometry.attributes.position.needsUpdate = true;
        } else if (p === 'ice_lance') {
          const grow = df < -3 ? 0.15 : (df < 4 ? Math.max(0.2, smooth((df + 3) / 7) * 1.15) : 1.0);
          ptLight.position.copy(tgtPos);
          ptLight.intensity = df >= 0 ? 65 * Math.exp(-Math.max(0, df) * 0.06) : 25;
          extras.spikes.forEach((sp, k) => {
            sp.visible = true;
            const ang = (k / extras.spikes.length) * Math.PI * 2 + 0.4;
            const rad = 0.75 + (k % 3) * 0.75;
            sp.position.set(tgtPos.x + Math.cos(ang) * rad, manifest.ground_z || 0.25, tgtPos.z + Math.sin(ang) * rad);
            sp.rotation.set(Math.sin(ang) * 0.28, ang, -Math.cos(ang) * 0.28);
            sp.scale.setScalar(Math.max(0.15, grow));
          });
          if (extras.iceBeam) {
            const beamDist = Math.max(0.5, handPos.distanceTo(tgtPos));
            extras.iceBeam.visible = true;
            extras.iceBeam.position.copy(handPos);
            extras.iceBeam.lookAt(tgtPos);
            extras.iceBeam.rotateX(Math.PI / 2);
            extras.iceBeam.scale.set(1.0, beamDist, 1.0);
          }
          pts.visible = true;
          const pos = pts.geometry.attributes.position.array;
          for (let i = 0; i < pos.length / 3; i++) {
            const ph = ((f * 0.05 + hash(i * 19.3)) % 1.0);
            const a = hash(i * 5.3) * Math.PI * 2;
            const r = 0.4 + 2.8 * ph;
            pos[i * 3] = tgtPos.x + Math.cos(a) * r;
            pos[i * 3 + 1] = tgtPos.y + Math.sin(ph * Math.PI) * 2.5;
            pos[i * 3 + 2] = tgtPos.z + Math.sin(a) * r;
          }
          pts.geometry.attributes.position.needsUpdate = true;
        } else if (p === 'fire_blast') {
          extras.flameCone.visible = df >= -2;
          extras.flameCone.position.copy(handPos);
          extras.flameCone.lookAt(tgtPos);
          extras.flameCone.rotateX(Math.PI / 2);
          extras.flameCone.material.uniforms.time.value = f / manifest.fps;
          const sc = df < 0 ? 0.3 : Math.min(1.4, 0.6 + 0.8 * smooth(df / 6));
          extras.flameCone.scale.set(sc, sc, sc);
          ptLight.intensity = 90 * (0.8 + 0.2 * Math.sin(f * 1.3));
          pts.visible = true;
          const pos = pts.geometry.attributes.position.array;
          for (let i = 0; i < pos.length / 3; i++) {
            const u = ((f * 0.07 + hash(i * 23.1)) % 1.0);
            const sp = new THREE.Vector3().lerpVectors(handPos, tgtPos, u);
            const a = u * 10 + i;
            pos[i * 3] = sp.x + Math.cos(a) * 0.65;
            pos[i * 3 + 1] = sp.y + Math.sin(a) * 0.55 + u * 0.8;
            pos[i * 3 + 2] = sp.z + Math.sin(a) * 0.65;
          }
          pts.geometry.attributes.position.needsUpdate = true;
        } else if (p.startsWith('lightning')) {
          const isStrike = p === 'lightning_strike';
          const isCharge = p === 'lightning_charge';
          const isFade = p === 'lightning_fade';
          if (isStrike && df >= 0 && df < 5) evDelta += 0.8 * (1 - df / 5);
          if (isCharge) {
            // Offset charge point light forward/down from Rex's hair so his blonde stays golden-blonde
            const fwd = new THREE.Vector3().subVectors(refs.camera.position, handPos).normalize();
            ptLight.position.copy(handPos).addScaledVector(fwd, 1.4).add(new THREE.Vector3(0, -0.5, 0));
          }
          ptLight.intensity = isFade ? 12 : (isCharge ? 18 : (df >= 0 ? 110 * Math.exp(-Math.max(0, df) * 0.12) : 24));
          ring2.visible = isCharge || isStrike;
          if (ring2.visible) {
            ring2.position.set(groundPos.x, (manifest.ground_z || 0.25) + 0.05, groundPos.z);
            ring2.rotation.x = Math.PI / 2;
            ring2.scale.setScalar(isCharge ? 1.8 + 0.2 * Math.sin(f * 0.9) : 3.2);
          }
          // Re-seed jagged bolt every 2f deterministically
          const boltSeed = Math.floor(f / 2);
          if (extras.lastSeed !== boltSeed || !extras.bolts.children.length) {
            while (extras.bolts.children.length) {
              const ch = extras.bolts.children[0];
              ch.geometry.dispose();
              extras.bolts.remove(ch);
            }
            const nBranches = isStrike ? 3 : 1;
            const endPt = isStrike ? tgtPos : handPos.clone().add(new THREE.Vector3((hash(boltSeed) - 0.5) * 1.4, isFade ? 0.8 : 2.2, (hash(boltSeed + 3) - 0.5) * 1.4));
            for (let b = 0; b < nBranches; b++) {
              const g1 = makeBoltGeometry(handPos, endPt, boltSeed * 10 + b, isStrike ? 0.95 : 0.35, isStrike ? 12 : 6);
              extras.bolts.add(new THREE.Mesh(g1, b === 0 ? extras.coreMat : extras.boltMat));
            }
            extras.lastSeed = boltSeed;
          }
          extras.bolts.visible = !isFade || (f % 4 < 2);
          pts.visible = true;
          const pos = pts.geometry.attributes.position.array;
          for (let i = 0; i < pos.length / 3; i++) {
            const a = hash(i * 11 + boltSeed) * Math.PI * 2;
            const r = hash(i * 17 + boltSeed) * (isFade ? 0.8 : 2.2);
            pos[i * 3] = handPos.x + Math.cos(a) * r;
            pos[i * 3 + 1] = handPos.y + (hash(i * 29 + boltSeed) - 0.3) * 1.6;
            pos[i * 3 + 2] = handPos.z + Math.sin(a) * r;
          }
          pts.geometry.attributes.position.needsUpdate = true;
        } else if (p.startsWith('solar')) {
          const baseScale = p === 'solar_overload_max' ? 2.0 : (p === 'solar_overload' || p === 'solar_overload_pulse' ? 1.85 : (p === 'solar_tremble' ? 0.92 : 1.3));
          const pulse = 1.0 + 0.08 * Math.sin(f * (p === 'solar_tremble' ? 0.9 : 0.35));
          let center = p === 'solar_calm_gold' || p === 'solar_tremble' ? groundPos.clone().add(new THREE.Vector3(0, 2.5, 0)) : tgtPos;
          if (p === 'solar_tremble') {
            // Push tremble halo behind Arlo along camera sightline so it never cuts across his chin/neck
            const away = new THREE.Vector3().subVectors(groundPos, refs.camera.position).setY(0).normalize();
            center = groundPos.clone().add(new THREE.Vector3(0, 2.9, 0)).addScaledVector(away, 1.3);
          }
          extras.core.position.copy(center);
          extras.aura.position.copy(center);
          extras.pillar.position.set(center.x, center.y + 4.0, center.z);
          extras.halo1.position.copy(center);
          extras.halo2.position.copy(center);
          extras.core.scale.setScalar(baseScale * 0.55 * pulse);
          extras.aura.scale.setScalar(baseScale * pulse);
          extras.pillar.scale.set(baseScale * 0.65, 1.0, baseScale * 0.65);
          extras.halo1.scale.setScalar(baseScale * 0.65 * pulse);
          extras.halo2.scale.setScalar(baseScale * 0.65 * pulse);
          extras.halo1.rotation.z = f * 0.025;
          extras.halo2.rotation.z = -f * 0.02;
          extras.core.material.uniforms.time.value = f / manifest.fps;
          extras.aura.material.uniforms.time.value = f / manifest.fps;
          ptLight.position.copy(center);
          ptLight.intensity = p === 'solar_overload_max' ? 125 : (p.startsWith('solar_overload') ? 100 : (p === 'solar_tremble' ? 28 : 45));
          if (p.startsWith('solar_overload')) bloomMul = Math.max(bloomMul, p === 'solar_overload_max' ? 1.95 : 1.8);
          pts.visible = true;
          const pos = pts.geometry.attributes.position.array;
          for (let i = 0; i < pos.length / 3; i++) {
            const a = hash(i * 9.1) * Math.PI * 2 + f * 0.03;
            const r = baseScale * (0.7 + 0.8 * hash(i * 3.7));
            pos[i * 3] = center.x + Math.cos(a) * r;
            pos[i * 3 + 1] = center.y + (hash(i * 7.7) - 0.3) * 4.5;
            pos[i * 3 + 2] = center.z + Math.sin(a) * r;
          }
          pts.geometry.attributes.position.needsUpdate = true;
        } else if (p.startsWith('dimmer')) {
          const u = clamp((f - cue.f0) / Math.max(1, cue.f1 - cue.f0));
          const handL = actorSocketPos(gltfScene, cue.actor, 'L', handPos.toArray());
          const handsMid = (p === 'dimmer_pulse_step1' || p === 'dimmer_pulse_step2')
            ? handPos.clone().add(handL).multiplyScalar(0.5)
            : handPos;
          const toCam = new THREE.Vector3().subVectors(refs.camera.position, handsMid).setY(0).normalize();
          const center = p === 'dimmer_pulse_subtle' ? tgtPos : handsMid.clone().addScaledVector(toCam, 0.75);
          extras.orb.position.copy(center);
          extras.orb.scale.setScalar(0.42 + 0.14 * Math.sin(f * 0.3));
          extras.r3.position.copy(center);
          extras.r4.position.copy(center);
          extras.r3.lookAt(refs.camera.position);
          extras.r4.lookAt(refs.camera.position);
          // Imploding rings pull inward cleanly inside the 9:16 frame
          const sc3 = 1.25 - 0.85 * ((u * 2.0) % 1.0);
          const sc4 = 1.55 - 1.05 * (((u * 2.0) + 0.5) % 1.0);
          extras.r3.scale.setScalar(sc3);
          extras.r4.scale.setScalar(sc4);
          ptLight.position.copy(center);
          ptLight.intensity = p === 'dimmer_pulse_calm' ? 32 : 48;
          // Stepped bloom & exposure drop (1.0 -> 0.72 -> 0.45 -> 0.25 -> warm amber)
          if (p === 'dimmer_pulse_step1') { bloomMul = 0.72 + 0.28 * (1 - u); evDelta -= 0.15 * u; }
          if (p === 'dimmer_pulse_step2') { bloomMul = 0.45 + 0.27 * (1 - u); evDelta -= 0.25 * u; }
          if (p === 'dimmer_pulse_step3') { bloomMul = 0.25 + 0.20 * (1 - u); evDelta -= 0.32; }
          if (p === 'dimmer_pulse_calm') { bloomMul = 0.55; evDelta -= 0.1; }
          pts.visible = true;
          const pos = pts.geometry.attributes.position.array;
          for (let i = 0; i < pos.length / 3; i++) {
            const ph = 1.0 - ((f * 0.04 + hash(i * 15.1)) % 1.0); // inward implosion
            const a = hash(i * 8.3) * Math.PI * 2 + f * 0.05;
            const r = 0.2 + 3.2 * ph;
            pos[i * 3] = center.x + Math.cos(a) * r;
            pos[i * 3 + 1] = center.y + (hash(i * 4.9) - 0.5) * 1.8 * ph;
            pos[i * 3 + 2] = center.z + Math.sin(a) * r;
          }
          pts.geometry.attributes.position.needsUpdate = true;
        }
      }

      if (refs.bloomPass) refs.bloomPass.strength = baseBloom * bloomMul;
      if (refs.agxPass) refs.agxPass.uniforms.exposure.value = baseExposure * Math.pow(2, evDelta);
      if (shake.lengthSq() > 0) refs.camera.position.add(shake);
      if (impactFlash && refs.gradePass) {
        refs.gradePass.uniforms.flash.value.set(impactFlash[0], impactFlash[1], impactFlash[2], impactFlash[3]);
      }
    },
  };
}
