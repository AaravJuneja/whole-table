import {test, expect} from 'bun:test';
import {mkdtempSync, writeFileSync, rmSync, existsSync, readFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {asSeason, checkAddresses, load, loadClubs, loadExpansion, loadPredictions, loadSeason} from './src/export.ts';
import {example, exampleClubs} from './example.ts';

const release = () => ({...example(), kind: 'release'});

const current = asSeason(load(example(), 'example'), '');
test('club matrices use their own order and allow four-place rounding', () => {
  const input = exampleClubs(current);
  input.inputs = 'a'.repeat(64);
  input.leagues.reverse();
  input.leagues[0].chances[0][1] = [.5701,.2397,.1903];
  const {leagues} = loadClubs(input, current);
  expect(leagues[0].chances[0][1]).toEqual([.5701,.2397,.1903]);
  expect(leagues.flatMap(l => l.clubs)).toHaveLength(178);
  expect(leagues.reduce((n,l) => n+l.clubs.length*(l.clubs.length-1)/2,0)).toBe(1689);
});

for (const [reason, change] of Object.entries({
  'wrong season': data => data.season = '2025/26',
  'late league': (_,l) => l.asOf = '2099-01-01',
  'invalid checksum': data => data.inputs = '123',
  'missing division': data => data.leagues.pop(),
  'duplicate division': data => data.leagues[1] = data.leagues[0],
  'duplicate club': (_,l) => l.clubs[0] = l.clubs[1],
  'different division': (data,l) => l.clubs[0].id = data.leagues[1].clubs[0].id,
  'wrong rank count': (_,l) => l.clubs[0].rank.of++,
  'reversed positions': (_,l) => l.clubs[0].rank.best = 9,
  'invalid strength': (_,l) => l.clubs[0].strength.low = .99,
  'short row': (_,l) => l.chances[0].pop(),
  'missing row': (_,l) => l.ahead.pop(),
  'missing meeting': (_,l) => l.chances[0][1] = null,
  'self comparison': (_,l) => l.ahead[1][1] = 0,
  'impossible total': (_,l) => l.chances[0][1] = [.5,.25,.251],
  'negative chance': (_,l) => l.chances[0][1] = [.5,-.1,.6],
  'inconsistent shares': (_,l) => l.ahead[1][0] = l.ahead[0][1] = .6,
  'nobody ahead': (_,l) => l.ahead = l.ahead.map(row => row.map(v => v === null ? null : 0)),
  'reversed leads': (_,l) => l.ahead = l.ahead.map((row,i) => row.map((_,j) => l.ahead[j][i])),
  'too many decimals': (_,l) => [l.ahead[0][1], l.ahead[1][0]] = [.9549996,.0450004],
  'date in the future': data => data.asOf = data.leagues[0].asOf = '2099-01-01',
  'decimals on one side': (_,l) => l.ahead[0][1] = .9549999999,
  'date before the season': data => data.leagues[0].asOf = '2020-01-01',
  'leader ranked last': (_,l) => {
    const n = l.clubs.length, a = l.ahead.findIndex(row => row.some(v => v >= .955)), b = l.ahead[a].findIndex(v => v >= .955);
    l.clubs[a].rank = {best: n, worst: n, of: n};
    l.clubs[b].rank = {best: 1, worst: 1, of: n};
  },
  'date no division has': data => data.asOf = '2026-01-01',
})) test(`reject club export: ${reason}`, () => {
  const input = exampleClubs(current);
  change(input,input.leagues[0]);
  expect(() => loadClubs(input,current)).toThrow();
});

test('fixture round trips, including domestic profile, withheld table and deduction', () => {
  const input = JSON.parse(JSON.stringify(example()));
  const {divisions, pairs} = load(input, 'example');
  expect(input).toEqual(example());
  expect(divisions.filter(d => d.state === 'domestic')).toHaveLength(1);
  expect(divisions.some(d => d.finalTable.status === 'withheld')).toBeTrue();
  expect(divisions.some(d => d.finalTable.rows?.some(r => r.adjustment < 0))).toBeTrue();
  expect(pairs.filter(p => p.status === 'withheld')).toHaveLength(8);
  expect(pairs.filter(p => p.status === 'not_separated')).toHaveLength(23);
  expect(pairs.some(p => p.status === 'a_stronger' &&
    divisions.find(d => d.id === p.a).figures.whole.low < divisions.find(d => d.id === p.b).figures.whole.high)).toBeTrue();
  expect(() => load(release(), 'release')).not.toThrow();
});

test('not rated, without a shared estimate, rank, or match links', () => {
  const data = release();
  const d = data.divisions.at(-1);
  d.state = 'not_rated';
  d.reason = 'The list of clubs is not confirmed.';
  delete d.figures;
  for (const club of d.clubs) delete club.estimate;
  const other = data.divisions.find(x => x.id === d.evidence.opponents[0].division).evidence;
  other.opponents = other.opponents.filter(o => o.division !== d.id);
  other.direct.matches -= d.evidence.direct.matches;
  other.largest.share = other.largest.matches / other.direct.matches;
  d.evidence.direct = {matches: 0, ownClubs: 0};
  d.evidence.opponents = [];
  delete d.evidence.largest;
  expect(() => load(data, 'release')).not.toThrow();
  d.clubs[0].estimate = data.divisions[0].clubs[0].estimate;
  expect(() => load(data, 'release')).toThrow();
});

test('zero matches require a reason and forbid all calibration figures', () => {
  const data = release();
  const row = data.accuracy.calibration.at(-1);
  row.results = 0;
  delete row.observed;
  delete row.expected;
  expect(load(data, 'release').accuracy.calibration.at(-1)).toEqual(row);
  for (const field of ['observed', 'expected', 'standardized']) {
    row[field] = 0;
    expect(() => load(data, 'release')).toThrow();
    delete row[field];
  }
  delete row.reason;
  expect(() => load(data, 'release')).toThrow();
});

test('inclusive threshold and tied draws for either direction', () => {
  const data = release();
  const p = data.pairs[0];
  Object.assign(p, {aAhead: .955, bAhead: .044, status: 'a_stronger'});
  expect(() => load(data, 'release')).not.toThrow();
  Object.assign(p, {aAhead: .044, bAhead: .955, status: 'b_stronger'});
  expect(() => load(data, 'release')).not.toThrow();
  Object.assign(p, {aAhead: .044, bAhead: .95475, status: 'not_separated'});
  expect(() => load(data, 'release')).not.toThrow();
});

for (const [name, change] of Object.entries({
  'wrong version': d => d.version++,
  'extra field': d => d.divisions[0].clubs[0].estimate.rank = 1,
  'unknown state': d => d.divisions[0].state = 'ranked',
  'unsafe source': d => d.sources[0].url = 'javascript:alert(0)',
  'not a date': d => d.cutoff = '2025-02-30',
  'invalid chronology': d => d.computedOn = '2023-01-01',
  'wrong order': d => d.divisions.reverse(),
  'duplicate club': d => d.divisions[0].clubs[1].id = d.divisions[0].clubs[0].id,
  'missing pair': d => d.pairs.pop(),
  'duplicate pair': d => d.pairs[1] = d.pairs[0],
  'unknown ID': d => d.pairs[0].a = 'absent',
  'reversed IDs': d => [d.pairs[0].a, d.pairs[0].b] = [d.pairs[0].b, d.pairs[0].a],
  'missing bAhead': d => delete d.pairs[0].bAhead,
  'both ahead': d => d.pairs[0].bAhead = .8,
  'wrong verdict': d => d.pairs[0].status = 'b_stronger',
  'withheld number': d => d.pairs.at(-1).bAhead = 0,
  'domestic pair': d => Object.assign(d.pairs.at(-1), {...d.pairs[0], a:'stars', b:'twilight'}),
  'rank missing': d => delete d.divisions[0].rank,
  'rank scope': d => d.divisions[0].rank.of = 9,
  'rank endpoints': d => d.divisions[0].rank.best = 7,
  'domestic rank': d => d.divisions.at(-1).rank = d.divisions[0].rank,
  'domestic whole': d => d.divisions.at(-1).figures.whole = d.divisions[0].figures.whole,
  'wrong scale': d => d.divisions[0].figures.scale = 'own',
  'wrong thirds': d => d.divisions[0].figures.thirds.middle++,
  'invalid interval': d => d.divisions[0].figures.whole.low = .95,
  'wrong match count': d => d.divisions[0].evidence.direct.matches++,
  'missing note': d => d.divisions[1].evidence.domestic.notes.pop(),
  'missing link check': d => d.divisions[0].checks.pop(),
  'wrong share': d => d.divisions[0].evidence.largest.share = .95,
  'missing residual reason': d => delete d.accuracy.calibration.at(-1).reason,
  'positive results without observed share': d => delete d.accuracy.calibration[1].observed,
  'positive results without expected share': d => delete d.accuracy.calibration[0].expected,
  'residual with reason': d => d.accuracy.calibration.at(-1).standardized = 0,
  'missing score': d => d.accuracy.scores.pop(),
  'residual above its exact limit': d => d.accuracy.calibration[0].standardized = 2.600001,
  'untested third': d => {delete d.accuracy.calibration[8].standardized; d.accuracy.calibration[8].reason = 'No variance.';},
  'missing UEFA row': d => d.accuracy.calibration.shift(),
  'untested cup row of a placed division': d => {delete d.accuracy.calibration.at(-2).standardized; d.accuracy.calibration.at(-2).reason = 'No variance.';},
  'tested family without a limit': d => delete d.accuracy.limits.third,
  'wrong points': d => d.divisions[0].finalTable.rows[0].points++,
  'unbalanced goals': d => d.divisions[0].finalTable.rows[0].goalsFor++,
  'wrong games played': d => d.divisions[0].finalTable.rows[0].played++,
  'duplicate position': d => d.divisions[0].finalTable.rows[1].position = 1,
  'partial table': d => d.divisions[0].finalTable.rows.pop(),
})) test(`reject ${name}`, () => {
  const data = release();
  change(data);
  expect(() => load(data, 'release')).toThrow();
});

for (const [name, change, message] of [
  ['invented data', d => d.kind = 'example', 'Expected release data'],
  ['missing global', d => d.checks.pop(), 'Missing Release check'],
  ['repeated global', d => d.checks.push(d.checks[0]), 'Duplicate Release check'],
  ['failed global', d => d.checks[0].status = 'fail', 'known-answers: fail'],
  ['global under review', d => d.checks[1].status = 'review', 'log-loss-elo: review'],
  ['missing second tier', d => d.divisions[7].checks.pop(), 'Missing stars check calibration-cup'],
  ['repeated division', d => d.divisions[0].checks.push(d.divisions[0].checks[1]), 'Duplicate aster check'],
  ['failed division', d => d.divisions[0].checks[1].status = 'fail', 'direct-links: fail'],
  ['division under review', d => d.divisions[7].checks.at(-1).status = 'review', 'calibration-cup: review'],
]) test(`release command refuses ${name} before building`, () => {
  const cwd = mkdtempSync(join(tmpdir(), 'whole-table-'));
  try {
    const data = release();
    change(data);
    writeFileSync(join(cwd, 'test.json'), JSON.stringify(data));
    const result = spawnSync('node', [join(import.meta.dir, 'build.ts'), 'release', 'test.json'], {cwd, encoding: 'utf8'});
    expect(result.status).toBe(1);
    expect(result.stderr).toContain(message);
    expect(existsSync(join(cwd, 'dist'))).toBeFalse();
  } finally {
    rmSync(cwd, {recursive: true});
  }
});

const findings = () => {
  const data = {...example(), kind: 'findings'};
  const names = {'known-answers': 'Known-answer simulations', 'log-loss-elo': 'Log loss versus Elo', 'log-loss-base-rates': 'Log loss versus base rates',
    'calibration-uefa': 'UEFA calibration', 'calibration-thirds': 'League thirds calibration', 'starting-strength': 'Starting strength',
    'direct-links': 'Direct links', 'link-removal': 'Link removal', 'calibration-cup': 'Cup calibration'};
  for (const d of data.divisions) {
    for (const key of ['figures', 'rank']) delete d[key];
    Object.assign(d, {state: 'not_rated', reason: 'The forecasts failed a check.'});
    for (const club of d.clubs) delete club.estimate;
  }
  data.pairs = data.pairs.map(({a, b}) => ({a, b, status: 'withheld'}));
  const {calibration, differences} = data.accuracy;
  for (const [i, value] of [.98 - .99, .98 - 1.04].entries()) differences[i].value = value;
  calibration.find(r => r.group === 'top').standardized = 2.31;
  delete calibration.at(-1).reason;
  calibration.at(-1).standardized = .1;
  const show = (check, status, value, limit) => Object.assign(check, {status, values: [{label: 'Result', value, limit}]});
  const [, elo, base, uefa, thirds] = data.checks;
  show(elo, 'pass', '-0.010000', 'At most 0');
  show(base, 'pass', '-0.060000', 'Below 0');
  show(uefa, 'pass', '0.8300', 'At most 2.6000');
  show(thirds, 'fail', '2.3100', 'At most 2.3000');
  show(data.divisions[7].checks.at(-1), 'pass', '-0.2400', 'Absolute value at most 2.2000');
  show(data.divisions[8].checks.at(-1), 'pass', '0.1000', 'Absolute value at most 2.2000');
  for (const c of [...data.checks, ...data.divisions.flatMap(d => d.checks)]) c.name = names[c.id];
  return data;
};

test('findings report a failed check without placing a division', () => {
  expect(() => load(findings(), 'findings')).not.toThrow();
  expect(() => load(findings(), 'release')).toThrow('Expected release data');
  expect(() => load({...findings(), kind: 'release'}, 'release')).toThrow('calibration-thirds: fail');
});

const third = d => d.accuracy.calibration.find(r => r.group === 'top');
for (const [name, change, message] of [
  ['every check passing', d => {third(d).standardized = 1; Object.assign(d.checks[4], {status: 'pass', values: [{label: 'Result', value: '1.0000', limit: 'At most 2.3000'}]});}, 'No failed check'],
  ['a failure its figures do not show', d => third(d).standardized = 1, 'calibration-thirds disagrees'],
  ['a hidden failure', d => d.accuracy.calibration[0].standardized = -2.7, 'calibration-uefa disagrees'],
  ['a failure marked as under review', d => d.checks[4].status = 'review', 'calibration-thirds disagrees'],
  ['an unregistered check', d => d.checks.push({...d.checks[4], id: 'other'}), 'Unexpected Release check other'],
  ['an unregistered division check', d => d.divisions[0].checks.push({...d.checks[4], id: 'other'}), 'Unexpected aster check other'],
  ['a renamed failure', d => d.checks[4].name = 'UEFA calibration', 'calibration-thirds has the wrong name'],
  ['swapped figures', d => [d.checks[3].values, d.checks[4].values] = [d.checks[4].values, d.checks[3].values], 'disagrees'],
  ['a passing cup check marked as failed', d => d.divisions[8].checks.at(-1).status = 'fail', 'calibration-cup disagrees'],
  ['a missing pooled score', d => d.accuracy.scores[0].group = 'All matches', 'Missing All cross-division matches'],
  ['a pooled score that does not add up', d => d.accuracy.scores[0].model = 1, 'score does not add up'],
  ['a difference the scores do not show', d => d.accuracy.differences[0].value = -.02, 'Elo difference disagrees'],
  ['failed simulations', d => d.checks[0].status = 'review', 'known-answers did not pass'],
  ['a placed division', d => d.divisions[0] = {...example().divisions[0], rank: {best: 1, worst: 1, of: 1}}, 'must not place'],
  ['a club estimate', d => d.divisions[0].clubs[0].estimate = {value: .5, low: .4, high: .6}, 'estimate'],
]) test(`findings refuse ${name}`, () => {
  const data = findings();
  change(data);
  expect(() => load(data, 'findings')).toThrow(message);
});

test('the pooled score is found by name, not position', () => {
  const data = findings();
  data.accuracy.scores.reverse();
  expect(() => load(data, 'findings')).not.toThrow();
});

const order = data => ({pairs: data.pairs.map(({a, b}) =>
  ({a, b, status: 'not_separated', gap: {value: 0, low: -.1, high: .1}, aAhead: .5, bAhead: .5})),
divisions: data.divisions.map(d => ({id: d.id, whole: {value: .5, low: .4, high: .6}, rank: {best: 1, worst: 9, of: 9},
  unresolved: d.checks.some(c => c.status !== 'pass')}))});

const later = data => {
  const {version, inputsFrom, cutoff, computedOn, model} = data, {divisions, pairs} = order(data);
  return {version, kind: 'experimental', season: '2025/26', inputsFrom, cutoff, computedOn, model, pairs,
    divisions: data.divisions.map(({state, reason, ...d}, i) => ({...d, ...divisions[i]}))
      .map(d => ({...d, unresolved: d.checks.some(c => c.status !== 'pass'),
        evidence: {...d.evidence, window: {...d.evidence.window, to: '2025/26'}}}))};
};

test('a later season lists the same divisions with its own order', () => {
  const data = findings(), season = loadSeason(later(data), data);
  expect([season.base, season.season, season.divisions.length, season.pairs.length]).toEqual(['', '2025/26', 9, 36]);
  expect(season.order.map(d => d.id)).toEqual(data.divisions.map(d => d.id));
});

const historicalArchive = (year = 2023) => JSON.parse(readFileSync(new URL(`./season-${year}.json`, import.meta.url), 'utf8'));
function historicalFindings() {
  const {divisions, pairs} = JSON.parse(readFileSync(new URL('./season-2024.json', import.meta.url), 'utf8'));
  return {...findings(), divisions, pairs};
}

test('a cancelled match changes the final table total but does not leave a season in progress', () => {
  const data = historicalArchive(2025);
  const {evidence: {domestic}, finalTable: {rows}} = data.divisions[0];
  domestic.used--;
  domestic.cancelled = 1;
  data.counted.leagues--;
  expect(() => loadSeason(data, historicalFindings())).toThrow('final table totals disagree');

  // Treat one 0-0 draw as a fixture that never took place.
  for (const row of rows.filter(r => r.drawn > 0).slice(0, 2)) {
    row.played--;
    row.drawn--;
    row.points--;
  }
  const season = loadSeason(data, historicalFindings());
  expect(season.divisions[0].evidence.domestic.cancelled).toBe(1);
  expect([season.partial, season.label]).toEqual([false, '2025/26']);

  domestic.used--;
  data.counted.leagues--;
  expect(() => loadSeason(data, historicalFindings())).toThrow('inconsistent match evidence');
});

for (const year of [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023]) {
  const name = `${year}/${String(year + 1).slice(-2)}`, base = `/${name.replace('/', '-')}`;
  test(`the validated ${name} archive has all nine divisions and 36 comparisons`, () => {
    const season = loadSeason(historicalArchive(year), historicalFindings(), base);
    expect([season.base, season.label, season.partial, season.divisions.length, season.pairs.length])
      .toEqual([base, name, false, 9, 36]);
  });
  test(`the ${name} archive refuses a different fit`, () => {
    const archive = historicalArchive(year);
    archive.model.inputManifest = '0'.repeat(64);
    expect(() => loadSeason(archive, historicalFindings(), base)).toThrow('must match the reviewed archive');
  });
}

for (const [reason, change] of Object.entries({
  'all direct matches on one club': (_, d) => {
    const {direct, largest} = d.evidence;
    direct.ownClubs = 1;
    largest.clubs = largest.clubs.slice(0, 1);
    largest.matches = direct.matches;
    largest.share = 1;
  },
  'a withheld final table': (_, d) => d.finalTable = {status: 'withheld', reason: 'Incomplete'},
  'a missing league match': (_, d) => {
    d.evidence.domestic.used--;
    d.evidence.domestic.notes.push('One match was not played.');
  },
  'a failed check': (_, d) => { d.checks[0].status = 'fail'; d.unresolved = true; },
})) test(`the historical archive refuses ${reason}`, () => {
  const archive = historicalArchive();
  change(archive, archive.divisions[0]);
  expect(() => loadSeason(archive, historicalFindings(), '/2023-24')).toThrow('must match the reviewed archive');
});

// One division has played a single round of goalless draws.
const unfinished = data => {
  const season = structuredClone(later(data));
  season.season = '2026/27';
  for (const d of season.divisions) d.evidence.window.to = '2026/27';
  const d = season.divisions.find(d => d.finalTable.rows);
  const {domestic} = d.evidence;
  for (const row of d.finalTable.rows) Object.assign(row, {played: 1, won: 0, drawn: 1, lost: 0, goalsFor: 0, goalsAgainst: 0, adjustment: 0, points: 1});
  domestic.notes = [];
  domestic.used = d.finalTable.rows.length / 2;
  domestic.remaining = domestic.expected - domestic.used;
  return [season, d];
};

test('a season in progress says how many matches are left', () => {
  const data = findings(), [season, d] = unfinished(data);
  const loaded = loadSeason(season, data, '/2026-27');
  expect([loaded.base, loaded.partial, loaded.label]).toEqual(['/2026-27', true, '2026/27 so far']);
  d.evidence.domestic.used--;
  expect(() => loadSeason(season, data, '/2026-27')).toThrow('inconsistent match evidence');
  d.evidence.domestic.used++;
  d.finalTable.rows[0].played++, d.finalTable.rows[0].drawn++, d.finalTable.rows[0].points++;
  d.finalTable.rows[1].played++, d.finalTable.rows[1].drawn++, d.finalTable.rows[1].points++;
  expect(() => loadSeason(season, data, '/2026-27')).toThrow('final table totals disagree');
  const [incomplete, division] = unfinished(data);
  delete division.evidence.domestic.remaining;
  expect(() => loadSeason(incomplete, data, '/2026-27')).toThrow('final table totals disagree');
  division.evidence.domestic.expected = division.evidence.domestic.used;
  expect(() => loadSeason(incomplete, data, '/2026-27')).toThrow('wrong number of league matches');
});

test('an update after matches says what its checks and scores cover', () => {
  const data = findings(), [season] = unfinished(data);
  const leagues = season.divisions.reduce((sum, d) => sum + d.evidence.domestic.used, 0);
  Object.assign(season, {counted: {leagues, uefa: 3, cups: 0, unconfirmed: 1}, checkedTo: season.cutoff});
  expect(loadSeason(season, data, '/2026-27')).toMatchObject({counted: {unconfirmed: 1}, checkedTo: season.cutoff});
  // The newest result can be withdrawn after the checks have used it.
  expect(loadSeason({...season, checkedTo: '2099-01-01'}, data, '/2026-27').checkedTo).toBe('2099-01-01');
  expect(() => loadSeason({...season, counted: {...season.counted, leagues: leagues + 1}}, data, '/2026-27')).toThrow('match counts disagree');
  expect(() => loadSeason({...season, counted: {...season.counted, unconfirmed: leagues + 1}}, data, '/2026-27')).toThrow('match counts disagree');
});

test('the season of the forecast checks is finished', () => {
  const data = findings();
  data.divisions[0].evidence.domestic.remaining = 1;
  expect(() => asSeason(data, '/2024-25')).toThrow('still has matches to play');
});

test('the latest full season has the plain addresses', () => {
  const data = findings();
  const all = (partial, full, old) => [loadSeason(unfinished(data)[0], data, partial), loadSeason(later(data), data, full), asSeason(data, old)];
  expect(checkAddresses(all('/2026-27', '', '/2024-25'))).toHaveLength(3);
  expect(() => checkAddresses(all('/2026-27', '', ''))).toThrow('Duplicate season address');
  expect(() => checkAddresses(all('/2024-25', '', '/2026-27'))).toThrow('wrong address');
  expect(() => checkAddresses(all('', '/2025-26', '/2024-25'))).toThrow('latest full season');
  expect(() => checkAddresses(all('/2026-27', '/2025-26', ''))).toThrow('latest full season');
  expect(() => checkAddresses(all('/2026-27', '', '/2024-25').reverse())).toThrow('newest first');
});

// A valid order in which the second league of the first pair is ahead.
const second = s => {
  const [a, b] = [s.pairs[0].a, s.pairs[0].b].map(id => s.divisions.find(d => d.id === id));
  Object.assign(a, {whole: {value: .4, low: .3, high: .5}, rank: {best: 2, worst: 9, of: 9}});
  Object.assign(b, {whole: {value: .6, low: .5, high: .7}, rank: {best: 1, worst: 8, of: 9}});
  for (const p of s.pairs) p.gap = {value: s.divisions.find(d => d.id === p.a).whole.value - s.divisions.find(d => d.id === p.b).whole.value, low: -1, high: 1};
  Object.assign(s.pairs[0], {status: 'b_stronger', aAhead: .03, bAhead: .97});
  s.pairs[0].gap.high = -.01;
  return [a, b];
};

// The order `research/season.py` would write for these runs, with one share per league in each.
const summarise = (data, runs) => {
  const season = structuredClone(later(data)), n = runs.length;
  season.model.draws = 2 * n;
  const estimate = values => {
    const v = values.toSorted((x, y) => x - y), at = q => { const i = q * (n - 1), k = Math.floor(i); return v[k] + (i - k) * ((v[k+1] ?? v[k]) - v[k]); };
    return {value: v.reduce((sum, x) => sum + x, 0) / n, low: at(.05), high: at(.95)};
  };
  const ranks = runs.map(run => run.map(x => 1 + run.filter(y => y > x).length));
  for (const [i, d] of season.divisions.entries()) {
    const r = ranks.map(run => run[i]).sort((x, y) => x - y);
    Object.assign(d, {whole: estimate(runs.map(run => run[i])), rank: {best: r[Math.ceil(.05 * n) - 1], worst: r[Math.ceil(.95 * n) - 1], of: 9}});
  }
  for (const p of season.pairs) {
    const [a, b] = [p.a, p.b].map(id => season.divisions.findIndex(d => d.id === id)), gaps = runs.map(run => run[a] - run[b]);
    const aAhead = gaps.filter(g => g > 0).length / n, bAhead = gaps.filter(g => g < 0).length / n;
    Object.assign(p, {status: aAhead >= .955 ? 'a_stronger' : bAhead >= .955 ? 'b_stronger' : 'not_separated', gap: estimate(gaps), aAhead, bAhead});
  }
  return season;
};

test('no ordinary set of model runs is refused', () => {
  const data = findings();
  let seed = 1;
  const random = () => (seed = seed * 48271 % 2147483647) / 2147483647;
  for (let trial = 0; trial < 60; trial++) {
    const spread = random() ** 2 * .3, own = Array.from({length: 9}, () => [.35 + .3 * random(), random() ** 3 * .1]);
    const runs = Array.from({length: 400}, () => { const all = random() - .5; return own.map(([mean, sd]) => mean + spread * all + sd * (random() - .5)); });
    expect(() => loadSeason(summarise(data, runs), data)).not.toThrow();
  }
});

test('either league of a pair can be the stronger one', () => {
  const data = findings(), season = structuredClone(later(data)), [a, b] = second(season);
  [a.whole, b.whole, a.rank, b.rank] = [b.whole, a.whole, b.rank, a.rank];
  for (const p of season.pairs) p.gap.value *= p === season.pairs[0] || ![p.a, p.b].some(id => [a.id, b.id].includes(id)) ? 1 : -1;
  Object.assign(season.pairs[0], {status: 'a_stronger', aAhead: .97, bAhead: .03, gap: {value: .2, low: .01, high: 1}});
  expect(() => loadSeason(season, data)).not.toThrow();
});

test('ranks and gaps must agree with a pair whose second league is ahead', () => {
  const data = findings(), attempt = change => {
    const season = structuredClone(later(data)), [a, b] = second(season);
    change(a, b, season.pairs[0]);
    return () => loadSeason(season, data);
  };
  expect(attempt(() => {})).not.toThrow();
  expect(attempt((a, b) => (a.rank.worst = 3, b.rank.best = 3))).not.toThrow();
  expect(attempt((a, b) => (a.rank.worst = 3, b.rank.best = 4))).toThrow('the ranks contradict the pair');
  expect(attempt((a, b, p) => p.gap.high = 0)).not.toThrow();
  for (const gap of [{value: -.19}, {value: .2, high: .3}, {high: .01}]) {
    expect(attempt((a, b, p) => Object.assign(p.gap, gap))).toThrow('the gap contradicts the estimates');
  }
});

const lead = (s, value) => {
  s.divisions[0].whole.value += value;
  for (const p of s.pairs) if (p.a === s.divisions[0].id) p.gap.value = value;
};

test('a gap range may start above zero with just under 95% of runs ahead', () => {
  const data = findings(), season = structuredClone(later(data));
  const runs = 19968, pair = season.pairs[0];
  season.model.draws = 2 * runs;
  lead(season, .05);
  Object.assign(pair, {status: 'not_separated', aAhead: 1 - 999 / runs, bAhead: 999 / runs});
  pair.gap.low = .001;
  expect(() => loadSeason(season, data)).not.toThrow();
  Object.assign(pair, {aAhead: 1 - 1000 / runs, bAhead: 1000 / runs});
  expect(() => loadSeason(season, data)).toThrow('the gap contradicts the estimates');
});

for (const [name, change, message] of [
  ['an unknown season', s => s.season = '2023/24', ''],
  ['a fit from before its last match', s => s.computedOn = s.inputsFrom, 'Invalid season order'],
  ['a missing division', s => s.divisions.pop(), 'different divisions'],
  ['a missing pair', s => s.pairs.pop(), 'different pairs'],
  ['a pair called too early', s => s.pairs[0].aAhead = .99, ''],
  ['a hidden open check', s => s.divisions[0].checks[0].status = 'review', 'wrong check status'],
  ['a missing check', s => s.divisions[0].checks.pop(), 'wrong checks'],
  ['a renamed division', s => s.divisions[0].name = 'Other', 'changed identity'],
  ['a club listed twice', s => s.divisions[0].clubs[1].id = s.divisions[0].clubs[0].id, 'Duplicate club'],
  ['a table that does not add up', s => s.divisions[0].finalTable.rows[0].points++, 'invalid record'],
  ['a release', s => s.kind = 'release', ''],
  ['matches from another season', s => s.divisions[0].evidence.window.to = '2024/25', 'evidence from another season'],
  ['a pair its ranks contradict', s => { Object.assign(s.pairs[0], {status: 'a_stronger', aAhead: .97, bAhead: .03, gap: {value: 0, low: 0, high: .1}}); s.divisions[0].rank.best = 5; s.divisions[1].rank.worst = 4; }, 'contradict the pair'],
  ['a gap its estimates do not show', s => s.pairs[0].gap = {value: .21, low: .1, high: .3}, 'the gap contradicts the estimates'],
  ['a clear lead whose range reaches zero', s => Object.assign(s.pairs[0], {status: 'a_stronger', aAhead: .97, bAhead: .03, gap: {value: 0, low: -.01, high: .1}}), 'the gap contradicts the estimates'],
  ['an unclear pair whose range starts above zero', s => { lead(s, .05); s.pairs[0].gap.low = .01; }, 'the gap contradicts the estimates'],
  ['an unclear pair whose range ends below zero', s => { lead(s, -.05); s.pairs[0].gap.high = -.01; }, 'the gap contradicts the estimates'],
  ['a missing comparison', s => s.pairs[0] = {a: s.pairs[0].a, b: s.pairs[0].b, status: 'withheld'}, 'missing comparison'],
  ['invented matches to come', s => { const d = s.divisions[0].evidence.domestic; d.expected += 10; d.remaining = 10; }, 'wrong number of league matches'],
  ['its first match after its last', s => s.inputsFrom = '2031-01-01', 'Invalid season order'],
  ['a division in another country', s => s.divisions[0].country = 'Other', 'changed identity'],
  ['a division in another tier', s => s.divisions[0].tier++, 'changed identity'],
  ['a division of two clubs', s => s.divisions[0].clubs.length = 2, 'changed identity'],
  ['a renamed check', s => s.divisions[0].checks[0].name = 'Other', 'wrong checks'],
  ['clubs out of order', s => s.divisions[0].clubs.reverse(), 'must be alphabetical'],
  ['matches that do not add up', s => s.divisions[0].evidence.direct.matches++, 'inconsistent match evidence'],
]) test(`a later season refuses ${name}`, () => {
  const data = findings(), season = later(data);
  expect(() => loadSeason(season, data)).not.toThrow();
  change(season);
  expect(() => loadSeason(season, data)).toThrow(message);
});

const comparison = () => JSON.parse(readFileSync(new URL('comparison-2025.json', import.meta.url), 'utf8'));
const reference = () => ({divisions: JSON.parse(readFileSync(new URL('season-2025.json', import.meta.url), 'utf8')).divisions});
test('the eleven-division comparison keeps 55 pairs and the Belgian playoff groups at its own address', () => {
  const raw = comparison(), known = reference();
  const result = loadExpansion(raw, known);
  expect(result.base).toBe('/2025-26/eleven');
  expect(result.divisions).toHaveLength(11);
  expect(result.pairs).toHaveLength(55);
  expect(result.playoffs.map(group => group.rows.length)).toEqual([6, 6, 4]);
  expect(result.divisions.find(d => d.id === 'pro-league').evidence.domestic.used).toBe(312);
  expect(() => loadSeason(raw, known)).toThrow();
});

for (const [name, change, error] of [
  ['duplicate pair', raw => raw.pairs[0] = raw.pairs[1], 'different pairs'],
  ['club in the wrong group', raw => raw.playoffs[0].rows[0].club = raw.playoffs[1].rows[0].club, 'Wrong Pro League playoff row'],
  ['wrong starting points', raw => { raw.playoffs[0].rows[0].startingPoints++; raw.playoffs[0].rows[0].points++; }, 'Wrong Pro League playoff row'],
  ['provisional league', raw => { raw.divisions[0].unresolved = true; raw.divisions[0].checks[0].status = 'fail'; }, 'complete and pass'],
  ['unreviewed source note', raw => raw.divisions[0].finalTable.notes.push('New note'), 'reviewed export'],
]) test(`the eleven-division comparison refuses a ${name}`, () => {
  const raw = comparison();
  change(raw);
  expect(() => loadExpansion(raw, reference())).toThrow(error);
});

test('a match without a kickoff time comes first on its day', () => {
  const match = {league: 'one', date: '2027-01-05', batch: 1, home: 'A', away: 'B', chances: [.5, .3, .2]};
  const load = matches => loadPredictions({updated: '2027-01-04T00:00Z', goal: 8000, counted: 0, missed: 0, matches}, {divisions: [{id: 'one'}]});
  const timed = {...match, home: 'C', time: '15:00'};
  expect(load([match, timed]).matches).toHaveLength(2);
  expect(() => load([timed, match])).toThrow('out of order');
});
