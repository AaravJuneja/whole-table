// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import { spawnSync } from 'node:child_process';
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import cloudflare from './cloudflare.config.ts';

// `cf deploy ./dist` leaves out the Worker, so put both in the layout that `cf deploy --prebuilt` reads.
if (!readFileSync('dist/index.html', 'utf8').includes('rel="canonical"')) throw new Error('dist holds the fictional example');
const root = '.cloudflare/output/v1', worker = `${root}/workers/default`;
rmSync(root, {force: true, recursive: true});
mkdirSync(`${worker}/bundle`, {recursive: true});
cpSync('dist', `${worker}/assets`, {recursive: true});
cpSync('worker.js', `${worker}/bundle/worker.js`);
writeFileSync(`${root}/config.json`, JSON.stringify({producer: {name: 'whole-table', version: '1'}, buildContext: {isPreview: false}}));
writeFileSync(`${worker}/worker.config.json`, JSON.stringify({...cloudflare.worker,
  manifest: {type: 'partial', mainModule: 'worker.js', modules: {}}}));
process.exit(spawnSync('cf', ['deploy', '--prebuilt', ...process.argv.slice(2)], {stdio: 'inherit'}).status ?? 1);
