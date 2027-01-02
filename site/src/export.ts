// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import { createHash } from 'node:crypto';
import { z } from 'zod';

const object = z.strictObject;
const id = z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/);
const text = z.string().regex(/\S/);
const url = z.url({protocol: /^https?$/});
const date = z.iso.date();
const season = z.string().regex(/^\d{4}\/\d{2}$/).refine(s => (+s.slice(0, 4) + 1) % 100 === +s.slice(5));
const count = z.int().nonnegative();
const positive = z.int().positive();
const share = z.number().min(0).max(1);
const difference = z.number().min(-1).max(1);
const interval = object({low: z.number(), high: z.number()}).refine(x => x.low <= x.high);
function estimate(n: z.ZodNumber) {
  return object({value: n, low: n, high: n}).refine(x => x.low <= x.value && x.value <= x.high, 'Invalid estimate range');
}
const absolute = estimate(share);
const relative = estimate(difference);
const thirds = object({top: positive, middle: positive, bottom: positive});
const identity = {id, name: text};
const citation = {name: text, url};
const checks = z.array(object({
  ...identity, status: z.enum(['pass', 'fail', 'review']), summary: text,
  values: z.array(object({label: text, value: text, limit: text.optional()})),
})).min(1);
const evidence = object({
  domestic: object({expected: count, used: count, notes: z.array(text), remaining: positive.optional(), cancelled: positive.optional()}),
  window: object({from: season, to: season}),
  direct: object({matches: count, ownClubs: count, latest: date.optional()}),
  opponents: z.array(object({name: text, division: id, uefa: count, cup: count})),
  outside: count,
  largest: object({clubs: z.array(text).min(1), matches: positive, share}).optional(),
});
const standing = {position: positive, club: id, played: count, won: count, drawn: count,
  lost: count, goalsFor: count, goalsAgainst: count, points: z.int()};
const finalTable = z.discriminatedUnion('status', [
  object({status: z.literal('withheld'), reason: text}),
  object({status: z.literal('verified'), source: object(citation), notes: z.array(text),
    rows: z.array(object({...standing, adjustment: z.int()}))}),
]);
const club = {...identity, newcomer: z.boolean()};
const common = {...identity, country: text, tier: positive, evidence, finalTable, checks};
const division = z.discriminatedUnion('state', [
  object({...common, state: z.literal('placed'), reason: text.optional(),
    rank: object({best: positive, worst: positive, of: positive}),
    figures: object({scale: z.literal('shared'), whole: absolute, median: absolute, spread: absolute,
      top: absolute, middle: absolute, bottom: absolute, thirds}),
    clubs: z.array(object({...club, estimate: absolute})).min(3)}),
  object({...common, state: z.literal('domestic'), reason: text,
    figures: object({scale: z.literal('own'), spread: absolute, top: relative, middle: relative, bottom: relative, thirds}),
    clubs: z.array(object({...club, estimate: relative})).min(3)}),
  object({...common, state: z.literal('not_rated'), reason: text, clubs: z.array(object(club))}),
]);
const pair = z.discriminatedUnion('status', [
  object({a: id, b: id, status: z.literal('withheld')}),
  object({a: id, b: id, status: z.enum(['a_stronger', 'b_stronger', 'not_separated']), gap: relative, aAhead: share, bAhead: share}),
]);
const loss = z.number().nonnegative();
const group = {group: text, kind: z.enum(['uefa', 'third', 'cup'])};
const measured = {...group, results: positive, observed: share, expected: share};
const calibration = z.union([
  object({...group, results: z.literal(0), reason: text}),
  object({...measured, reason: text}),
  object({...measured, standardized: z.number()}),
]);
const accuracy = object({
  seasons: z.tuple([z.literal('2022/23'), z.literal('2023/24'), z.literal('2024/25')]),
  scores: z.array(object({group: text, matches: positive, model: loss, elo: loss, baseRates: loss, note: text.optional()})).length(6),
  differences: z.array(object({against: text, value: z.number(), byMatch: interval, byPairSeason: interval})).length(2),
  calibration: z.array(calibration).min(1),
  limits: object({uefa: loss.optional(), third: loss.optional(), cup: loss.optional()}),
});
const schema = object({
  version: z.literal(1), kind: z.enum(['example', 'release', 'findings']), season: z.literal('2024/25'),
  inputsFrom: date, cutoff: date, computedOn: date,
  model: object({commit: text, inputManifest: text, draws: positive}),
  divisions: z.array(division).length(9), pairs: z.array(pair).length(36), checks, accuracy,
  sources: z.array(object({...citation, credit: text, use: text, licence: text.optional(), licenceUrl: url.optional()})
    .refine(s => Boolean(s.licence) === Boolean(s.licenceUrl), 'Incomplete licence')).min(1),
});

