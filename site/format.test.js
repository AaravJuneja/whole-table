import {test, expect} from 'bun:test';
import {closeCalls, clubPair, divisionChecks, olderChecks, percentages, position, runShare, runShares, rangeScale, seasonLink, shownGap, ticket, verdict, versus} from './src/format.ts';

test('club comparisons keep one address and round each match to 100%', () => {
  expect(clubPair('eng-chelsea','eng-arsenal')).toBe('/clubs/eng-arsenal/eng-chelsea/');
  expect(percentages([.5701,.2397,.1903])).toEqual([57,24,19]);
  expect(percentages([.2974,.2776,.425])).toEqual([30,28,42]);
  expect(percentages([.3333,.3333,.3333])).toEqual([34,33,33]);
  expect(percentages([.1855,.2443,.5702])).toEqual([19,24,57]);
  expect(percentages([.555,.225,.22])).toEqual([56,22,22]);
  expect(runShares(.0455)).toEqual(['4.55%','95.45%']);
  expect(runShares(.045)).toEqual(['4.5%','95.5%']);
  expect(runShares(.625)).toEqual(['63%','37%']);
  expect(shownGap(.4934,.3666)).toBe('12.6');
  expect(position({best:13,worst:22,of:24})).toBe('13th to 22nd of 24');
});

test('division checks name only the divisions that cleared them', () => {
  expect(divisionChecks([], 9)).toBe('No division has cleared all its checks yet.');
  expect(divisionChecks(['Championship'], 9)).toBe('One division cleared all its checks: Championship.');
  expect(divisionChecks(['La Liga', 'Serie A'], 9)).toBe('2 divisions cleared all their checks: La Liga and Serie A.');
  const three = ['Championship', 'Ligue 1', 'Serie A'];
  expect(divisionChecks(three, 9)).toBe('3 divisions cleared all their checks: Championship, Ligue 1 and Serie A.');
  expect(divisionChecks(three, 3)).toBe('Every division cleared all its checks.');
});

test('older checks say what they cover', () => {
  expect(olderChecks('2026-12-22')).toEndWith('The other checks shown here cover matches up to 22 December 2026.');
});

test('shares of runs round only where it cannot mislead', () => {
  expect(runShare(.4185)).toBe('42%');
  expect(runShare(.9995)).toBe('99.95%');
  expect(runShare(1)).toBe('100%');
  expect(runShare(.95475)).toBe('95.48%');
  expect(runShare(.95497)).toBe('95.497%');
  expect(runShare(.95903)).toBe('95.9%');
  expect(runShare(.955)).toBe('95.5%');
});

test('both directions share a page and only a separated pair names a stronger league', () => {
  expect(versus('blue', 'amber')).toBe('/versus/amber/blue/#reading');
  expect(versus('amber', 'blue')).toBe(versus('blue', 'amber'));
  expect(verdict('a_stronger', 'Amber', 'Blue')).toBe('Amber is stronger in this comparison.');
  expect(verdict('b_stronger', 'Amber', 'Blue')).toBe('Blue is stronger in this comparison.');
  expect(verdict('not_separated', 'Amber', 'Blue')).toBe('The results do not separate these leagues.');
  expect(verdict('withheld', 'Amber', 'Blue')).toStartWith('No estimate across these leagues.');
});

test('the index includes both ends of every interval and centres on an even contest', () => {
  const rows = [{estimate: {low: .19, value: .48, high: .54}}, {estimate: {low:.52, value:.6, high:.74}}];
  const {ticks, x} = rangeScale('index', rows);
  expect(ticks).toEqual(['10%', '30%', '50%', '70%', '90%']);
  expect(parseFloat(x(.5))).toBe(50);
  expect(parseFloat(x(.19))).toBe(11.25);
  expect(parseFloat(x(.74))).toBe(80);
});

test('a narrow interval uses the same positions for clubs and groups, even when the index zooms in', () => {
  const rows = [{estimate: {low:.55, value:.6, high:.62}}];
  expect(parseFloat(rangeScale('index', rows).x(.6))).toBe(75);
  expect(parseFloat(rangeScale('shared', rows).x(.6))).toBe(60);
});

test('domestic charts show signed percentage points around the local median', () => {
  const {ticks, x} = rangeScale('own', [{estimate:{low:-.2, value:0, high:.2}}]);
  expect(ticks).toEqual(['-100 pp', '-50 pp', '0 pp', '50 pp', '100 pp']);
  expect([-1, -.2, 0, .2, 1].map(v => parseFloat(x(v)))).toEqual([0,40,50,60,100]);
});

const ranked = ['a', 'b', 'c', 'd'].map(id => ({id, name: id.toUpperCase()}));
const pairs = (...close) => ['ab', 'ac', 'ad', 'bc', 'bd', 'cd'].map(key =>
  ({a: key[0], b: key[1], status: close.includes(key) ? 'not_separated' : 'a_stronger'}));

test('overlapping comparisons name only the close calls for that row, in table order', () => {
  const overlap = pairs('bc', 'cd');
  const result = {names: [[], ['C'], ['B', 'D'], ['C']], headline: 'Clear at the top, then two too close to order'};
  expect(closeCalls(ranked, overlap)).toEqual(result);
  const reversed = overlap.reverse().map(({a, b, status}) => ({a: b, b: a, status: status.replace('a_', 'b_')}));
  expect(closeCalls(ranked, reversed)).toEqual(result);
});

test('the headline checks every pair in a run and the lists can skip rows', () => {
  expect(closeCalls(ranked, pairs('ab', 'ac', 'bd', 'cd'))).toEqual({
    headline: 'The top two are too close to order', names: [['B', 'C'], ['A', 'D'], ['A', 'D'], ['B', 'C']],
  });
  expect(closeCalls(ranked, pairs('ac'))).toEqual({
    headline: 'One pair is too close to order', names: [['C'], [], ['A'], []],
  });
  expect(closeCalls(ranked, pairs('ac', 'bd')).headline).toBe('2 of 6 pairs are too close to order');
  const upset = pairs('bc', 'bd', 'cd');
  upset[0].status = 'b_stronger';
  expect(closeCalls(ranked, upset).headline).toBe('3 of 6 pairs are too close to order');
});

test('every pair can be clear or every pair can be too close', () => {
  expect(closeCalls(ranked, pairs())).toEqual({names: [[], [], [], []], headline: 'We can separate every pair of leagues'});
  expect(closeCalls(ranked, pairs('ab', 'ac', 'ad', 'bc', 'bd', 'cd')).headline).toBe('All four leagues are too close to order');
});

test('season tickets keep the page and skip the opening, including at the plain address', () => {
  const bases = ['/2026-27', '', '/2024-25', '/2023-24'];
  for (const path of ['/', '/leagues/premier-league/', '/versus/', '/versus/la-liga/premier-league/']) {
    for (const base of bases) {
      expect(bases.map(target => seasonLink(base + path, base, target)))
        .toEqual(bases.map(target => target === base ? undefined : `${target}${path}#reading`));
    }
  }
});

test('each season gets the right ticket', () => {
  expect([{season: '2026/27', partial: true}, {season: '2025/26'}, {season: '2024/25'}].map(s => ticket(s, '2025/26')))
    .toEqual(['Season so far', 'Latest full season', 'Past season']);
});
