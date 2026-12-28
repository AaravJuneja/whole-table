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


def export(batches, signed, played, listed, now):
    """Our nine leagues' next matches and last week's, and how many matches count so far in all 22 divisions.

    An upcoming match shows only while the source still lists it, at its latest time."""
    rows = live.ledger(batches, signed, played, start='')
    counted = [r for r in rows if r['kickoff'] >= live.START]
    results = {(r['division'], r['home'], r['away'], r['forecast']['date']): r for r in rows if r['forecast']}
    matches, latest = [], live.stamp(now - timedelta(days=8))
    for batch, moment in zip(batches, signed, strict=True):
        for m in batch['matches']:
            known = results.get((m['division'], m['home'], m['away'], m['date']))
            coming = next((f for f in listed if f['division'] == m['division'] and live.covers(m, f['home'], f['away'], live.date.fromisoformat(f['date']))), None)
            if moment is None or m['division'] not in LEAGUES or not (known or coming):
                continue
            began = (known or coming)['kickoff']  # a match can move after we forecast it
            if began < latest or moment + live.SIGNED > min(live.moment_of(m['kickoff']), live.moment_of(began)):
                continue
            if began < live.stamp(now) and known is None:  # playing now, or no result yet
                continue
            clock = live.moment_of(began).astimezone(live.LONDON)
            matches.append(dict(league=LEAGUES[m['division']], date=clock.date().isoformat(), batch=batch['number'], home=name(m['home']), away=name(m['away']), chances=m['clue'])
                           | ({'time': time} if (time := clock.strftime('%H:%M')) != '00:00' else {})  # midnight means no time is listed
                           | ({} if known is None else {'outcome': known['outcome']}))
    matches.sort(key=lambda m: (m['date'], m.get('time', ''), m['league'], m['home']))
    return dict(updated=live.stamp(now), goal=live.SIZE, counted=min(len(counted), live.SIZE),
                missed=sum(r['forecast'] is None for r in counted[:live.SIZE]), matches=matches)


def awaiting(batches, played, now):
    """Divisions, by season, with a forecast whose match should have finished in the last two weeks but has no result."""
    early, late, found = live.stamp(now - timedelta(days=14)), live.stamp(now - timedelta(hours=2)), set()
    for m in (m for batch in batches for m in batch['matches'] if early <= m['kickoff'] <= late):
        if not any(div == m['division'] and live.covers(m, home, away, live.date.fromisoformat(day)) for (day, div, home, away), *_ in played):
            found.add((live.season(live.date.fromisoformat(m['date'])), m['division']))
    return sorted(found)


class Shelf:
    """Our latest copy of each source file. It downloads one again only if it changed."""

    def __init__(self, path):
        self.path = path
        self.files = json.loads(path.read_text()) if path.exists() else {}

    def fresh(self, file):
        old = self.files.get(file, {})
        body, tag, _ = live.download(file, old.get('tag'))
        if body is not None:
            self.files[file] = dict(tag=tag, sha=live.keep(body))
            self.path.write_text(json.dumps(self.files, indent=1))
        return self.files[file]['sha']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    gate = (live.STORE / 'running').open('a')
    fcntl.flock(gate, fcntl.LOCK_SH)  # wait for live.py to finish writing
    now, shelf = datetime.now(timezone.utc), Shelf(live.STORE / 'site.json')
    batches, _ = live.load_batches(live.BRANCH)
    signed = []
    for batch in batches:
        path = live.BRANCH / 'batches' / f'{batch["number"]:04d}.json'
        bundle = live.BRANCH / 'signatures' / f'{path.stem}.jsonl'
        signed.append(live.signed_at(path, bundle) if bundle.exists() else None)
    latest = {}
    for batch in batches:
        latest[live.season(live.date.fromisoformat(batch['matches'][0]['date']))] = {k: v for k, v in batch['sources'].items() if k != 'fixtures'}
    read = lambda: [r for year, files in latest.items() for r in live.stored(year, files)]
    for year, div in awaiting(batches, read(), now):
        latest[year][div] = shelf.fresh(live.season_file(year, div))
    listed = live.fixtures((live.STORE / f'{shelf.fresh("fixtures.csv")}.csv').read_bytes())
    args.output.write_text(json.dumps(export(batches, signed, read(), listed, now), indent=1, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