const placing = {whole: absolute, rank: object({best: positive, worst: positive, of: positive}), unresolved: z.boolean()};
// The historical schedule checks need private match data. Only the reviewed export of the one passing run can be built.
const historicalArchives: Partial<Record<string, string>> = {
  '2023/24': 'ae122597b3cf36531d52b25b998ee393312c61bbe32cc55461c13e4b6b2fa7ee',
  '2022/23': 'e87afb59b2c02b678f894e78df00eb5113bdc77bbd1b67fa75e18af14e3d1098',
  '2021/22': '79a6fb6fbd793a621a8f8b1549c72c17ea5894d4cbb9f05ad5310a4935989537',
  '2020/21': '438b8aba8c08e468dd9a32ee623d5853d00ef3acad1db6dd5cbdb4b9cd60a5ce',
  '2019/20': 'cc15063b5996924a274fe14bd99154d172f20f4c5b4928c8aaf55bf4085470b5',
  '2018/19': '79766060f246a6f158a51090712a0dbd2053cf6ed9860c3a8cddd329a67d97c4',
  '2017/18': '1ee1e109a185f69ed9819a9ed7022b6896a943552e86b419b26538455d1ea09d',
  '2016/17': '3f1d2fed549327dd58fc73609abd0d3cf0f161489c277614b17f309ad0ea98ed',
};
const ranked = object({
  version: z.literal(1), kind: z.literal('experimental'), season: z.enum(['2016/17', '2017/18', '2018/19', '2019/20', '2020/21', '2021/22', '2022/23', '2023/24', '2024/25', '2025/26', '2026/27']),
  inputsFrom: date, cutoff: date, computedOn: date,
  // The season's own matches. League scores are unconfirmed until Football-Data.co.uk has them.
  counted: object({leagues: positive, uefa: count, cups: count, unconfirmed: positive.optional()}).optional(),
  // The matches the checks cover, when only the ranking has been updated since.
  checkedTo: date.optional(),
  model: object({commit: text, inputManifest: text, draws: positive}),
  divisions: z.array(object({...common, ...placing, clubs: z.array(object(club))})), pairs: z.array(pair),
});
const playoff = object({id: z.enum(['champions', 'europe', 'relegation']),
  rows: z.array(object({...standing, startingPoints: count}))});
const expansion = ranked.extend({kind: z.literal('expansion'), season: z.literal('2025/26'), playoffs: z.array(playoff).length(3)});
export const expansionBase = '/2025-26/eleven';
const expansionDigest = '094599648b579757278f277061ab67d22300c686b55bbd62ce1f9f9b72ca6c18';
const expansionLeagues = [{id: 'pro-league', name: 'Pro League', country: 'Belgium', tier: 1},
  {id: 'super-lig', name: 'Süper Lig', country: 'Türkiye', tier: 1}];

