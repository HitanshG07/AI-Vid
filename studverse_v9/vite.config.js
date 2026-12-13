import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('.', import.meta.url));
// Serve the whole studverse_v9/ folder so the page can fetch configs/ episodes/ assets/.
export default { root, server: { fs: { allow: [root] } }, logLevel: 'warn' };
