// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import type { Estimate, Export, Placed } from './export';

const percent = new Intl.NumberFormat('en-GB', {style: 'percent', minimumFractionDigits: 1});
export const share = (v: number) => percent.format(v);
// Whole numbers read best, but not where rounding could cross 95.5% or turn "nearly all" into 100%.
const fine = (v: number) => v < .01 || v > .99 || Math.abs(v - .955) < .01;
const runs = (v: number, digits: number) => v.toLocaleString('en-GB', {style: 'percent', maximumFractionDigits: digits});
// The fewest decimals that keep a share on its own side of 0%, 95.5% and 100%.
const decimals = (v: number) => !fine(v) ? 0 : [1, 2, 3].find(d => {
  const shown = parseFloat(runs(v, d));
  return (shown >= 95.5) === (v >= .955) && (shown > 0) === (v > 0) && (shown < 100) === (v < 1);
}) ?? 3;
export const runShare = (v: number) => runs(v, decimals(v));
// Both shares of one comparison, equally precise, so they add up to 100% as shown.
export function runShares(a: number) {
  const digits = Math.max(decimals(a), decimals(1 - a));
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

// Only the season prefix changes. The latest full season has an empty prefix.
export const seasonLink = (path: string, base: string, target: string) =>
  base === target ? undefined : `${target}${path.slice(base.length)}#reading`;

export const ticket = ({season, partial}: {season: string; partial?: boolean}, latest: string) =>
  partial ? 'Season so far' : season < latest ? 'Past season' : 'Latest full season';

export function divisionChecks(cleared: string[], total: number) {
  if (!cleared.length) return 'No division has cleared all its checks yet.';
  if (cleared.length === total) return 'Every division cleared all its checks.';
  const subject = cleared.length === 1 ? 'One division cleared all its checks' : `${cleared.length} divisions cleared all their checks`;
  return `${subject}: ${new Intl.ListFormat('en-GB').format(cleared)}.`;
}

export const olderChecks = (to: string) =>
  `The direct links check uses the current results. The other checks shown here cover matches up to ${date(to)}.`;

// A league can be too close to two others even when we can separate those two.
export function closeCalls(ranked: {id: string; name: string}[], pairs: Export['pairs']) {
  const close = pairs.filter(p => p.status === 'not_separated');
  const together = (x: string, y: string) => close.some(({a, b}) => (a === x && b === y) || (b === x && a === y));
  const names = ranked.map(row => ranked.filter(other => together(row.id, other.id)).map(other => other.name));
  if (!close.length) return {names, headline: 'We can separate every pair of leagues'};

  // The highest average need not win every comparison. Check before calling it clear.
  const first = ranked[0]!.id;
  const clear = pairs.filter(p => (p.a === first && p.status === 'a_stronger') ||
    (p.b === first && p.status === 'b_stronger')).length === ranked.length - 1;
  const run: string[] = [];
  for (const {id} of ranked.slice(clear ? 1 : 0)) {
    if (!run.every(other => together(id, other))) break;
    run.push(id);
  }
  const count = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven'][run.length] ?? run.length;
  if (run.length === ranked.length) return {names, headline: `All ${count} leagues are too close to order`};
  if (run.length >= 2) return {names, headline: clear
    ? `Clear at the top, then ${count} too close to order`
    : `The top ${count} are too close to order`};
  return {names, headline: close.length === 1 ? 'One pair is too close to order' : `${close.length} of ${pairs.length} pairs are too close to order`};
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
