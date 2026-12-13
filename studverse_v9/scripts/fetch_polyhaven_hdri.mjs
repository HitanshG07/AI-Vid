#!/usr/bin/env node
// Download a CC0 golden-hour HDRI from Poly Haven into assets/hdris/<preset>.hdr.
// Usage: node scripts/fetch_polyhaven_hdri.mjs [asset_id] [preset] [res]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const [id = 'kloofendal_48d_partly_cloudy_puresky', preset = 'golden_dust', res = '2k'] = process.argv.slice(2);
const UA = { 'User-Agent': 'studverse-v9-asset-fetch/1.0 (Three.js shorts renderer)' };
const out = path.join(ROOT, 'assets', 'hdris', `${preset}.hdr`);

const files = await (await fetch(`https://api.polyhaven.com/files/${id}`, { headers: UA })).json();
const url = files?.hdri?.[res]?.hdr?.url;
if (!url) { console.error(`[FAIL] no ${res} .hdr for "${id}"`); process.exit(1); }
const r = await fetch(url, { headers: UA });
if (!r.ok) { console.error(`[FAIL] ${r.status} ${url}`); process.exit(1); }
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, Buffer.from(await r.arrayBuffer()));
fs.writeFileSync(out.replace(/\.hdr$/, '.LICENSE.txt'), `${id} (${res}) from https://polyhaven.com/a/${id}\nLicense: CC0 1.0\nSource: ${url}\n`);
console.log(`[ok] ${id} ${res} -> ${path.relative(ROOT, out)} (${(fs.statSync(out).size / 1e6).toFixed(1)} MB)`);
