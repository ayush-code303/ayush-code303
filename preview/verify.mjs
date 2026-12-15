import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');

const readme = fs.readFileSync(path.join(ROOT, 'README.md'), 'utf8');
const refs = [...readme.matchAll(/src="([^"]+)"/g)].map((m) => m[1]);

if (refs.length === 0) {
  console.error('No SVG assets found in README.md');
  process.exit(1);
}

for (const ref of refs) {
  if (/^https?:\/\//.test(ref)) continue;
  const full = path.join(ROOT, ref);
  if (!fs.existsSync(full)) {
    console.error(`Missing asset referenced in README.md: ${ref}`);
    process.exit(1);
  }
  const content = fs.readFileSync(full, 'utf8');
  if (!content.trim().startsWith('<svg') || !content.trim().endsWith('</svg>')) {
    console.error(`Invalid SVG file: ${ref}`);
    process.exit(1);
  }
}

console.log(`Verified ${refs.length} profile assets in README.md`);