const day = z.iso.datetime({precision: -1});
const chances = (tolerance: number) => z.tuple([share, share, share]).refine(p => Math.abs(p[0] + p[1] + p[2] - 1) < tolerance, 'Chances must add up to 1');
const clubRatings = object({version: z.literal(1), season, asOf: date, inputs: z.string().regex(/^[a-f0-9]{64}$/).optional(), leagues: z.array(object({
  id, asOf: date, clubs: z.array(object({id, strength: absolute, rank: object({best: positive, worst: positive, of: positive})})),
  // Each of the three probabilities is rounded to four decimal places.
  chances: z.array(z.array(chances(.00015).nullable())), ahead: z.array(z.array(share.nullable())),
}))});
export type ClubRatings = z.infer<typeof clubRatings>;
const predictions = object({updated: day, goal: positive, counted: count, missed: count,
  matches: z.array(object({league: id, date, time: z.string().regex(/^\d\d:\d\d$/).optional(), batch: positive, home: text, away: text,
    chances: chances(1e-6),
    outcome: z.union([z.literal(0), z.literal(1), z.literal(2)]).optional()}))});

export type Predictions = z.infer<typeof predictions>;
export type Export = z.infer<typeof schema>;
export interface Place { id: string; whole: Estimate; rank: Placed['rank']; unresolved: boolean }
// What a season's pages need. `order` is the experimental ranking, or null when the divisions carry their own estimates.
export interface Season extends Pick<Export, 'inputsFrom' | 'cutoff' | 'computedOn' | 'model' | 'divisions' | 'pairs'>, Pick<z.infer<typeof ranked>, 'counted' | 'checkedTo'> {
  season: string;
  base: string;
  // Some league matches were still to come at the cutoff.
  partial: boolean;
  label: string;
  order: Place[] | null;
  playoffs?: z.infer<typeof playoff>[];
}
export type Division = Export['divisions'][number];
export type Rated = Exclude<Division, {state: 'not_rated'}>;
export type Placed = Extract<Division, {state: 'placed'}>;
export type Estimate = z.infer<typeof absolute>;

export const crossDivision = 'All cross-division matches';

function requireValid(ok: unknown, message: string): asserts ok {
  if (!ok) throw new Error(message);
}

function unique(values: string[], label: string) {
  requireValid(new Set(values).size === values.length, `Duplicate ${label}`);
}

function alphabetical(list: {name: string}[], label: string) {
  const collator = new Intl.Collator('en', {sensitivity: 'base'});
  requireValid(list.every(({name}, i) => !i || collator.compare(list[i-1].name, name) <= 0), `${label} must be alphabetical`);
}

function validateTable({id, finalTable, clubs, evidence}: Division, extraMatches = 0) {
  if (finalTable.status === 'withheld') return;
  const {rows} = finalTable;
  unique(rows.map(r => r.club), `${id} final table club`);
  requireValid(rows.length === clubs.length, `${id}: incomplete final table`);
  for (const [i, row] of rows.entries()) {
    requireValid(row.position === i + 1 && clubs.some(c => c.id === row.club), `${id}: invalid position or club`);
    requireValid(row.played === row.won + row.drawn + row.lost &&
      row.points === 3 * row.won + row.drawn + row.adjustment, `${id}: invalid record for ${row.club}`);
  }
  const sum = (key: 'won'|'lost'|'drawn'|'played'|'goalsFor'|'goalsAgainst') => rows.reduce((s, r) => s + r[key], 0);
  const {expected, remaining = 0, cancelled = 0} = evidence.domestic;
  requireValid(sum('won') === sum('lost') && sum('drawn') % 2 === 0 && sum('goalsFor') === sum('goalsAgainst') &&
    sum('played') === 2 * (expected - remaining - cancelled - extraMatches), `${id}: final table totals disagree`);
}

