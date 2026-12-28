"""Write the site's match predictions from the signed batches. It never changes the record that live.py keeps."""

import argparse
import fcntl
import json
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from research import live


LEAGUES = dict(E0='premier-league', E1='championship', SP1='la-liga', SP2='segunda', D1='bundesliga', I1='serie-a',
               F1='ligue-1', P1='primeira-liga', N1='eredivisie')
# The source shortens these. Every other name is used as it stands.
NAMES = {
    'ENG:Brighton': 'Brighton & Hove Albion', 'ENG:Coventry': 'Coventry City', 'ENG:Hull': 'Hull City', 'ENG:Ipswich': 'Ipswich Town',
    'ENG:Leeds': 'Leeds United', 'ENG:Leicester': 'Leicester City', 'ENG:Oxford': 'Oxford United', 'ENG:Man City': 'Manchester City', 'ENG:Man United': 'Manchester United', 'ENG:Newcastle': 'Newcastle United',
    "ENG:Nott'm Forest": 'Nottingham Forest', 'ENG:Tottenham': 'Tottenham Hotspur', 'ENG:Birmingham': 'Birmingham City',
    'ENG:Blackburn': 'Blackburn Rovers', 'ENG:Bolton': 'Bolton Wanderers', 'ENG:Cardiff': 'Cardiff City', 'ENG:Charlton': 'Charlton Athletic',
    'ENG:Derby': 'Derby County', 'ENG:Lincoln': 'Lincoln City', 'ENG:Norwich': 'Norwich City', 'ENG:Preston': 'Preston North End',
    'ENG:QPR': 'Queens Park Rangers', 'ENG:Stoke': 'Stoke City', 'ENG:Swansea': 'Swansea City', 'ENG:West Brom': 'West Bromwich Albion',
    'ENG:West Ham': 'West Ham United', 'ENG:Wolves': 'Wolverhampton Wanderers',
    'ESP:Alaves': 'Deportivo Alavés', 'ESP:Ath Bilbao': 'Athletic Club', 'ESP:Ath Madrid': 'Atlético de Madrid', 'ESP:Betis': 'Real Betis',
    'ESP:Celta': 'Celta Vigo', 'ESP:Espanol': 'Espanyol', 'ESP:La Coruna': 'Deportivo La Coruña', 'ESP:Malaga': 'Málaga', 'ESP:Santander': 'Racing Santander',
    'ESP:Sociedad': 'Real Sociedad', 'ESP:Vallecano': 'Rayo Vallecano', 'ESP:Almeria': 'Almería', 'ESP:Cadiz': 'Cádiz',
    'ESP:Castellon': 'Castellón', 'ESP:Celta B': 'Celta Fortuna', 'ESP:Cordoba': 'Córdoba', 'ESP:Leganes': 'Leganés',
    'ESP:Oviedo': 'Real Oviedo', 'ESP:Sociedad B': 'Real Sociedad B', 'ESP:Sp Gijon': 'Sporting Gijón', 'ESP:Valladolid': 'Real Valladolid',
    'GER:Bayern Munich': 'Bayern München', 'GER:Dortmund': 'Borussia Dortmund', 'GER:Ein Frankfurt': 'Eintracht Frankfurt', 'GER:FC Koln': 'FC Köln',
    'GER:Hamburg': 'Hamburger SV', 'GER:Leverkusen': 'Bayer Leverkusen', "GER:M'gladbach": 'Borussia Mönchengladbach', 'GER:Mainz': 'Mainz 05',
    'GER:Stuttgart': 'VfB Stuttgart', 'ITA:Inter': 'Inter Milan', 'ITA:Verona': 'Hellas Verona', 'ITA:Milan': 'AC Milan', 'FRA:Paris SG': 'Paris Saint-Germain',
    'POR:Academico Viseu': 'Académico Viseu', 'POR:Estoril': 'Estoril Praia', 'POR:Estrela': 'Estrela da Amadora', 'POR:Famalicao': 'Famalicão',
    'POR:Guimaraes': 'Vitória Guimarães', 'POR:Maritimo': 'Marítimo', 'POR:Sp Braga': 'Braga', 'POR:Sp Lisbon': 'Sporting CP',
    'NED:AZ Alkmaar': 'AZ', 'NED:Den Haag': 'ADO Den Haag', 'NED:For Sittard': 'Fortuna Sittard', 'NED:Nijmegen': 'NEC Nijmegen',
    'NED:PSV Eindhoven': 'PSV', 'NED:Zwolle': 'PEC Zwolle',
}


def name(club):
    """The site's fonts hold plain English and the letters used in NAMES."""
    return NAMES.get(club) or unicodedata.normalize('NFKD', club[4:]).encode('ascii', 'ignore').decode()


def listing(m, listed):
    """The match in the latest fixture list, which may have a new time."""
    return next((f for f in listed if f['division'] == m['division'] and live.covers(m, f['home'], f['away'], live.date.fromisoformat(f['date']))), None)


def finished(m, played):
    return any(div == m['division'] and live.covers(m, home, away, live.date.fromisoformat(day)) for (day, div, home, away), *_ in played)


def untimed(moment):
    """The list gives no time, which live.py reads as midnight. No match in these divisions kicks off then."""
    return moment.astimezone(live.LONDON).strftime('%H:%M') == '00:00'


