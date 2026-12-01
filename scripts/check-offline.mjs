import { readdir, readFile, stat } from 'node:fs/promises';
import path from 'node:path';

const root = path.resolve('dist');
const assetReferences = [
  /<(?:script|img|source|video|audio|iframe|embed|object|link|image)\b[^>]*\b(?:src|href|srcset|poster|data)\s*=\s*["'][^"']*https?:\/\//i,
  /url\(\s*["']?https?:\/\//i,
  /@import\s+(?:url\()?["']?https?:\/\//i,
  /\b(?:fetch|import)\s*\(\s*["'`]https?:\/\//i,
  /\bsrc\s*[:=]\s*["'`]https?:\/\//i,
];
const files = [];
const htmlFiles = [];

async function walk(directory) {
  for (const entry of await readdir(directory)) {
    const fullPath = path.join(directory, entry);
    const info = await stat(fullPath);
    if (info.isDirectory()) await walk(fullPath);
    else if (/\.(html|css|js)$/i.test(entry)) {
      files.push(fullPath);
      if (/\.html$/i.test(entry)) htmlFiles.push(fullPath);
    }
  }
}

try {
  await walk(root);
} catch (error) {
  console.error('Offline check failed: dist/ does not exist. Run npm run build first.');
  process.exitCode = 1;
  throw error;
}

const failures = [];
for (const file of files) {
  const content = await readFile(file, 'utf8');
  if (assetReferences.some((pattern) => pattern.test(content))) failures.push(path.relative(root, file));
}

for (const file of htmlFiles) {
  const content = await readFile(file, 'utf8');
  const stylesheetLinks = [...content.matchAll(/<link\b(?=[^>]*\brel=["']stylesheet["'])[^>]*\bhref=["']([^"']+)["'][^>]*>/gi)];
  if (!stylesheetLinks.length) {
    failures.push(`${path.relative(root, file)} (no stylesheet link)`);
    continue;
  }
  for (const [, href] of stylesheetLinks) {
    if (/^(?:[a-z]+:)?\/\//i.test(href) || href.startsWith('/')) {
      failures.push(`${path.relative(root, file)} (stylesheet is not a packaged local file: ${href})`);
      continue;
    }
    const resolved = path.resolve(path.dirname(file), href);
    if (!resolved.startsWith(`${root}${path.sep}`) || !files.includes(resolved)) {
      failures.push(`${path.relative(root, file)} (stylesheet is not included in dist: ${href})`);
    }
  }
  const links = [...content.matchAll(/<a\b[^>]*\bhref=["']([^"'#][^"']*)["'][^>]*>/gi)];
  for (const [, href] of links) {
    if (/^(?:[a-z]+:)?\/\//i.test(href) || /^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith('/')) continue;
    const resolved = path.resolve(path.dirname(file), decodeURIComponent(href.split(/[?#]/, 1)[0]));
    if (!resolved.startsWith(`${root}${path.sep}`) || !(await fileExists(resolved))) {
      failures.push(`${path.relative(root, file)} (local link target is not included in dist: ${href})`);
    }
  }
}

async function fileExists(file) {
  try {
    return (await stat(file)).isFile();
  } catch {
    return false;
  }
}

if (failures.length) {
  console.error(`Offline check failed; external assets or packaging problems found:\n${failures.join('\n')}`);
  process.exitCode = 1;
} else {
  console.log(`Offline check passed: ${files.length} built HTML/CSS/JS files contain no external HTTP(S) asset URLs.`);
}