function validateEvidence(d: Division, data: Pick<Season, 'season' | 'inputsFrom' | 'cutoff' | 'divisions'>, extraMatches = 0) {
  const {window, domestic, direct, largest, opponents} = d.evidence;
  const fail = `${d.id}: inconsistent match evidence`;
  requireValid(domestic.expected === d.clubs.length * (d.clubs.length - 1) + extraMatches, `${d.id}: wrong number of league matches`);
  const accountedFor = domestic.used + domestic.notes.length + (domestic.remaining ?? 0) + (domestic.cancelled ?? 0);
  requireValid(window.from <= window.to && window.to <= data.season && accountedFor === domestic.expected, fail);
  unique(opponents.map(o => o.division), `${d.id} opponent`);
  for (const o of opponents) {
    const other = data.divisions.find(x => x.id === o.division);
    requireValid(other && other !== d && other.name === o.name && o.uefa + o.cup > 0, fail);
    const reverse = other.evidence.opponents.find(x => x.division === d.id);
    requireValid(reverse && reverse.cup === o.cup && reverse.uefa === o.uefa, fail);
  }
  requireValid(opponents.reduce((s, o) => s + o.uefa + o.cup, 0) === direct.matches, fail);
  if (!direct.matches) {
    requireValid(!direct.latest && !largest && !direct.ownClubs && d.state !== 'placed', fail);
    return;
  }
  requireValid(direct.latest && data.inputsFrom <= direct.latest && direct.latest <= data.cutoff && largest &&
    direct.ownClubs >= largest.clubs.length && direct.ownClubs <= direct.matches, fail);
  unique(largest.clubs, `${d.id} most-linked club`);
  const others = direct.ownClubs - largest.clubs.length;
  const remaining = direct.matches - largest.clubs.length * largest.matches;
  requireValid(remaining >= others && remaining <= others * (largest.matches - 1) &&
    Math.abs(largest.share - largest.matches / direct.matches) < 1e-10, fail);
}

const checkNames: Record<string, string> = {
  'known-answers': 'Known-answer simulations', 'log-loss-elo': 'Log loss versus Elo', 'log-loss-base-rates': 'Log loss versus base rates',
  'calibration-uefa': 'UEFA calibration', 'calibration-thirds': 'League thirds calibration',
  'starting-strength': 'Starting strength', 'direct-links': 'Direct links', 'link-removal': 'Link removal', 'calibration-cup': 'Cup calibration',
};

function validatePair(p: Export['pairs'][number]) {
  if (p.status !== 'withheld') requireValid(p.aAhead + p.bAhead <= 1 + 1e-12 &&
    (p.status === 'a_stronger') === (p.aAhead >= .955) && (p.status === 'b_stronger') === (p.bAhead >= .955),
    'Pair disagrees with draw shares');
}

// A failed run may only show the statuses and figures that its own accuracy results produce.
function validateFindings({checks, divisions, accuracy: {scores, differences, calibration, limits}}: Export) {
  requireValid(divisions.every(d => d.state === 'not_rated'), 'Findings must not place a division');
  for (const c of [...checks, ...divisions.flatMap(d => d.checks)]) {
    requireValid(c.name === checkNames[c.id], `${c.id} has the wrong name`);
  }
  function agrees(list: Export['checks'], id: string, passed: boolean, value: string, limit: string) {
    const check = list.find(c => c.id === id)!;
    requireValid(check.status === (passed ? 'pass' : 'fail') && check.values.length === 1 &&
      check.values[0].value === value && check.values[0].limit === limit, `${id} disagrees with its figures`);
  }
  const score = (group: string) => {
    const row = scores.find(s => s.group === group);
    requireValid(row, `Missing ${group}`);
    return row;
  };
  const cross = score(crossDivision), uefa = score('UEFA matches'), cup = score('Domestic cup matches');
  requireValid(cross.matches === uefa.matches + cup.matches, 'Cross-division matches do not add up');
  for (const key of ['model', 'elo', 'baseRates'] as const) {
    requireValid(Math.abs(cross[key] - (uefa[key] * uefa.matches + cup[key] * cup.matches) / cross.matches) < 1e-12,
      `Cross-division ${key} score does not add up`);
  }
  for (const [against, key, id, limit] of [['Elo', 'elo', 'log-loss-elo', 'At most 0'],
    ['Base rates', 'baseRates', 'log-loss-base-rates', 'Below 0']] as const) {
    const value = differences.find(d => d.against === against)?.value;
    requireValid(value !== undefined && Math.abs(value - (cross.model - cross[key])) < 1e-12, `${against} difference disagrees with the scores`);
    agrees(checks, id, value < 0 || (value === 0 && key === 'elo'), value.toFixed(6), limit);
  }
  for (const [kind, id] of [['uefa', 'calibration-uefa'], ['third', 'calibration-thirds']] as const) {
    const limit = limits[kind];
    const worst = Math.max(...calibration.filter(r => r.kind === kind).map(r => 'standardized' in r ? Math.abs(r.standardized) : Infinity));
    requireValid(limit !== undefined && isFinite(worst), `${id} is untested`);
    agrees(checks, id, worst <= limit, worst.toFixed(4), `At most ${limit.toFixed(4)}`);
  }
  for (const d of divisions.filter(d => d.tier === 2)) {
    const row = calibration.find(r => r.kind === 'cup' && r.group === d.name);
    requireValid(row && 'standardized' in row && limits.cup !== undefined, `${d.id} cup check is untested`);
    agrees(d.checks, 'calibration-cup', Math.abs(row.standardized) <= limits.cup, row.standardized.toFixed(4),
      `Absolute value at most ${limits.cup.toFixed(4)}`);
  }
  requireValid(checks.find(c => c.id === 'known-answers')!.status === 'pass', 'known-answers did not pass');
  requireValid(checks.some(c => c.status === 'fail'), 'No failed check: build a release');
}

