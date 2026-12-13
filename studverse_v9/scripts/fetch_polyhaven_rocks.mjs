#!/usr/bin/env node
// Download CC0 rock/cliff models (glTF + bin + textures) from Poly Haven into assets/raw_parts/rocks/<id>/.
// Usage: node scripts/fetch_polyhaven_rocks.mjs [res] [id ...]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const [res = '1k', ...ids] = process.argv.slice(2);
const list = ids.length ? ids : ['namaqualand_cliff_01', 'namaqualand_cliff_02'];
const UA = { 'User-Agent': 'studverse-v9-asset-fetch/1.0 (Three.js shorts renderer)' };

for (const id of list) {
  const files = await (await fetch(`https://api.polyhaven.com/files/${id}`, { headers: UA })).json();
  const g = files?.gltf?.[res]?.gltf;
  if (!g) { console.error(`[FAIL] ${id}: no ${res} glTF`); process.exitCode = 1; continue; }
  const dir = path.join(ROOT, 'assets', 'raw_parts', 'rocks', id);
  const jobs = [[`${id}.gltf`, g.url], ...Object.entries(g.include || {}).map(([rel, f]) => [rel, f.url])];
  for (const [rel, url] of jobs) {
    const out = path.join(dir, rel);
    fs.mkdirSync(path.dirname(out), { recursive: true });
    const r = await fetch(url, { headers: UA });
    if (!r.ok) throw new Error(`${r.status} ${url}`);
    fs.writeFileSync(out, Buffer.from(await r.arrayBuffer()));
  }
  fs.writeFileSync(path.join(dir, 'LICENSE.txt'), `${id} (${res}) from https://polyhaven.com/a/${id}\nLicense: CC0 1.0\n`);
  console.log(`[ok] ${id} ${res}: ${jobs.length} files -> ${path.relative(ROOT, dir)}`);
}
