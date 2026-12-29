import {test, expect} from 'bun:test';
import {clubPair, divisionChecks, groups, olderChecks, percentages, position, runShare, runShares, rangeScale, shownGap, ticket, verdict, versus} from './src/format.ts';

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
  expect(olderChecks('2026-12-22')).toEndWith('The others last ran on matches up to 22 December 2026.');
});

test('shares of runs round only where it cannot mislead', () => {
  expect(runShare(.4185)).toBe('42%');
  expect(runShare(.9995)).toBe('99.95%');
  expect(runShare(1)).toBe('100%');
  expect(runShare(.95475)).toBe('95.475%');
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

test('groups break only where every league above is separated from every league below', () => {
  const ranked = ['a', 'b', 'c', 'd'].map(id => ({id}));
  const pairs = (...separated) => ['a/b', 'a/c', 'a/d', 'b/c', 'b/d', 'c/d'].map(key =>
    ({a: key[0], b: key[2], status: separated.includes(key) ? 'a_stronger' : 'not_separated'}));
  expect(groups(ranked, pairs('a/b', 'a/c', 'a/d'))).toEqual([{ids: ['a'], tied: true}, {ids: ['b', 'c', 'd'], tied: true}]);
  expect(groups(ranked, pairs('a/b', 'a/c', 'a/d', 'b/d'))).toEqual([{ids: ['a'], tied: true}, {ids: ['b', 'c', 'd'], tied: false}]);
  expect(groups(ranked, pairs('a/c', 'a/d'))).toEqual([{ids: ['a', 'b', 'c', 'd'], tied: false}]);
  expect(groups(ranked, pairs())).toEqual([{ids: ['a', 'b', 'c', 'd'], tied: true}]);
  // The same result whichever league of a pair is listed first.
  const turned = pairs('a/b', 'a/c', 'a/d').map(({a, b, status}) => ({a: b, b: a, status: status.replace('a_', 'b_')}));
  expect(groups(ranked, turned)).toEqual([{ids: ['a'], tied: true}, {ids: ['b', 'c', 'd'], tied: true}]);
});

test('each season gets the right ticket', () => {
  expect([{season: '2026/27', partial: true}, {season: '2025/26'}, {season: '2024/25'}].map(s => ticket(s, '2025/26')))
    .toEqual(['Season so far', 'Latest full season', 'Past season']);
});
