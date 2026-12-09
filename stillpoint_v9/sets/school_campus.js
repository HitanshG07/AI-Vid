// StudVerse Academy: 3 connected zones in one set root (zone = a world-space offset, toggled together):
//   hallway (x 0)    sunlit windows, light shafts + floor pools, clearcoat tiles, lockers, beams, posters
//   classroom (x+100) desks, teacher desk, chalkboard, tall sunlit windows
//   rooftop (x-100)   safety railing, roof door, AC units, overlooking the instanced town skyline (dramatic reveals)
import * as THREE from 'three';
import { buildHallway, std, rbox, bx, cv, tex, softSpot } from '../src/sets.js';
import { createGodRay } from '../src/vfx.js';
import { buildSkyline } from '../props/skyline.js';
import { SCHOOL_CAMPUS_MARKS as marks, SCHOOL_ZONES as zones } from './marks.js';

const CX = 100, RX = -100;

function classroom() {
  const g = new THREE.Group(); g.position.x = CX;
  const wood = std({ color: '#C08A55', roughness: 0.55 }), metal = std({ color: '#5B6470', roughness: 0.4, metalness: 0.5 });
  const plank = tex(cv(256, 256, (c, w, h) => { for (let i = 0; i < 8; i++) { c.fillStyle = i % 2 ? '#B47C4A' : '#A8703F'; c.fillRect(0, i * 32, w, 32);
    c.fillStyle = 'rgba(0,0,0,0.25)'; c.fillRect(0, i * 32, w, 2); } }), [6, 4]);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(34, 24), new THREE.MeshPhysicalMaterial({ map: plank, roughness: 0.35, clearcoat: 0.3 }));
  floor.rotation.x = -Math.PI / 2; floor.position.z = 4; floor.receiveShadow = true; g.add(floor);
  const wall = std({ color: '#DDEBD9', roughness: 0.9 });
  const back = bx(34, 10, 0.4, wall); back.position.set(0, 5, -4.4); g.add(back);
  for (const sx of [-1, 1]) { const s = bx(0.4, 10, 24, wall); s.position.set(sx * 17, 5, 6); g.add(s); }
  const ceil = bx(34, 0.3, 24, std({ color: '#F1EEE6' })); ceil.position.set(0, 10.15, 6); ceil.castShadow = false; g.add(ceil);
  // chalkboard + wooden frame + chalk scribbles
  const chalk = tex(cv(512, 220, (c, w, h) => { c.fillStyle = '#20453A'; c.fillRect(0, 0, w, h); c.strokeStyle = 'rgba(240,240,230,0.85)';
    c.font = '700 44px "Comic Sans MS", Segoe UI'; c.fillStyle = 'rgba(240,240,230,0.85)'; c.fillText('KINDNESS = ?', 40, 80);
    c.lineWidth = 3; c.beginPath(); c.moveTo(40, 120); c.bezierCurveTo(140, 90, 240, 170, 360, 120); c.stroke(); c.fillText('999 + 1', 60, 190); }));
  const board = new THREE.Mesh(new THREE.PlaneGeometry(11, 4.6), std({ map: chalk, roughness: 0.95 })); board.position.set(0, 5.2, -4.18); g.add(board);
  const frame = bx(11.6, 5.2, 0.12, wood); frame.position.set(0, 5.2, -4.25); g.add(frame);
  // teacher desk + 6 student desks with chairs (adult scale: top 2.4)
  const tdesk = rbox(4.2, 2.4, 2.0, wood, 0.08); tdesk.position.set(5.6, 1.2, -1.6); g.add(tdesk);
  const desks = [tdesk];
  for (const [x, z] of [[-6.6, 2.2], [-1.6, 2.2], [3.4, 2.2], [-6.6, 6.6], [-1.6, 6.6], [3.4, 6.6]]) {
    const top = rbox(2.6, 0.18, 1.6, wood, 0.05); top.position.set(x, 2.4, z); g.add(top); desks.push(top);
    for (const [lx, lz] of [[-1.1, -0.6], [1.1, -0.6], [-1.1, 0.6], [1.1, 0.6]]) { const l = bx(0.12, 2.3, 0.12, metal); l.position.set(x + lx, 1.15, z + lz); g.add(l); }
    const seat = rbox(1.4, 0.16, 1.3, std({ color: '#3A7BD5', roughness: 0.5 }), 0.05); seat.position.set(x, 2.0, z + 1.5); g.add(seat);
  }
  // tall sunlit windows on the left wall: shafts + floor pools
  const winMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(2.4, 2.25, 1.9) }), spot = softSpot(256, 256);
  for (const wz of [0.5, 7.5]) {
    const w = new THREE.Mesh(new THREE.PlaneGeometry(3.6, 6.4), winMat); w.rotation.y = Math.PI / 2; w.position.set(-16.78, 5.6, wz); g.add(w);
    const pool = new THREE.Mesh(new THREE.PlaneGeometry(6, 4.2), new THREE.MeshBasicMaterial({ map: spot, color: new THREE.Color(1.3, 0.9, 0.45),
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    pool.rotation.set(-Math.PI / 2, 0, 0.3); pool.position.set(-11, 0.03, wz + 1); g.add(pool);
    g.add(createGodRay([-16.4, 7.8, wz], [-10.5, 0.2, wz + 1], 1.6, 2.6, new THREE.Color(1.0, 0.84, 0.58), 0.45, 2.4));
  }
  g.traverse((o) => { if (o.isMesh && o.material.type !== 'MeshBasicMaterial' && o.material.type !== 'ShaderMaterial') { o.castShadow = true; o.receiveShadow = true; } });
  return { g, desks };
}

function rooftop() {
  const g = new THREE.Group(); g.position.x = RX;
  const roofTex = tex(cv(256, 256, (c, w, h) => { c.fillStyle = '#8C8F96'; c.fillRect(0, 0, w, h);
    for (let i = 0; i < 3000; i++) { const v = 110 + Math.random() * 60; c.fillStyle = `rgb(${v},${v},${v + 6})`; c.fillRect(Math.random() * w, Math.random() * h, 2, 2); } }), [8, 8]);
  const roof = new THREE.Mesh(new THREE.BoxGeometry(40, 1, 26), std({ map: roofTex, roughness: 0.9 })); roof.position.set(0, -0.5, 2); roof.receiveShadow = true; g.add(roof);
  const parapet = std({ color: '#C9B8A3', roughness: 0.8 });
  const lip = bx(40, 0.8, 0.6, parapet); lip.position.set(0, 0.4, -10.7); g.add(lip);
  // safety railing along the far edge (the skyline drops away behind it)
  const rail = std({ color: '#E8EDF2', roughness: 0.35, metalness: 0.6 });
  const top = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 40, 10), rail); top.rotation.z = Math.PI / 2; top.position.set(0, 3.3, -5.2); g.add(top);
  const mid = top.clone(); mid.position.y = 1.9; g.add(mid);
  for (let x = -19; x <= 19; x += 2.5) { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 3.3, 8), rail); p.position.set(x, 1.65, -5.2); g.add(p); }
  // roof door hut + AC units
  const hut = bx(5, 7.5, 4.5, std({ color: '#D7CBB8', roughness: 0.85 })); hut.position.set(10.5, 3.75, 6); g.add(hut);
  const door = rbox(2.2, 5.4, 0.2, std({ color: '#3C6E91', roughness: 0.5, metalness: 0.3 }), 0.05); door.position.set(10.5, 2.7, 3.7); g.add(door);
  const acs = [];
  for (const [x, z] of [[-12, 4], [-8.5, 6.5], [16, -1]]) {
    const ac = rbox(2.6, 1.8, 2.0, std({ color: '#B9C0C8', roughness: 0.4, metalness: 0.5 }), 0.1); ac.position.set(x, 0.9, z); g.add(ac); acs.push(ac);
    const fan = new THREE.Mesh(new THREE.CylinderGeometry(0.7, 0.7, 0.1, 20), std({ color: '#2A2E33' })); fan.position.set(x, 1.85, z); g.add(fan);
  }
  g.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  // skyline BELOW the roof line: tops at -8..+14 => characters stand above the town
  const sky = buildSkyline({ cx: 0, cz: 0, rMin: 30, rMax: 120, a0: -1.45, a1: 1.45, n: 170, hMin: 4, hMax: 34, y0: -26, seed: 12 });
  g.add(sky);
  return { g, colliders: [hut, ...acs], sky };
}

export async function build() {
  const hall = buildHallway(), cls = classroom(), roof = rooftop();
  const root = new THREE.Group(); root.name = 'set_school_campus';
  root.add(hall.root, cls.g, roof.g);
  hall.root.visible = true;
  return {
    name: 'school_campus', root, marks, zones, shadowBox: zones.hallway.shadowBox, colliders: [...cls.desks, ...roof.colliders],
    groundY: () => 0, rooftopSky: roof.sky,
    setZone(z) { hall.root.visible = !z || z === 'hallway'; cls.g.visible = !z || z === 'classroom'; roof.g.visible = !z || z === 'rooftop'; },
    update() {},
  };
}
export default { id: 'school_campus', build, marks, zones, defaultMood: 'indoor_school', weatherAllowed: ['none', 'golden_dust_motes', 'sakura_petals', 'rain'] };
