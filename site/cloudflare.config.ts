// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
export default {
  worker: {
    name: "whole-table",
    compatibilityDate: "2026-12-01",
    domains: ['league.squeakyfiddlepro.me'],
    workersDev: false,
    previewUrls: false,
    env: { ASSETS: { type: 'assets' } },
    // Only pages and styles gain from the Worker's compression, so everything else skips it.
    assets: { runWorkerFirst: ["/*", "!/art/*.avif", "!/art/*.webp", "!/art/*.svg", "!/fonts/*", "!/speculation.json", "!/favicon.ico", "!/robots.txt"] },
  },
};