export function loadClubs(value: unknown, current: Season): ClubRatings {
  const result = clubRatings.parse(value);
  requireValid(result.season === current.season, 'Club estimates for the wrong season');
  requireValid(result.asOf === result.leagues.map(l => l.asOf).sort().at(-1) && Date.parse(result.asOf) < Date.now() + 864e5
    && result.leagues.every(l => l.asOf >= `${result.season.slice(0, 4)}-07-01`), 'Club estimates: wrong date');
  unique(result.leagues.map(d => d.id), 'club league');
  requireValid(result.leagues.length === current.divisions.length, 'Incomplete club leagues');
  for (const {id, clubs, chances, ahead} of result.leagues) {
    const division = current.divisions.find(d => d.id === id);
    const n = clubs.length;
    unique(clubs.map(c => c.id), 'rated club');
    requireValid(division && n === division.clubs.length && clubs.every(c => division.clubs.some(d => d.id === c.id)), `${id}: wrong club roster`);
    for (const matrix of [chances, ahead]) {
      requireValid(matrix.length === n && matrix.every((row, i) => row.length === n &&
        row.every((v, j) => (v === null) === (i === j))), `${id}: invalid club matrix`);
    }
    for (const [i, {rank, strength}] of clubs.entries()) {
      requireValid(rank.of === n && rank.best <= rank.worst && rank.worst <= n, `${id}: invalid club rank`);
      for (const [j, rival] of clubs.entries()) {
        if (i === j) continue;
        const lead = ahead[i][j]!;
        requireValid(Math.abs(lead + ahead[j][i]! - 1) < 1e-9 && Number(lead.toFixed(4)) === lead, `${id}: inconsistent shares ahead`);
        // A clear leader can share a rounded estimate, but can't have the lower one or rank wholly below.
        requireValid(lead < .955 || strength.value >= rival.strength.value && rank.best <= rival.rank.worst, `${id}: the stronger club is placed lower`);
      }
    }
  }
  return result;
}

export function loadPredictions(value: unknown, data: Export): Predictions {
  const result = predictions.parse(value);
  requireValid(result.missed <= result.counted && result.counted <= result.goal, 'Predictions: impossible counts');
  requireValid(result.matches.every(m => m.home !== m.away && data.divisions.some(d => d.id === m.league)), 'Predictions: unknown league');
  requireValid(result.matches.every((m, i, all) => !i || all[i-1].date + (all[i-1].time ?? '') <= m.date + (m.time ?? '')), 'Predictions: out of order');
  return result;
}