def export(batches, signed, played, listed, now):
    """Our nine leagues' next matches and last week's, and how many matches count so far in all 22 divisions.

    An upcoming match shows only while the source still lists it, at its latest time."""
    rows = live.ledger(batches, signed, played, start='')
    counted = [r for r in rows if r['kickoff'] >= live.START]
    credited = {(r['division'], r['home'], r['away'], r['forecast']['date']): r for r in rows if r['forecast']}
    matches, shown = [], set()
    for batch, moment in zip(batches, signed, strict=True):
        for m in batch['matches']:
            if moment is None or m['division'] not in LEAGUES:
                continue
            known = credited.get((m['division'], m['home'], m['away'], m['date']))
            coming = None if known or finished(m, played) else listing(m, listed)
            if not known and not coming:
                continue
            began = live.moment_of((known or coming)['kickoff'])  # a match can move after we forecast it
            if known and began < now - timedelta(days=8):
                continue
            if coming and (live.end_of(live.date.fromisoformat(coming['date'])) if untimed(began) else began) <= now:
                continue
            if moment + live.SIGNED > min(live.moment_of(m['kickoff']), began):
                continue
            game = m['division'], m['home'], m['away'], (known or coming)['date']
            if game in shown:  # the first forecast signed in time is the one that counts
                continue
            shown.add(game)
            clock = began.astimezone(live.LONDON)
            matches.append(dict(league=LEAGUES[m['division']], date=clock.date().isoformat(), batch=batch['number'], home=name(m['home']), away=name(m['away']), chances=m['clue'])
                           | ({} if untimed(began) else {'time': clock.strftime('%H:%M')})
                           | ({} if known is None else {'outcome': known['outcome']}))
    matches.sort(key=lambda m: (m['date'], m.get('time', ''), m['league'], m['home']))
    return dict(updated=live.stamp(now), goal=live.SIZE, counted=min(len(counted), live.SIZE),
                missed=sum(r['forecast'] is None for r in counted[:live.SIZE]), matches=matches)


def awaiting(batches, played, listed, now):
    """Divisions, by season, with a forecast whose match should have finished in the last two weeks but has no result."""
    early, late, found = live.stamp(now - timedelta(days=14)), live.stamp(now - timedelta(hours=2)), set()
    for m in (m for batch in batches for m in batch['matches']):
        kickoffs = m['kickoff'], (listing(m, listed) or m)['kickoff']
        if any(early <= k <= late for k in kickoffs) and not finished(m, played):
            found.add((live.season(live.date.fromisoformat(m['date'])), m['division']))
    return sorted(found)


class Shelf:
    """Our latest copy of each source file. It downloads one again only if it changed."""

    def __init__(self, path, now):
        self.path, self.now = path, now
        self.files = json.loads(path.read_text()) if path.exists() else {}

    def fresh(self, file, read):
        """`read` must accept a new copy before it replaces the old one, so a damaged download is simply tried again."""
        old = self.files.get(file, {})
        body, tag, _ = live.download(file, old.get('tag'))
        if body is not None:
            read(body)
        self.files[file] = dict(tag=tag, sha=old['sha'] if body is None else live.keep(body), checked=live.stamp(self.now))
        part = self.path.with_suffix('.part')
        part.write_text(json.dumps(self.files, indent=1))
        part.replace(self.path)
        return self.files[file]['sha']

    def newest(self, file, sha, made):
        """The later of our copy and the one a batch used."""
        ours = self.files.get(file)
        return ours['sha'] if ours and ours['checked'] >= made else sha

    def stale(self, file):
        return self.files.get(file, {}).get('checked', '') < live.stamp(self.now - timedelta(hours=20))


def collect(batches, listed, shelf, now):
    """Every result of the seasons we forecast. Divisions waiting for one are checked each time, the others once a day."""
    sources = {}
    for batch in batches:
        year = live.season(live.date.fromisoformat(batch['matches'][0]['date']))
        sources[year] = {div: shelf.newest(live.season_file(year, div), sha, batch['made']) for div, sha in batch['sources'].items() if div != 'fixtures'}
    read = lambda: [r for year, files in sources.items() for r in live.stored(year, files)]
    due = set(awaiting(batches, read(), listed, now))
    due |= {(year, div) for year, files in sources.items() if now.date() < live.date(year + 1, 8, 1)
            for div in files if shelf.stale(live.season_file(year, div))}
    for year, div in sorted(due):
        sources[year][div] = shelf.fresh(live.season_file(year, div), lambda body: live.results(body, div, year))
    return read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    gate = (live.STORE / 'running').open('a')
    fcntl.flock(gate, fcntl.LOCK_SH)  # wait for live.py to finish writing
    now = datetime.now(timezone.utc)
    shelf = Shelf(live.STORE / 'site.json', now)
    batches, _ = live.load_batches(live.BRANCH)
    signed = []
    for batch in batches:
        path = live.BRANCH / 'batches' / f'{batch["number"]:04d}.json'
        bundle = live.BRANCH / 'signatures' / f'{path.stem}.jsonl'
        signed.append(live.signed_at(path, bundle) if bundle.exists() else None)
    listed = live.fixtures((live.STORE / f'{shelf.fresh("fixtures.csv", live.fixtures)}.csv').read_bytes())
    args.output.write_text(json.dumps(export(batches, signed, collect(batches, listed, shelf, now), listed, now), indent=1, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
