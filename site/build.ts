// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { brotliCompressSync, constants } from 'node:zlib';
import { asSeason, checkAddresses, expansionBase, load, loadClubs, loadExpansion, loadPredictions, loadSeason } from './src/export.ts';
import { example, exampleClubs, examplePredictions } from './example.ts';
import { covers } from './src/posters.ts';

const [kind, file, forecasts, update, clubFile, ...extra] = process.argv.slice(2);
if (kind === 'release' || kind === 'findings') rmSync('dist', {force: true, recursive: true});
if (extra.length || (forecasts && kind !== 'findings') || !(((kind === 'release' || kind === 'findings') && file) || (kind === 'example' && !file))) {
  throw new Error('Use bun run build, bun run release <export.json> or bun run findings <findings.json> [predictions.json [season-2026.json [clubs.json]]]');
}
const input = file ? JSON.parse(readFileSync(file, 'utf8')) : example();
const data = load(input, kind);
const local = (name: string) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
// The hourly job passes a newer table for the season being played.
const current = kind === 'findings' ? loadSeason(update ? JSON.parse(readFileSync(update, 'utf8')) : local('season-2026.json'), data, '/2026-27') : null;
if (current && current.cutoff < local('season-2026.json').cutoff) throw new Error('The updated table is older than the published one');
const seasons = checkAddresses(current
  ? [current, loadSeason(local('season-2025.json'), data), loadSeason(local('season-2024.json'), data, '/2024-25'),
    loadSeason(local('season-2023.json'), data, '/2023-24'), loadSeason(local('season-2022.json'), data, '/2022-23'),
    loadSeason(local('season-2021.json'), data, '/2021-22'), loadSeason(local('season-2020.json'), data, '/2020-21'),
    loadSeason(local('season-2019.json'), data, '/2019-20'), loadSeason(local('season-2018.json'), data, '/2018-19'),
     loadSeason(local('season-2017.json'), data, '/2017-18'), loadSeason(local('season-2016.json'), data, '/2016-17')]
  : [asSeason(data, '')]);
const expansion = kind === 'findings' ? loadExpansion(local('comparison-2025.json'), data) : null;
const predictions = kind === 'example' ? loadPredictions(examplePredictions(), data)
  : forecasts ? loadPredictions(JSON.parse(readFileSync(forecasts, 'utf8')), data) : null;
const ratings = kind === 'example' ? loadClubs(exampleClubs(seasons[0]), seasons[0])
  : clubFile ? loadClubs(JSON.parse(readFileSync(clubFile, 'utf8')), seasons[0]) : null;

// The fonts only hold these and plain English characters.
const characters = readFileSync(new URL('characters.txt', import.meta.url), 'utf8');

