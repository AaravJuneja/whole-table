// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import { defineConfig } from 'astro/config';
import cloudflare from './cloudflare.config.ts';

export default defineConfig({
  site: `https://${cloudflare.worker.domains[0]}`,
  output: 'static',
  build: { inlineStylesheets: 'never' },
});
