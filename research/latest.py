# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Keep the 2026/27 ranking up to date after matches.

`update` looks for new scores, and fits the ranking again when there are any. `checks` runs the checks on each league's place on
the latest match list. The fixed match list of 22 December 2026 stays the base, and Football-Data.co.uk decides every league
score it has. The other leagues behind the newer model stay as they were on 28 December 2026.
"""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
import io
import json
import os
import subprocess
from urllib.parse import urlencode
from urllib.request import Request, urlopen

for library in ('OPENBLAS', 'OMP', 'FLEXIBLAS'):  # set before NumPy loads, as in the runs behind the published rankings
    os.environ[f'{library}_NUM_THREADS'] = '1'

from research import live, placing, ranking, scores, season, standings

from model import inputs, placement
from research.confirm import records


YEAR = 2026
SEASON = '2026–27'
HOME = inputs.ROOT / 'season-2026-latest'
PUBLISHED = live.ROOT / 'site' / 'season-2026.json'
SECOND = {'Champions League': 'ucl', 'Europa League': 'uel2026', 'Conference League': 'uecl2026'}  # UEFA on OpenLigaDB
CUPS = 'EFL Cup', 'FA Cup', 'Copa del Rey'
PAGES = ({name: ('league', name, title.format(SEASON)) for name, title in scores.PAGES.items()}
         | {f'{name}, {phase}': ('uefa', name, f'{SEASON} UEFA {name} {phase}') for name in SECOND for phase in ('league phase', 'knockout phase')}
         | {name: ('cup', name, f'{SEASON} {name}') for name in CUPS})
DIVISIONS = dict(zip(live.NINE, ('Premier League', 'Championship', 'La Liga', 'Segunda', 'Bundesliga', 'Serie A', 'Ligue 1', 'Primeira Liga', 'Eredivisie'), strict=True))
FIELDS = 'season', 'date', 'competition', 'stage', 'home', 'away', 'home_div', 'away_div', 'venue', 'phase', 'result', 'home_goals', 'away_goals'
JUMP = .03  # an update that moves any league further than this waits for a person


def read_json(path, missing=None):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else missing


def pages():
    """The source of every Wikipedia page we read, in one request. A page that doesn't exist yet is left out."""
    names = {title: name for name, (_, _, title) in PAGES.items()}
    query = urlencode({'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main', 'titles': '|'.join(names),
                       'format': 'json', 'formatversion': 2})
    with urlopen(Request(f'https://en.wikipedia.org/w/api.php?{query}', headers={'User-Agent': live.AGENT}), timeout=60) as response:
        found = json.load(response)
    if 'continue' in found or 'error' in found:
        raise ValueError('Wikipedia sent an incomplete answer')
    texts = {names[page['title']]: page['revisions'][0]['slots']['main']['content'] for page in found['query']['pages'] if 'revisions' in page}
    # A knockout page can point to the main article until someone writes it.
    texts = {name: text for name, text in texts.items() if not text.lstrip().lower().startswith('#redirect')}
    if missing := [name for name in PAGES if name not in texts and 'knockout' not in name]:
        raise ValueError(f'Missing on Wikipedia: {missing}')
    return texts


def confirmed(state):
    """Every league match Football-Data.co.uk has, by division. Files are downloaded only when they change."""
    clubs, found = scores.names('footballData'), {}
    for code, name in DIVISIONS.items():
        tag, kept = state['files'].get(code, (None, None))
        body, tag, _ = live.download(live.season_file(YEAR, code), tag)
        if body is not None:
            kept = live.keep(body)
        state['files'][code] = tag, kept
        rows = {}
        for _, row in records((live.STORE / f'{kept}.csv').read_bytes(), code, f'{code} {YEAR}'):
            cell = lambda name: (row.get(name) or '').strip()
            if not (cell('HomeTeam') and cell('AwayTeam') and cell('FTHG') and cell('FTAG')):
                continue
            pair = clubs[live.club(code, cell('HomeTeam'))], clubs[live.club(code, cell('AwayTeam'))]
            if pair in rows:
                raise ValueError(f'Football-Data.co.uk lists {pair} twice')
            rows[pair] = live.played_on(cell('Date')).isoformat(), (int(cell('FTHG')), int(cell('FTAG')))
        found[name] = rows
    return found