function validateOrder(data: {divisions: Place[]; pairs: Export['pairs']; model: Export['model']}, divisions: Division[]) {
  const ids = divisions.map(d => d.id).sort();
  const expected = ids.flatMap((a, i) => ids.slice(i + 1).map(b => `${a}/${b}`));
  requireValid(data.pairs.map(p => `${p.a}/${p.b}`).sort().join() === expected.join(), 'The comparison has different pairs from its division roster');
  const runs = data.model.draws / 2;
  requireValid(Number.isInteger(runs), 'The two sets of runs must be the same size');
  // A positive 5th percentile can interpolate between a nonpositive gap and a positive one.
  const minimumAhead = (runs - Math.ceil((runs - 1) / 20)) / runs;
  for (const [i, {id, rank, unresolved}] of data.divisions.entries()) {
    requireValid(rank.best <= rank.worst && rank.worst <= rank.of && rank.of === divisions.length, `${id}: invalid rank`);
    requireValid(unresolved === divisions[i]!.checks.some(c => c.status !== 'pass'), `${id}: wrong check status`);
  }
  for (const p of data.pairs) {
    validatePair(p);
    requireValid(p.status !== 'withheld', `${p.a}/${p.b}: missing comparison`);
    const [a, b] = [p.a, p.b].map(name => data.divisions.find(d => d.id === name)!);
    // Ranges are the widest and shares the lowest of two sets of runs. A league ahead more often can still have the lower average.
    const {value, low, high} = p.gap, {whole: x} = a!, {whole: y} = b!;
    requireValid(Math.abs(value - (x.value - y.value)) < 1e-9 && (p.aAhead >= minimumAhead || low <= 0) &&
      (p.bAhead >= minimumAhead || high >= 0) && (p.status !== 'a_stronger' || low >= 0) &&
      (p.status !== 'b_stronger' || high <= 0), `${p.a}/${p.b}: the gap contradicts the estimates`);
    if (p.status === 'not_separated') continue;
    const [ahead, behind] = p.status === 'a_stronger' ? [a, b] : [b, a];
    requireValid(ahead!.rank.best <= behind!.rank.worst,
      `${p.a}/${p.b}: the ranks contradict the pair`);
  }
}

// A season ranked by the newer model. The findings give the leagues, and hold the first model's failed forecast check.
export function loadSeason(raw: unknown, findings: Export, base = ''): Season {
  const data = ranked.parse(raw);
  const archive = historicalArchives[data.season];
  if (archive) {
    requireValid(createHash('sha256').update(JSON.stringify(raw)).digest('hex') === archive,
      `The ${data.season} comparison must match the reviewed archive`);
  }
  return checkedSeason(data, findings, base);
}

function checkPlayoffs(league: z.infer<typeof ranked>['divisions'][number], playoffs: z.infer<typeof playoff>[]) {
  requireValid(league.finalTable.status === 'verified' && league.finalTable.rows.length === 16, 'Missing Pro League regular table');
  const regular = league.finalTable.rows;
  const phaseSizes = [6, 6, 4];
  const ids = ['champions', 'europe', 'relegation'];
  let start = 0, matches = 0;
  for (const [i, phase] of playoffs.entries()) {
    const size = phaseSizes[i]!, before = regular.slice(start, start + size);
    requireValid(phase.id === ids[i] && phase.rows.length === size, 'Wrong Pro League playoff groups');
    unique(phase.rows.map(r => r.club), 'playoff club');
    for (const [j, row] of phase.rows.entries()) {
      const previous = before.find(r => r.club === row.club);
      requireValid(previous && row.position === start + j + 1 && row.played === 2 * (size - 1) &&
        row.played === row.won + row.drawn + row.lost && row.points === row.startingPoints + 3 * row.won + row.drawn &&
        row.startingPoints === (i === 2 ? previous.points : Math.ceil(previous.points / 2)), 'Wrong Pro League playoff row');
    }
    const sum = (key: 'won' | 'lost' | 'drawn' | 'goalsFor' | 'goalsAgainst') => phase.rows.reduce((n, r) => n + r[key], 0);
    requireValid(sum('won') === sum('lost') && sum('drawn') % 2 === 0 && sum('goalsFor') === sum('goalsAgainst'), 'Wrong Pro League playoff totals');
    start += size;
    matches += size * (size - 1);
  }
  return matches;
}

