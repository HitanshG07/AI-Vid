// Handheld phone prop (held via ctx hand sockets): dark body, glowing record screen.
import * as THREE from 'three';
import { std, rbox, cv, tex } from '../src/sets.js';

export function buildPhone() {
  const g = new THREE.Group(); g.name = 'phone';
  g.add(rbox(0.42, 0.8, 0.07, std({ color: '#1A1C22', roughness: 0.3, metalness: 0.4 }), 0.05));
  const scr = tex(cv(64, 128, (c, w, h) => { const gr = c.createLinearGradient(0, 0, 0, h); gr.addColorStop(0, '#5AC8FF'); gr.addColorStop(1, '#2244AA');
    c.fillStyle = gr; c.fillRect(0, 0, w, h); c.fillStyle = '#FF3040'; c.beginPath(); c.arc(w / 2, h - 22, 10, 0, 7); c.fill(); }));
  const s = new THREE.Mesh(new THREE.PlaneGeometry(0.36, 0.72), new THREE.MeshBasicMaterial({ map: scr, color: new THREE.Color(1.6, 1.6, 1.6) }));
  s.position.z = -0.04; s.rotation.y = Math.PI; g.add(s);            // screen faces the holder; back faces the subject
  return g;
}
