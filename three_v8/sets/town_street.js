// StudVerse Boulevard: two blocks of shops (6 storefronts), cafe terrace, crosswalk + traffic lights, lamps, tree
// clusters, parked cars, the scripted moving car, and an instanced skyline ring so wide pans never see a void.
import * as THREE from 'three';
import { TOWN_STREET_MARKS as marks } from './marks.js';
import { makeWorld, shop, tree, streetLamp } from '../src/world.js';
import { std, rbox, bx } from '../src/sets.js';
import { buildCar } from '../props/car.js';
import { buildSkyline } from '../props/skyline.js';

// stage marks: x, z (studs), facing hint (yaw rad, 0 = toward the default camera at +z) - all on the raised plaza / walk

function trafficLight(x, z, ry) {
  const g = new THREE.Group(), metal = std({ color: '#2A2F36', roughness: 0.4, metalness: 0.6 });
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.16, 6.4, 12), metal); pole.position.y = 3.2; g.add(pole);
  const box = rbox(0.8, 2.2, 0.7, std({ color: '#F2C230', roughness: 0.5 }), 0.1); box.position.set(0, 6.6, 0); g.add(box);
  [['#FF3B30', 7.3, 2.6], ['#FFB020', 6.6, 0.25], ['#34E07A', 5.9, 0.25]].forEach(([c, y, k]) => {
    const l = new THREE.Mesh(new THREE.CircleGeometry(0.24, 20), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k) }));
    l.position.set(0, y, 0.36); g.add(l); });
  g.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  g.position.set(x, 0.3, z); g.rotation.y = ry; return g;
}

export async function build() {
  const root = new THREE.Group(); root.name = 'set_town_street';
  const world = await makeWorld(root);
  // block 2: four more storefronts + trees + lamps, extended sidewalk is already 70 wide
  [[-18.4, 'plaster', '#7FC8A9', '#3A86FF', '#FFFFFF', 31], [18.4, 'brick', '#B5523B', '#FFB703', '#FFFFFF', 32],
    [-27.6, 'brick', '#8E5A9E', '#2EC4B6', '#FFFFFF', 33], [27.6, 'plaster', '#F4A261', '#E63946', '#FFFFFF', 34]]
    .forEach(([x, k, c, a, b, s]) => root.add(shop(x, k, c, a, b, s, null)));
  root.add(tree(-24, -3.0, 7), tree(24.5, -3.2, 8), tree(-31, -3.3, 9), streetLamp(-14.0, -2.2), streetLamp(22.0, -2.2));
  root.add(trafficLight(-10.8, 6.3, 0), trafficLight(10.8, 6.3, 0));
  // far-side curb + sidewalk across the road
  const farWalk = bx(160, 0.3, 6, std({ color: '#CFC3B4', roughness: 0.85 })); farWalk.position.set(0, 0.15, 15); root.add(farWalk);
  // parked cars along the far curb
  const parked = [['#2F6BFF', -16, 11.6], ['#F2F2F2', -26, 11.6], ['#2DBE8C', 22, 11.6]].map(([c, x, z]) => {
    const p = buildCar(c); p.visible = true; p.userData.drive(x, z, 0, 0); root.add(p); return p; });
  const car = buildCar(); root.add(car);
  const skyline = buildSkyline({ rMin: 55, rMax: 100, n: 140, seed: 7 });
  root.add(skyline);
  return {
    name: 'town_street', root, world, car, skyline, cafeSign: world.cafeSign, marks,
    shadowBox: { l: -13, r: 13, t: 12, b: -10, center: [0, 0, 0] },
    colliders: [...world.kitObjects, car, ...parked],
    groundY: (x, z) => (z > 6.6 && z < 12 ? 0 : 0.3),
    update: (t, cam) => world.updateLeaves(t, cam),
    setNight(n) { skyline.userData.setNight(n); world.daySky.visible = !n; },
    setWet(w) { const m = world.road.material; m.roughness = w ? 0.18 : 0.9; m.color.set(w ? '#9aa3b5' : '#ffffff'); m.envMapIntensity = w ? 1.4 : 1; },
  };
}
export default { id: 'town_street', build, marks, defaultMood: 'sunny_vibrant', weatherAllowed: ['none', 'sakura_petals', 'golden_dust_motes', 'rain', 'snow', 'fireflies'] };