def second(name):
    """OpenLigaDB's scores from our own three-hourly copy."""
    text = subprocess.run(['git', 'show', f'origin/live-results:openligadb/2026-27/{name}.json'], cwd=live.ROOT, check=True,
                          capture_output=True, text=True).stdout
    return json.loads(text)['matches']


def first_seen(seen, found, now):
    """When each score first appeared as it is now. A score that leaves the page starts again if it returns."""
    kept = {}
    for pair, score in found.items():
        old = seen.get(' '.join(pair))
        kept[' '.join(pair)] = old if old and tuple(old[0]) == score else [list(score), now.isoformat()]
    seen.clear()
    seen.update(kept)
    return {pair: datetime.fromisoformat(seen[' '.join(pair)][1]) for pair in found}


def complete(known, kept, found):
    """Refuse a page that lost scores we know or accepted before, because its layout may have changed. A few can be missing or wrong."""
    if (lost := len((known.keys() | {tuple(pair.split()) for pair in kept}) - found.keys())) > 5:
        raise ValueError(f'{lost} known scores are missing')


def read_league(text, clubs, matches, kept, times, other, seen, now):
    """New scores in one division as {pair: (date, score, venue, stage)}, those that wait and the points deductions."""
    found, table = scores.read_page(text, clubs)
    complete(matches, kept, found)
    fresh, differ, _ = scores.reconcile({pair: score for pair, (_, score) in matches.items()}, found, scores.over(times, now))
    since = first_seen(seen, fresh, now)
    accepted, waiting = scores.supported(found, table, other, since, now)
    new = {pair: (times[pair].astimezone(live.LONDON).date().isoformat(), score, 'nominal', '') for pair, score in fresh.items() if pair in accepted}
    notes = [f'{" v ".join(pair)}: {waiting[pair]}' for pair in fresh if pair not in accepted]
    notes += [f'{" v ".join(pair)}: not on a fixture list' for pair in found if pair not in matches and pair not in times]
    notes += [f'{" v ".join(pair)}: Football-Data.co.uk has {ours}, Wikipedia {theirs}' for pair, (ours, theirs) in differ.items()]
    return new, notes, {club: row['adjust_points'] for club, row in table.items() if row.get('adjust_points')}


def read_cup(kind, name, text, clubs, division, grounds, venues, kept, other, seen, now):
    """New UEFA or cup results in the same form. In a cup, only matches between two of our divisions count.

    `venues` holds the matches already checked. Their grounds are added to `grounds`, which every UEFA page shares."""
    boxes = scores.read_boxes(text, clubs, outsiders=kind == 'cup')
    if kind == 'cup':
        boxes = {pair: box for pair, box in boxes.items() if division[pair[0]] != division[pair[1]]}
        usable, look = scores.ready(boxes, None, now)
        for pair in [pair for pair in usable if name == 'FA Cup' and 'semi' in boxes[pair].stage.lower()]:
            del usable[pair]  # both semi-finals are at Wembley
            look[pair] = 'neutral ground'
    else:
        learned = scores.grounds(boxes, venues)
        usable, look = scores.ready(boxes, grounds | learned, now)
    complete(venues, kept, usable | look)
    if kind == 'uefa':
        grounds |= learned
    found = {pair: score for pair, (score, _) in usable.items()}
    accepted, waiting = scores.supported(found, {}, other, first_seen(seen, found, now), now)
    read = {pair: (boxes[pair].day.isoformat(), found[pair], usable[pair][1], boxes[pair].stage) for pair in found}
    return read, accepted.keys(), waiting, look


