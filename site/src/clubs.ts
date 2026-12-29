// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import { ratings, seasons } from './data';
import { percentages } from './format';

// The season owns names and display order. Only the export order indexes the matrices.
const matrices = ratings?.leagues;
export const leagues = matrices ? seasons[0].divisions.map(division => {
  const matrix = matrices.find(l => l.id === division.id)!;
  const clubs = division.clubs.map(({id, name}) => {
    const index = matrix.clubs.findIndex(c => c.id === id);
    return {...matrix.clubs[index], name, index};
  });
  return {division, clubs, matrix};
}) : [];

export type League = typeof leagues[number];
export type Club = League['clubs'][number];

// Keep the same club on the left when the home side changes.
export function meetings({matrix}: League, a: Club, b: Club) {
  return [percentages(matrix.chances[a.index][b.index]!), percentages(matrix.chances[b.index][a.index]!).reverse()];
}