export function loadExpansion(raw: unknown, findings: Export): Season {
  const {kind, playoffs, ...data} = expansion.parse(raw);
  const season = checkedSeason({...data, kind: 'experimental'}, findings, expansionBase, playoffs);
  requireValid(season.counted && !season.partial && season.order?.every(d => !d.unresolved) &&
    season.divisions.every(d => d.finalTable.status === 'verified'), 'The eleven-division comparison must be complete and pass its checks');
  requireValid(createHash('sha256').update(JSON.stringify(raw)).digest('hex') === expansionDigest,
    'The eleven-division comparison must match the reviewed export');
  return season;
}

function checkedSeason({divisions: rows, version, kind, ...data}: z.infer<typeof ranked>, findings: Export, base: string, playoffs?: z.infer<typeof playoff>[]): Season {
  const divisions = rows.map(({whole, rank, unresolved, ...division}): Division => ({...division, state: 'not_rated', reason: findings.divisions[0]!.reason!}));
  const order = rows.map(({id, whole, rank, unresolved}) => ({id, whole, rank, unresolved}));
  requireValid(data.inputsFrom <= data.cutoff && data.cutoff <= data.computedOn, 'Invalid season order');
  const leagues = playoffs ? [...findings.divisions, ...expansionLeagues] : findings.divisions;
  requireValid(!data.counted || data.counted.leagues === rows.reduce((sum, d) => sum + d.evidence.domestic.used, 0) &&
    (data.counted.unconfirmed ?? 0) <= data.counted.leagues, 'The match counts disagree');
  requireValid(rows.map(d => d.id).join() === leagues.map(d => d.id).join(), 'The seasons cover different divisions');
  validateOrder({...data, divisions: order}, divisions);
  unique(divisions.flatMap(d => d.clubs.map(c => c.id)), 'club');
  for (const d of divisions) {
    const earlier = leagues.find(f => f.id === d.id)!;
    requireValid(d.name === earlier.name && d.country === earlier.country && d.tier === earlier.tier && d.clubs.length >= 3, `${d.id}: changed identity`);
    requireValid(d.checks.map(c => c.id).join() === `starting-strength,direct-links,link-removal${d.tier === 2 ? ',calibration-cup' : ''}` &&
      d.checks.every(c => c.name === checkNames[c.id]), `${d.id}: wrong checks`);
    requireValid(d.evidence.window.to === data.season, `${d.id}: evidence from another season`);
    alphabetical(d.clubs, d.id);
    const extra = playoffs && d.id === 'pro-league' ? checkPlayoffs(rows.find(r => r.id === d.id)!, playoffs) : 0;
    validateTable(d, extra);
    validateEvidence(d, {...data, divisions}, extra);
  }
  const partial = divisions.some(d => d.evidence.domestic.remaining);
  return {...data, base, partial, label: partial ? `${data.season} so far` : data.season, divisions, order, ...(playoffs && {playoffs})};
}

// Newest first. The latest full season has the plain addresses and the others sit under their own.
export function checkAddresses(seasons: Season[]) {
  unique(seasons.map(s => s.base), 'season address');
  requireValid(seasons.every(s => !s.base || s.base === `/${s.season.replace('/', '-')}`), 'A season has the wrong address');
  requireValid(seasons.every((s, i) => !i || seasons[i-1]!.season > s.season), 'Seasons must be newest first');
  requireValid(seasons.find(s => !s.partial)?.base === '', 'The latest full season needs the plain addresses');
  return seasons;
}