// Browsers keep artwork, fonts and styles for a year, so every link to one carries a version of its contents.
const versions = new Map<string, string>();
function versioned(path: string): string {
  if (!versions.has(path)) {
    if (path.endsWith('.css')) {
      // Do the files a stylesheet names first, so changing one changes the stylesheet's version too.
      writeFileSync(`dist${path}`, readFileSync(`dist${path}`, 'utf8')
        .replace(/(?<=[("'])[\w./-]+\.(?:avif|webp|svg|woff2)(?=[)"'])/g, target => versioned(new URL(target, `https://site${path}`).pathname)));
    }
    versions.set(path, createHash('sha256').update(readFileSync(`dist${path}`)).digest('hex').slice(0, 10));
  }
  return `${path}?v=${versions.get(path)}`;
}

process.env.ASTRO_TELEMETRY_DISABLED = '1';
const { build } = await import('astro');
try {
  // Pass the validated snapshot to the templates once. Never copy the export to dist.
  await build({vite: {define: {__WHOLE_TABLE__: JSON.stringify(data), __SEASONS__: JSON.stringify(seasons),
    __EXPANSION__: JSON.stringify(expansion), __PREDICTIONS__: JSON.stringify(predictions), __CLUBS__: JSON.stringify(ratings)}}});
  const required = new Set(['_headers', 'method/index.html', 'data/index.html',
    'checks/index.html', 'posters/index.html', 'predictions/index.html',
    'art/club-world.svg', 'art/club-orbit.css', 'fonts/archivo.woff2', 'fonts/archivo.txt',
    ...(ratings ? ['clubs/index.html', ...ratings.leagues.flatMap(({clubs}) => clubs.flatMap(({id}) => [
      `clubs/${id}/index.html`, ...clubs.filter(c => c.id > id).map(c => `clubs/${id}/${c.id}/index.html`),
    ]))] : []),
    ...(expansion ? [...seasons, expansion] : seasons).flatMap(({base, pairs, divisions}) => ['/index.html', '/versus/index.html',
      ...pairs.map(({a,b}) => `/versus/${a}/${b}/index.html`), ...divisions.map(d => `/leagues/${d.id}/index.html`)]
      .map(page => `${base}${page}`.slice(1))),
    ...covers.flatMap(c => [`posters/${c}/index.html`, `art/${c}.css`, `art/${c}-print.avif`, `art/${c}-print.webp`]),
    ...(kind === 'findings' ? data.divisions.flatMap(d => [`art/logo-${d.id}.svg`,
      ...['.avif', '.webp', '-1240.avif', '-1240.webp'].map(end => `art/scarf-${d.id}${end}`)]) : []),
    'speculation.json', 'art/leather-96.webp', 'art/leather-440.webp', 'art/leather-768.avif', 'art/leather-768.webp',
    'art/dust.avif', 'art/dust.webp', 'art/motion.css',
    'fonts/barlowcondensed0.woff2', 'fonts/barlowcondensed.txt',
    'fonts/dmsans0.woff2', 'fonts/dmsans1.woff2', 'fonts/dmsans.txt']);
  for (const path of readdirSync('dist', {recursive: true, encoding: 'utf8'})) {
    const directory = path.startsWith(`${expansionBase.slice(1)}/`) ? path.slice(expansionBase.length) : path;
    if (statSync(`dist/${path}`).isDirectory() && (path === expansionBase.slice(1) ||
      /^(?:_astro|fonts|data|method|checks|art|predictions|clubs(?:\/[\w-]+){0,2}|posters(?:\/[\w-]+)?|(?:\d{4}-\d\d\/?)?(?:versus(?:\/[\w-]+){0,2}|leagues(?:\/[\w-]+)?)?)$/.test(directory))) continue;
    if (!required.delete(path) && !/^_astro\/[\w.-]+\.[\w-]+\.(woff2|css)$/.test(path) && !/^(?:fonts\/[\w-]+\.txt|art\/(?:scarf-[\w-]+|knit\d)\.(?:avif|webp)|art\/logo-[\w-]+\.svg)$/.test(path)) {
      throw new Error(`Unexpected public file: ${path}`);
    }
    if (path.endsWith('.html') && /<script\b|<style\b|\sstyle=/i.test(readFileSync(`dist/${path}`, 'utf8'))) {
      throw new Error(`Script or inline style in ${path}`);
    }
    if (path.endsWith('.html') && /<img\b[^>]*\.avif/.test(readFileSync(`dist/${path}`, 'utf8'))) {
      throw new Error(`Image without a WebP fallback in ${path}`);
    }
    if (path.endsWith('.html')) {
      const text = readFileSync(`dist/${path}`, 'utf8').replace(/&#(x?)([\da-f]+);/gi, (_, hex, code) => String.fromCodePoint(parseInt(code, hex ? 16 : 10)));
      const missing = [...new Set(text)].filter(c => c > '~' && !characters.includes(c));
      if (missing.length) throw new Error(`The fonts lack ${missing.join(' ')} in ${path}. Add it to characters.txt and run uv run optimize.py`);
    }
    if (path.endsWith('.css')) versioned(`/${path}`);
    if (path.endsWith('.html')) {
      writeFileSync(`dist/${path}`, readFileSync(`dist/${path}`, 'utf8')
        .replace(/(?<=["\s,])\/(?:art|fonts|_astro)\/[\w.-]+\.(?:avif|webp|svg|woff2|css)(?=["\s,])/g, versioned));
    }
    if (/\.(?:html|css)$/.test(path)) {
      const file = readFileSync(`dist/${path}`);
      writeFileSync(`dist/${path}.br`, brotliCompressSync(file, {params: {
        ...(path.startsWith('clubs/') && {[constants.BROTLI_PARAM_QUALITY]: 6}),
        [constants.BROTLI_PARAM_SIZE_HINT]: file.length, [constants.BROTLI_PARAM_LGWIN]: 22}}));
    }
  }
  if (required.size) throw new Error(`Missing files: ${[...required].join(', ')}`);
} catch (error) {
  rmSync('dist', {force: true, recursive: true});
  throw error;
}
