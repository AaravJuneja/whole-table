// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import type { Estimate, Export, Placed } from './export';

const percent = new Intl.NumberFormat('en-GB', {style: 'percent', minimumFractionDigits: 1});
export const share = (v: number) => percent.format(v);
// Whole numbers read best, but not where rounding could cross 95.5% or turn "nearly all" into 100%.
const fine = (v: number) => v < .01 || v > .99 || Math.abs(v - .955) < .01;
const runs = (v: number, digits: number) => v.toLocaleString('en-GB', {style: 'percent', maximumFractionDigits: digits});
export const runShare = (v: number) => runs(v, fine(v) ? 3 : 0);
// Both shares of one comparison, equally precise, so they add up to 100% as shown.
export function runShares(a: number) {
  const digits = fine(a) || fine(1 - a) ? 3 : 0;
  const left = Number(a.toFixed(digits + 2));
  return [runs(left, digits), runs(1 - left, digits)];
}
// The gap between two shares as shown, in percentage points.
export const shownGap = (a: number, b: number) => Math.abs(parseFloat(share(a)) - parseFloat(share(b))).toFixed(1);
export const points = (v: number) => `${(v * 100).toFixed(1)} pp`;
export const date = (iso: string) => new Date(iso).toLocaleDateString('en-GB', {dateStyle: 'long', timeZone: 'UTC'});
export const versus = (a: string, b: string, base = '') => `${base}/versus/${[a,b].sort().join('/')}/#reading`;
export const clubPair = (a: string, b: string) => `/clubs/${[a,b].sort().join('/')}/`;

// Give the leftover points to the largest remainders, in home, draw, away order for ties.
export function percentages(chances: number[]) {
  const exact = chances.map(p => Number((p * 100).toFixed(6)));  // without the error of multiplying
  const whole = exact.map(Math.floor);
  const remaining = 100 - whole.reduce((sum, n) => sum + n, 0);
  const order = exact.map((n, i) => ({i, remainder:Number((n - whole[i]).toFixed(6))})).sort((a, b) => b.remainder - a.remainder);
  for (const {i} of order.slice(0, remaining)) whole[i]++;
  return whole;
}

export const ticket = ({season, partial}: {season: string; partial?: boolean}, latest: string) =>
  partial ? 'Season so far' : season < latest ? 'Past season' : 'Latest full season';

export function divisionChecks(cleared: string[], total: number) {
  if (!cleared.length) return 'No division has cleared all its checks yet.';
  if (cleared.length === total) return 'Every division cleared all its checks.';
  const subject = cleared.length === 1 ? 'One division cleared all its checks' : `${cleared.length} divisions cleared all their checks`;
  return `${subject}: ${new Intl.ListFormat('en-GB').format(cleared)}.`;
}

export const olderChecks = (to: string) =>
  `The starting strength and link removal checks don’t include the newest results or corrections yet. They last ran on matches up to ${date(to)}.`;

// Neighbours in the ranking belong together unless every league above the line is separated from every league below it.
export function groups(ranked: {id: string}[], pairs: Export['pairs']) {
  const separated = (a: string, b: string) => pairs.some(p => [p.a, p.b].includes(a) && [p.a, p.b].includes(b) && /stronger/.test(p.status));
  const result: string[][] = [];
  ranked.forEach(({id}, i) => {
    const clear = ranked.slice(0, i).every(above => ranked.slice(i).every(below => separated(above.id, below.id)));
    if (clear) result.push([]);
    result.at(-1)!.push(id);
  });
  return result.map(ids => ({ids, tied: !ids.some((a, i) => ids.slice(i + 1).some(b => separated(a, b)))}));
}

export function verdict(status: Export['pairs'][number]['status'], a: string, b: string) {
  if (status === 'withheld') return `No estimate across these leagues. The results connecting ${a} and ${b} are too thin to put them on one scale.`;
  if (status === 'not_separated') return 'The results do not separate these leagues.';
  return `${status === 'a_stronger' ? a : b} is stronger in this comparison.`;
}

// Only the index zooms in. Groups and clubs on a profile share one scale.
export function rangeScale(scale: 'index' | 'shared' | 'own', rows: {estimate: Estimate}[]) {
  const centre = scale === 'own' ? 0 : 50;
  const span = scale === 'index'
    ? Math.max(20, ...rows.map(({estimate: {low, high}}) =>
        10 * Math.ceil(Math.max(50 - low * 100, high * 100 - 50) / 10)))
    : scale === 'own' ? 100 : 50;
  const ticks = [-1, -.5, 0, .5, 1].map(step => `${centre + step * span}${scale === 'own' ? ' pp' : '%'}`);
  const x = (value: number) => `${(50 + 50 * (value * 100 - centre) / span).toFixed(4)}%`;
  return {ticks, x};
}

export function position({best, worst, of}: Placed['rank']) {
  const ordinal = (n: number) => n + (n >= 11 && n <= 13 ? 'th' : ['', 'st', 'nd', 'rd'][n % 10] || 'th');
  const range = best === worst ? ordinal(best) : `${ordinal(best)} to ${ordinal(worst)}`;
  return `${range} of ${of}`;
}
