# SPDX-License-Identifier: AGPL-3.0-only
# Additional term: see NOTICE

"""League tables from the scores, in the order each league's own rules give."""

from collections import defaultdict

from research.scores import records


# How each league splits clubs level on points, first rule first. "Both legs" is the head-to-head record,
# used only once every match between the clubs has been played. The Premier League looks at head-to-head only after the
# season, for places that decide something.
RULES = {
    'Premier League': ('difference', 'scored'), 'Championship': ('difference', 'scored', 'between', 'won'),
    'La Liga': ('both legs', 'difference', 'scored'), 'Segunda': ('both legs', 'difference', 'scored'),
    'Bundesliga': ('difference', 'scored', 'both legs'), 'Serie A': ('both legs', 'difference', 'scored'),
    'Ligue 1': ('difference', 'both legs', 'scored', 'won'), 'Primeira Liga': ('points between', 'both legs', 'difference', 'won', 'scored'),
    'Eredivisie': ('fewer played', 'difference', 'scored', 'between'),
}


def played(record):
    return record['win'] + record['draw'] + record['loss']


def points(record):
    return 3 * record['win'] + record['draw']


def difference(record):
    return record['gf'] - record['ga']


def table(division, scores, deductions):
    """One row per club, first to last. Clubs that every rule leaves level go in alphabetical order."""
    found = records(scores)
    totals = {club: points(record) + deductions.get(club, 0) for club, record in found.items()}
    level = defaultdict(set)
    for club, total in totals.items():
        level[total].add(club)

    def key(club):
        record, group = found[club], level[totals[club]]
        inside = {pair: score for pair, score in scores.items() if group.issuperset(pair)}
        between = records(inside)[club]
        between = [points(between), difference(between)]
        values = {'difference': [difference(record)], 'scored': [record['gf']], 'won': [record['win']],
                  'fewer played': [-played(record)], 'between': between, 'points between': between[:1],
                  'both legs': between if len(inside) == len(group) * (len(group) - 1) else [0, 0]}
        return [totals[club], *(value for rule in RULES[division] for value in values[rule])]

    return [{'position': i, 'club': club, 'played': played(found[club]), 'won': found[club]['win'], 'drawn': found[club]['draw'],
             'lost': found[club]['loss'], 'goalsFor': found[club]['gf'], 'goalsAgainst': found[club]['ga'],
             'adjustment': deductions.get(club, 0), 'points': totals[club]}
            for i, club in enumerate(sorted(sorted(found), key=key, reverse=True), 1)]