def collect(state, base, now):
    """Set the matches in `state` to those supported right now, and return the league matches, notes, and what a person must look at.

    Nothing else is remembered, so a score that is withdrawn, moved or contradicted drops out by itself."""
    division = {row['club']: row['division'] for row in base['rosters'] if row['season'] == str(YEAR)}
    names = scores.names('wikipedia')
    ours = {name: club for name, club in names.items() if club in division}
    texts, matches = pages(), confirmed(state)
    subprocess.run(['git', 'fetch', '-q', 'origin', 'live-results'], cwd=live.ROOT, check=True, timeout=120)
    times = scores.kickoffs(fixture_lists(state), scores.names('footballData'))
    grounds, notes, look = {}, [], []
    for page in PAGES:  # league phases come before knockout rounds, so their grounds are known by then
        kind, name, _ = PAGES[page]
        seen, kept = state['seen'].setdefault(page, {}), state['accepted'].setdefault(page, {})
        if page not in texts and not kept and not seen:
            continue
        try:
            if page not in texts:
                raise ValueError('The page is gone')
            if kind == 'league':
                here = {pair: time for pair, time in times.items() if division[pair[0]] == name}
                other = scores.read_second(second(scores.SECOND[name]), scores.names('openLigaDB')) if name in scores.SECOND else {}
                new, waiting, found = read_league(texts[page], ours, matches[name], kept, here, other, seen, now)
                if (known := base['deductions'][name]) != found:  # one edit could change a table, so a person confirms it in by-hand.json
                    look.append(f'{name}: points deductions are {found}, we use {known}')
                notes += [f'{name}: {note}' for note in waiting]
            else:
                phase = 'league phase' in page
                old = {} if 'knockout' in page else {(row['home'], row['away']): row for row in base['scores'] if row['competition'] == name}
                typed = {(row['home'], row['away']): row for row in base['byHand'] if row['page'] == page}
                venues = {pair: row['venue'] for pair, row in (old | typed).items()}
                other = scores.read_second(second(SECOND[name]), scores.names('uefa')) if phase else {}
                read, accepted, waiting, odd = read_cup(kind, name, texts[page], names if kind == 'uefa' else ours, division, grounds, venues, kept, other, seen, now)
                for pair in (old.keys() & read.keys()) - typed.keys():
                    if read[pair][:2] != (old[pair]['date'], (int(old[pair]['home_goals']), int(old[pair]['away_goals']))):
                        look.append(f'{page}: {" v ".join(pair)} is now {read[pair][0]} {read[pair][1]}')
                settled = old.keys() | typed.keys()
                new = {pair: read[pair] for pair in accepted if pair not in settled}
                notes += [f'{page}: {" v ".join(pair)}: {reason}' for pair, reason in waiting.items() if pair not in settled]
                look += [f'{page}: {" v ".join(pair)}: {reason}' for pair, reason in odd.items() if pair not in settled]
        except (ValueError, KeyError) as error:  # one broken page mustn't hold up the others, and its last matches stay
            look.append(f'{page}: {error!r}')
            for pair in seen.keys() - kept.keys():  # we can't tell whether a waiting score stood unchanged
                del seen[pair]
            continue
        state['accepted'][page] = {' '.join(pair): list(match) for pair, match in new.items()}
    for name, rows in matches.items():
        state['accepted'][name] = {pair: match for pair, match in state['accepted'].get(name, {}).items() if tuple(pair.split()) not in rows}
    return matches, notes, look


