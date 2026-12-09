import * as THREE from 'three';
import { std, rbox } from '../src/sets.js';

// ---------------------------------------------------------------- stylised compact car (glossy paint, glass, lights)
export function buildCar(color = '#E23B3B') {
  const g = new THREE.Group(); g.name = 'car';
  const paint = new THREE.MeshPhysicalMaterial({ color, roughness: 0.25, clearcoat: 1.0, clearcoatRoughness: 0.08, metalness: 0.1 });
  const glass = new THREE.MeshPhysicalMaterial({ color: '#1C3550', roughness: 0.05, clearcoat: 1.0, metalness: 0.2 });
  const trim = std({ color: '#1E2228', roughness: 0.5 }), tire = std({ color: '#151515', roughness: 0.9 }), hub = std({ color: '#C9CDD3', metalness: 0.7, roughness: 0.3 });
  const body = rbox(6.4, 1.5, 3.0, paint, 0.45, 5); body.position.y = 1.35; g.add(body);
  const cabin = rbox(3.6, 1.35, 2.7, paint, 0.5, 5); cabin.position.set(-0.4, 2.55, 0); g.add(cabin);
  const ws = rbox(0.12, 1.05, 2.4, glass, 0.04); ws.position.set(1.42, 2.6, 0); ws.rotation.z = -0.35; g.add(ws);
  const rw = rbox(0.12, 1.0, 2.4, glass, 0.04); rw.position.set(-2.22, 2.6, 0); rw.rotation.z = 0.3; g.add(rw);
  for (const sz of [-1, 1]) { const sw = rbox(2.9, 0.9, 0.08, glass, 0.03); sw.position.set(-0.4, 2.62, sz * 1.37); g.add(sw); }
  const bumperF = rbox(0.35, 0.5, 3.1, trim, 0.12); bumperF.position.set(3.2, 0.85, 0); g.add(bumperF);
  const bumperR = rbox(0.35, 0.5, 3.1, trim, 0.12); bumperR.position.set(-3.2, 0.85, 0); g.add(bumperR);
  const headMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(4.5, 4.2, 3.4) }), tailMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(3.5, 0.2, 0.15) });
  for (const sz of [-1, 1]) {
    const hl = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.1, 20), headMat); hl.rotation.z = Math.PI / 2; hl.position.set(3.22, 1.5, sz * 1.0); g.add(hl);
    const tl = rbox(0.1, 0.3, 0.6, tailMat, 0.03); tl.position.set(-3.22, 1.55, sz * 1.0); g.add(tl);
  }
  const wheels = [];
  for (const wx of [-2.0, 2.0]) for (const sz of [-1, 1]) {
    const w = new THREE.Group(); w.position.set(wx, 0.62, sz * 1.42);
    const t = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.62, 0.45, 24), tire); t.rotation.x = Math.PI / 2; w.add(t);
    const h = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.47, 6), hub); h.rotation.x = Math.PI / 2; w.add(h);
    g.add(w); wheels.push(w);
  }
  g.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  g.userData.drive = (x, z, heading, dist) => {   // heading: +x travel = 0; wheels roll with distance travelled
    g.position.set(x, 0.3, z); g.rotation.y = heading; wheels.forEach((w) => { w.rotation.z = -dist / 0.62; });
  };
  g.visible = false;
  return g;
}

