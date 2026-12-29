# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Read new league scores from Wikipedia and accept only those something else supports.

Most of these pages work their league table out from the same scores, so a table that agrees proves nothing there.
A score needs OpenLigaDB, a table that editors keep by hand, or enough time in place without a change.
Football-Data.co.uk later confirms or corrects every one of them.
"""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
from typing import NamedTuple

from research import live


CLUBS = Path(__file__).with_name('club_names.json')
PAGES = {
    'Premier League': '{} Premier League', 'Championship': '{} EFL Championship', 'La Liga': 'Template:{} La Liga table',
    'Segunda': '{} Segunda División', 'Bundesliga': 'Template:{} Bundesliga table', 'Serie A': '{} Serie A',
    'Ligue 1': 'Template:{} Ligue 1 table', 'Primeira Liga': '{} Primeira Liga', 'Eredivisie': '{} Eredivisie',
}
SECOND = {'Premier League': 'pl', 'Bundesliga': 'bl1', 'Eredivisie': 'ere'}  # on OpenLigaDB
UNCHANGED = timedelta(hours=6)
OVER = timedelta(hours=2)  # from kickoff to full time, with room for long stoppages
RECORD = 'win', 'draw', 'loss', 'gf', 'ga'
SCORE = re.compile(r'(?<!\d)(\d{1,2})\s*(?:[–−-]|&ndash;)\s*(\d{1,2})(?!\d)')


class Box(NamedTuple):
    day: object
    score: tuple | None
    extra: bool
    ground: str
    stage: str


def names(source):
    """Each club's key by its name in one source."""
    return {club[source]: key for key, club in json.loads(CLUBS.read_text(encoding='utf-8')).items() if source in club}


def read_page(text, clubs):
    """Scores by (home, away), and what editors typed into the table: points deductions, and on some pages every record."""
    text = re.sub(r'<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>', '', text, flags=re.S)
    scores, table = {}, defaultdict(dict)
    # A page can use different short codes in its table and its results, so read each block with its own names.
    for block in re.split(r'\{\{\s*#invoke:', text, flags=re.I)[1:]:
        links = dict(re.findall(r'\|\s*name_([^_\s=|]+)\s*=\s*(?:\{\{nowrap\|)?\s*\[\[([^\]|#]+)', block))

        def key(code):
            link = links.get(code, '').strip().replace('_', ' ')
            if link not in clubs:
                raise ValueError(f'Unknown club on Wikipedia: {code} {link}')
            return clubs[link]

        for home, away, cell in re.findall(r'\|\s*match_([^_\s=|]+)_([^_\s=|]+)\s*=((?:(?!\|\s*match_)[^\n])*)', block):
            found = SCORE.findall(re.sub(r'https?://\S+', '', cell))
            if len(found) > 1:
                raise ValueError(f'Two scores for {home} v {away}')
            if found:
                pair = key(home), key(away)
                if pair[0] == pair[1] or scores.setdefault(pair, score := tuple(map(int, found[0]))) != score:
                    raise ValueError(f'Impossible or conflicting result for {home} v {away}')
        for field, code, value in re.findall(r'\|\s*(win|draw|loss|gf|ga|adjust_points)_([^_\s=|]+)\s*=\s*([-−]?\d+)', block):
            table[key(code)][field] = int(value.replace('−', '-'))
    return scores, dict(table)


def read_boxes(text, clubs, outsiders=False):
    """UEFA and cup matches by (home, away). In a cup, `outsiders` skips the matches of clubs we don't rank."""
    text = re.sub(r'<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>', '', text, flags=re.S)
    boxes = {}
    for start in re.finditer(r'\{\{\s*(?:#invoke:\s*)?football box[^|\n]*', text, flags=re.I):
        fields = {}
        for line in text[start.end():].split('\n'):
            if line.startswith('}}'):
                break
            for name, value in re.findall(r'^\s*(?:main)?\s*\|\s*(\w+)\s*=\s*(.*)', line):
                fields.setdefault(name, value.strip())
        links = [re.search(r'\[\[(?!File:|Image:)([^\]|#]+)', fields.get(side, '')) for side in ('team1', 'team2')]
        found = [link and link[1].strip().replace('_', ' ') for link in links]
        score = SCORE.search(fields.get('score', ''))
        if not all(name in clubs for name in found):
            if outsiders or not score:  # someone we don't rank, or a tie still to be decided
                continue
            raise ValueError(f'Unknown club on Wikipedia: {found}')
        heading = re.findall(r'^=+\s*(.*?)\s*=+\s*$', text[:start.start()], flags=re.M)
        box = Box(day_of(fields.get('date', '')), score and tuple(map(int, score.groups())),
                  bool(fields.get('aet')) or 'a.e.t' in fields.get('score', ''), plain(fields.get('stadium', '')), heading[-1] if heading else '')
        pair = tuple(clubs[name] for name in found)
        if pair[0] == pair[1] or boxes.setdefault(pair, box) != box:
            raise ValueError(f'Impossible or conflicting match: {found}')
    return boxes