def fixture_lists(state):
    """Football-Data.co.uk's fixture lists, oldest first. The ones behind our forecasts only cover the time before our first here."""
    with (live.STORE / 'running').open('a') as gate:
        fcntl.flock(gate, fcntl.LOCK_SH)  # wait for live.py to finish writing
        batches, _ = live.load_batches(live.BRANCH)
    tag, kept = state['lists']
    body, tag, _ = live.download('fixtures.csv', tag)
    if body is not None:
        kept = [*kept, [datetime.now(timezone.utc).isoformat(), live.keep(body)]]
    state['lists'] = tag, kept
    began = datetime.fromisoformat(kept[0][0])
    names = [batch['sources']['fixtures'] for batch in batches if live.moment_of(batch['made']) < began] + [name for _, name in kept]
    return [live.fixtures((live.STORE / f'{name}.csv').read_bytes()) for name in names]


def assemble(base, state, matches):
    """Every row of the new match list, and what changed in the fixed one."""
    division = {row['club']: row['division'] for row in base['rosters'] if row['season'] == str(YEAR)}

    def put(competition, pair, day, score, venue, stage):
        # Two clubs can meet at the same ground twice in one competition only if one match is in UEFA's league phase.
        key, result = (competition, *pair, stage == 'League phase'), 'home win' if score[0] > score[1] else 'draw' if score[0] == score[1] else 'away win'
        new = dict(zip(FIELDS, map(str, (YEAR, day, competition, stage, *pair, division.get(pair[0], ''), division.get(pair[1], ''),
                                         venue, 'main', result, *score)), strict=True))
        if key in fixed and fixed[key] != new:
            corrections.append({'before': fixed[key], 'after': new})
        rows[key] = new

    corrections = []
    fixed = {(old['competition'], old['home'], old['away'], old['stage'] == 'League phase'): old for old in base['scores']}
    rows = fixed.copy()
    for name, found in matches.items():
        earlier = {tuple(pair.split()) for pair in state['confirmed'].get(name, ())} | {key[1:3] for key in fixed if key[0] == name}
        if missing := earlier - found.keys():
            raise ValueError(f'Football-Data.co.uk no longer has {sorted(missing)}')
        for pair, (day, score) in found.items():
            put(name, pair, day, score, 'nominal', '')
    for page, kept in state['accepted'].items():
        for pair, (day, score, venue, stage) in kept.items():
            put(PAGES[page][1], pair.split(), day, score, venue, 'League phase' if 'league phase' in page else stage)
    for match in base['byHand']:
        put(PAGES[match['page']][1], (match['home'], match['away']), match['date'], match['score'], match['venue'],
            'League phase' if 'league phase' in match['page'] else match['stage'])
    rows = sorted(rows.values(), key=lambda row: (row['date'], row['competition'], row['home'], row['away']))
    check(rows, division)
    state['confirmed'] = {name: sorted(' '.join(pair) for pair in found) for name, found in matches.items()}
    return rows, corrections


def check(rows, division):
    """Stop on a match list that can't be real."""
    today = datetime.now(live.LONDON).date().isoformat()
    days = Counter((row['date'], club) for row in rows for club in (row['home'], row['away']))
    wrong = [f'{club} twice on {day}' for (day, club), n in days.items() if n > 1]
    wrong += [f'{row["home"]} v {row["away"]} on {row["date"]}' for row in rows if row['date'] > today or row['home'] == row['away']
              or row['competition'] in scores.PAGES and not division[row['home']] == division[row['away']] == row['competition']]
    if wrong:
        raise ValueError(f'Impossible matches: {wrong}')


def tables_of(rows, deductions):
    """Every division's table, in the shape the site reads."""
    facts, found = placement.read_json(season.FACTS)['seasons'][str(YEAR)]['tables'], {}
    for name in scores.PAGES:
        played = {(row['home'], row['away']): (int(row['home_goals']), int(row['away_goals'])) for row in rows if row['competition'] == name}
        listed = standings.table(name, played, deductions.get(name, {}))
        found[placement.slug(name)] = {'status': 'verified', 'source': facts[placement.slug(name)]['source'],
                                       'notes': ['We worked out this table from the scores, using the league’s own rules. Clubs level on every rule are listed alphabetically.'],
                                       'rows': [row | {'club': placement.slug(row['club'])} for row in listed]}
    return found