export function asSeason(data: Export, base: string): Season {
  requireValid(!data.divisions.some(d => d.evidence.domestic.remaining), `${data.season} still has matches to play`);
  return {season: data.season, inputsFrom: data.inputsFrom, cutoff: data.cutoff, computedOn: data.computedOn, model: data.model,
    divisions: data.divisions, pairs: data.pairs, base, partial: false, label: data.season, order: null};
}

export function load(raw: unknown, kind: Export['kind']): Export {
  const data = schema.parse(raw);
  requireValid(data.kind === kind, `Expected ${kind} data, received ${data.kind}`);
  requireValid(data.inputsFrom <= data.cutoff && data.cutoff <= data.computedOn, 'Invalid date order');
  function validateChecks(list: Export['checks'], scope: string, required: string[], mustPass: boolean) {
    unique(list.map(c => c.id), `${scope} check`);
    for (const {id} of list) requireValid(required.includes(id), `Unexpected ${scope} check ${id}`);
    for (const id of required) requireValid(list.some(c => c.id === id), `Missing ${scope} check ${id}`);
    if (mustPass && kind === 'release') for (const c of list) {
      requireValid(c.status === 'pass', `${scope} check ${c.id}: ${c.status}`);
    }
  }
  validateChecks(data.checks, 'Release', ['known-answers', 'log-loss-elo', 'log-loss-base-rates', 'calibration-uefa', 'calibration-thirds'], true);
  const {divisions, pairs} = data;
  alphabetical(divisions, 'Divisions');
  unique(divisions.map(d => d.id), 'division');
  unique(divisions.flatMap(d => d.clubs.map(c => c.id)), 'club');
  const placed = divisions.filter(d => d.state === 'placed');
  for (const d of divisions) {
    alphabetical(d.clubs, d.id);
    const required = ['starting-strength', 'direct-links', 'link-removal'];
    if (d.tier === 2) required.push('calibration-cup');
    validateChecks(d.checks, d.id, required, d.state === 'placed');
    if (d.state === 'placed') {
      const {best, worst, of} = d.rank;
      requireValid(best <= worst && worst <= of && of === placed.length, `${d.id}: invalid rank`);
    }
    if (d.state !== 'not_rated') {
      const {top, middle, bottom} = d.figures.thirds;
      requireValid(top === Math.floor(d.clubs.length / 3) && bottom === top && top + middle + bottom === d.clubs.length,
        `${d.id}: incorrect thirds`);
    }
    validateTable(d);
    validateEvidence(d, data);
  }
  unique(pairs.map(p => `${p.a}/${p.b}`), 'pair');
  for (const p of pairs) {
    const a = divisions.find(d => d.id === p.a), b = divisions.find(d => d.id === p.b);
    requireValid(a && b && p.a < p.b, `Invalid pair ${p.a}/${p.b}`);
    requireValid((p.status === 'withheld') === (a.state !== 'placed' || b.state !== 'placed'), 'Pair disagrees with placement');
    validatePair(p);
  }
  unique(data.accuracy.scores.map(s => s.group), 'forecast group');
  unique(data.accuracy.differences.map(d => d.against), 'benchmark');
  const {calibration, limits} = data.accuracy;
  if (kind !== 'example') {
    const expected = [...divisions.map(d => `${d.tier === 2 ? 'cup' : 'uefa'}/${d.name}`), 'third/top', 'third/middle', 'third/bottom'];
    requireValid(expected.sort().join() === calibration.map(r => `${r.kind}/${r.group}`).sort().join(), 'Incorrect calibration groups');
  }
  if (kind === 'findings') validateFindings(data);
  if (kind === 'release') {
    for (const row of calibration) {
      if (row.kind === 'cup' && !placed.some(d => d.name === row.group)) continue;
      const limit = limits[row.kind];
      requireValid('standardized' in row && limit !== undefined && Math.abs(row.standardized) <= limit,
        `${row.group}: ${row.kind} calibration is untested or exceeds its limit`);
    }
  }
  return data;
}