def day_of(text):
    """The date in a match box, or None while a match has no day."""
    if found := re.search(r'\{\{\s*start date\s*\|(\d+)\|(\d+)\|(\d+)', text, flags=re.I):
        return datetime(*map(int, found.groups())).date()
    found = re.search(r'\d{1,2} [A-Z][a-z]+ \d{4}', text)
    return datetime.strptime(found[0], '%d %B %Y').date() if found else None


def plain(text):
    """The page a link opens, or the text itself."""
    return (re.search(r'\[\[([^\]|#]+)', text) or [None, text])[1].strip()


def grounds(boxes, venues):
    """What kind of venue each club's grounds have been, from the matches already checked."""
    return {(pair[0], boxes[pair].ground): venue for pair, venue in venues.items() if pair in boxes and boxes[pair].ground}


def ready(boxes, known, now):
    """Split finished matches into (score, venue) by pair and those a person must look at, each with the reason.

    `known` holds the grounds for UEFA matches. Cup matches pass None, because only their finals are on neutral ground."""
    usable, look = {}, {}
    for pair, box in boxes.items():
        if not box.score or not box.day or live.end_of(box.day) > now:
            continue
        venue = 'nominal' if known is None else known.get((pair[0], box.ground))
        if box.extra:
            look[pair] = 'extra time'  # the score isn't the one after 90 minutes
        elif box.stage.strip("'").lower().startswith('final'):
            look[pair] = 'final'
        elif not venue:
            look[pair] = 'new ground'
        else:
            usable[pair] = box.score, venue
    return usable, look


def read_second(matches, clubs):
    """OpenLigaDB's finished matches. A match it flags has no usable score."""
    return {(clubs[match['home']['name']], clubs[match['away']['name']]): tuple(match['score_90']) for match in matches
            if match['source_finished'] and match['score_90'] and not match['score_issue']}


def records(scores):
    found = defaultdict(Counter)
    for (home, away), (scored, conceded) in scores.items():
        for club, made, let in ((home, scored, conceded), (away, conceded, scored)):
            found[club].update(win=made > let, draw=made == let, loss=made < let, gf=made, ga=let)
    return found


def supported(scores, table, second, since, now):
    """Split Wikipedia's scores into those something else supports and those that must wait, each with the reason.

    `since` holds when each score was first seen as it is now."""
    built = records(scores)
    agrees = {club for club, row in table.items() if all(row.get(field) == built[club][field] for field in RECORD)}
    accepted, waiting = {}, {}
    for match, score in scores.items():
        if match in second:
            if second[match] == score:
                accepted[match] = 'OpenLigaDB'
            else:
                waiting[match] = 'OpenLigaDB has another score'
        elif agrees.issuperset(match):
            accepted[match] = 'league table'
        elif match in since and now - since[match] >= UNCHANGED:
            accepted[match] = 'unchanged'
        else:
            waiting[match] = 'too new'
    return accepted, waiting


def kickoffs(lists, clubs):
    """Kickoff by (home, away) from Football-Data.co.uk's fixture lists, oldest first. A later list moves a match, and a match it no longer holds stays."""
    return {(clubs[match['home']], clubs[match['away']]): live.moment_of(match['kickoff'])
            for listed in lists for match in listed if match['division'] in live.NINE}


def over(times, now):
    """The matches that must have ended. One listed without a time counts from the end of its day."""
    ended = set()
    for match, start in times.items():
        local = start.astimezone(live.LONDON)
        if (start + OVER if local.hour or local.minute else live.end_of(local.date())) <= now:
            ended.add(match)
    return ended


def reconcile(confirmed, scores, played):
    """Confirmed scores win. `played` holds the matches from `over`, so a score typed early or the wrong way round is left out."""
    differ = {match: (confirmed[match], score) for match, score in scores.items() if confirmed.get(match, score) != score}
    fresh = {match: score for match, score in scores.items() if match not in confirmed and match in played}
    return fresh, differ, scores.keys() - confirmed.keys() - set(played)
