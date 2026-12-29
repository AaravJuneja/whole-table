// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import shirts from './shirts.json';

const colours: Record<string, string[]> = shirts;

export function shirt(id: string) {
  // Keep new clubs selectable before their colours are drawn.
  const [body, trim, cut] = colours[id] ?? ['white', 'purple', 'plain'];
  return {body, trim, cut};
}