def csv_text(rows, fields):
    text = io.StringIO()
    writer = csv.DictWriter(text, fields, lineterminator='\n', extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue()


def save_list(base, rows, state, corrections):
    """Save a new match list in a folder named by its checksum. Returns that name, or the current one if nothing changed."""
    order = lambda row: (row['date'], row['competition'], row['home'], row['away'])
    earlier = [row for row in base['fixtures'] if row['season'] != str(YEAR)]
    texts = {'fixtures.csv': csv_text(sorted(earlier + rows, key=order), FIELDS[:-2]), 'scores.csv': csv_text(rows, FIELDS),
             'rosters.csv': (base['folder'] / 'rosters.csv').read_text(encoding='utf-8'),
             'tables.json': live.text(tables_of(rows, base['deductions']))}
    outputs = {name: sha256(text.encode()).hexdigest() for name, text in texts.items()}
    if state['list'] and read_json(HOME / 'lists' / state['list'] / 'manifest.json')['outputs'] == outputs:
        return state['list']
    if not state['list'] and rows == base['scores'] and not base['typed']:
        return None
    manifest = live.text({'purpose': '2026/27 so far, updated after matches', 'extends': season.SEASONS[YEAR].manifest,
                          'matches': len(earlier) + len(rows), 'added': len(rows) - len(base['scores']), 'corrections': corrections,
                          'footballData': {code: kept for code, (_, kept) in state['files'].items()}, 'outputs': outputs})
    name = sha256(manifest.encode()).hexdigest()[:12]
    folder = HOME / 'lists' / name
    folder.mkdir(parents=True, exist_ok=True)
    for file, text in {**texts, 'manifest.json': manifest}.items():
        placement.write_atomically(folder / file, text)
    return name


def shots_of(state):
    """Each league match's log shot ratio by (division, home, away), from the files behind the match list. Newer scores don't have one yet."""
    clubs, found = scores.names('footballData'), {}
    for code, (_, kept) in state['files'].items():
        for (_, _, home, away), _, ratio, _ in live.results((live.STORE / f'{kept}.csv').read_bytes(), code, YEAR):
            found[code, clubs[home], clubs[away]] = ratio
    return found


def rank(state, *, every_check, approved=None):
    """Fit the current match list and publish the ranking. Without the checks, the ones from the last complete run stay, with their date.

    Changed code alone starts no new fit. The next changed match does."""
    name, unconfirmed = state['list'], sum(len(state['accepted'][league]) for league in scores.PAGES)
    folder = HOME / 'lists' / name
    inputs.verify_manifest(folder, inputs.digest(folder / 'manifest.json'), 'outputs', ('scores.csv', 'tables.json'))
    tables = read_json(folder / 'tables.json')
    first, tiers, _, cover, _ = placing.read(ranking.INPUT, YEAR)
    rows = ranking.replaced(first, YEAR, inputs.read_csv(folder / 'scores.csv'), shots_of(state))
    manifest = ranking.INPUT if rows == first else ranking.fingerprint(rows, YEAR)
    output = HOME / 'ranking-2026.json'
    published = read_json(PUBLISHED)
    last = read_json(output) or published
    checked = read_json(HOME / 'ranking-checked.json') or published
    reusable = next((table for table in (published, checked) if table['model']['inputManifest'] == manifest), None)
    every_check = every_check and reusable is None
    if reusable or (not every_check and last['model']['inputManifest'] == manifest):
        # Football-Data.co.uk may have confirmed a score, and a corrected score or deduction can change a table without changing the fit.
        use = reusable or last
        found = use | {'divisions': [row | {'finalTable': tables[row['id']]} for row in use['divisions']]}
    else:
        commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=live.ROOT, check=True, capture_output=True, text=True).stdout.strip()
        saved = HOME / 'comparisons' / f'{manifest[:12]}-{commit[:12]}.json'  # a saved comparison only counts for the code that made it
        result = read_json(saved)
        if not result:
            result = placing.plain(ranking.compare(rows, tiers, cover, YEAR)) | {'computed': datetime.now(timezone.utc).date().isoformat()}
            saved.parent.mkdir(exist_ok=True)
            placement.json_file(saved, result)
        if every_check:
            result |= placing.plain(ranking.checks(rows, tiers, YEAR, result))
        found = ranking.document(published, result, rows, manifest=manifest, commit=commit, computed=result['computed'],
                                  tables=tables, checked=None if every_check else checked)
    found['counted'] = {key: value for key, value in found['counted'].items() if key != 'unconfirmed'} | ({'unconfirmed': unconfirmed} if unconfirmed else {})
    if not every_check and found == last and output.exists():
        return 'Nothing new'
    moves = {new['name']: new['whole']['value'] - old['whole']['value'] for new, old in zip(found['divisions'], last['divisions'], strict=True)}
    if max(map(abs, moves.values())) > JUMP and approved != name:
        raise ValueError(f'A league moved too far to publish {name} without a look: { {league: round(100 * move, 1) for league, move in moves.items()} }')
    placement.json_file(output, found)
    if every_check:
        placement.json_file(HOME / 'ranking-checked.json', found)
        for old in saved.parent.iterdir():
            if old != saved:
                old.unlink()
    failed = [row['name'] for row in found['divisions'] if row['unresolved']]
    return (f'Ranked matches up to {found["cutoff"]}, {unconfirmed} scores not confirmed yet' + (', every check run' if every_check else '')
            + (f'. LOOK: a check failed for {", ".join(failed)}' if failed else ''))


