// Serves the REAL V7 assets read-only (no copies): /assets_cache/* -> blender_v7/assets_cache/*,
// /kits/* -> blender_v7/assets_cache/v38_pack/kits/*. Windows paths normalised; path traversal refused.
import { defineConfig } from 'vite';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CACHE = path.resolve(HERE, '..', 'blender_v7', 'assets_cache');
const MOUNTS = { '/assets_cache/': CACHE, '/kits/': path.join(CACHE, 'v38_pack', 'kits'),
  '/assets_glb/': path.join(HERE, 'assets_glb') };
const MIME = { '.png': 'image/png', '.jpg': 'image/jpeg', '.gltf': 'model/gltf+json', '.bin': 'application/octet-stream',
  '.glb': 'model/gltf-binary', '.json': 'application/json' };

function v7Assets() {
  return {
    name: 'v7-assets',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const url = decodeURIComponent((req.url || '').split('?')[0]);
        for (const [prefix, base] of Object.entries(MOUNTS)) {
          if (!url.startsWith(prefix)) continue;
          const file = path.resolve(base, url.slice(prefix.length));
          if (!file.startsWith(base) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
            res.statusCode = 404; return res.end(`not found: ${url}`);
          }
          res.setHeader('Content-Type', MIME[path.extname(file).toLowerCase()] || 'application/octet-stream');
          return fs.createReadStream(file).pipe(res);
        }
        next();
      });
    },
  };
}

export default defineConfig({
  root: HERE,
  plugins: [v7Assets()],
  server: { port: 5199, fs: { allow: [HERE, CACHE] } },
  build: { rollupOptions: { input: { episode: path.join(HERE, 'episode.html') } } },
  logLevel: 'warn',
});
