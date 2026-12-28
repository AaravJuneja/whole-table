# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""Read new league scores from Wikipedia and accept only those something else supports.

Most of these pages work their league table out from the same scores, so a table that agrees proves nothing there.
A score needs OpenLigaDB, a table that editors keep by hand, or enough time in place without a change.
Football-Data.co.uk later confirms or corrects every one of them.
"""

from collections import Counter, defaultdict
from datetime import timedelta
import json
from pathlib import Path
import re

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


def names(source):
    """Each club's key by its name in one source."""
    return {club[source]: key for key, club in json.loads(CLUBS.read_text(encoding='utf-8')).items() if source in club}


def read_page(text, clubs):
    """Scores by (home, away), and the records in a table kept by hand if the page has one."""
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
        for field, code, value in re.findall(r'\|\s*(win|draw|loss|gf|ga)_([^_\s=|]+)\s*=\s*(\d+)', block):
            table[key(code)][field] = int(value)
    return scores, dict(table)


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