def load_base():
    given = season.SEASONS[YEAR]
    folder = inputs.ROOT / given.folder
    inputs.verify_manifest(folder, given.manifest, 'outputs', ('fixtures.csv', 'rosters.csv', 'scores.csv'))
    typed = read_json(HOME / 'by-hand.json', {})  # what a person has looked up
    names = {placement.slug(club): club for club in scores.names('wikipedia').values()}
    tables = placement.read_json(season.FACTS)['seasons'][str(YEAR)]['tables']
    deductions = {name: {names[row['club']]: row['adjustment'] for row in tables[placement.slug(name)]['rows'] if row['adjustment']} for name in scores.PAGES}
    return {'folder': folder, **{name: list(inputs.read_csv(folder / f'{name}.csv')) for name in ('fixtures', 'rosters', 'scores')},
            'typed': bool(typed), 'byHand': typed.get('matches', []), 'deductions': deductions | typed.get('deductions', {})}


def update(approved=None):
    base = load_base()
    state = read_json(HOME / 'state.json', {'files': {}, 'lists': (None, []), 'seen': {}, 'accepted': {}, 'confirmed': {}, 'list': None})
    matches, notes, look = collect(state, base, datetime.now(timezone.utc))
    rows, corrections = assemble(base, state, matches)
    state['list'] = save_list(base, rows, state, corrections)
    placement.write_atomically(HOME / 'state.json', live.text(state))
    print(*notes, *(f'LOOK {line}' for line in look), sep='\n')
    return (rank(state, every_check=False, approved=approved) if state['list'] else 'Nothing new') + (f'. {len(look)} to look at' if look else '')


def checks(approved=None):
    state = read_json(HOME / 'state.json')
    return rank(state, every_check=True, approved=approved) if state and state['list'] else 'Nothing new'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=('update', 'checks'))
    parser.add_argument('--approve', metavar='LIST', help='Publish this match list even if a league moved unusually far')
    args = parser.parse_args()
    HOME.mkdir(parents=True, exist_ok=True)
    with (HOME / 'lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if args.step == 'update' else 0))
        except BlockingIOError:
            print('Another update is still running')
            return
        print({'update': update, 'checks': checks}[args.step](args.approve))


if __name__ == '__main__':
    main()
