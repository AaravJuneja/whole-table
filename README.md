# Whole Table

Research on men's domestic football league strength. Every eligible club counts equally, and estimates come with uncertainty ranges. The goal is to cover smaller markets, lower tiers, and as much history as the match evidence supports.

**Site:** [league.squeakyfiddlepro.me](https://league.squeakyfiddlepro.me/)

**Status (27 December 2026):** the site shows a [provisional ranking](EXPERIMENTS.md#provisional-ranking-27-december-2026) of nine divisions. Its model failed one release check, so this isn't the final version. The Premier League stands alone, then come La Liga, Serie A, the Bundesliga and Ligue 1, then the Eredivisie, Primeira Liga, Championship and Segunda. The results can't order the leagues within a group. The research repository is public for [Hack Club SLOP](https://slop.hackclub.com/). An [early approximation](EXPERIMENTS.md#how-wide-are-the-ranges) could not separate about half the pairs among nine European divisions. The revised model has since passed its [simulations with invented results](EXPERIMENTS.md#known-answer-checks), and passed them [again](EXPERIMENTS.md#identity-amendment-26-december-2026) after a fix to two clubs that the data had split in two. On 508 matches between divisions from 2022/23 to 2024/25, its forecasts had a lower pooled log loss than Elo and simple base rates. They still [failed one release check](EXPERIMENTS.md#result-the-release-check-failed-26-december-2026): over the three seasons together, clubs in the top third of every division did better than forecast. The rules set beforehand allowed no ranking from this run. We later chose to publish it as provisional, and the check still counts as failed.

[OpenLigaDB match snapshots, checked every three hours](https://github.com/AaravJuneja/whole-table/tree/live-results) · [Report a problem (needs a GitHub account)](https://github.com/AaravJuneja/whole-table/issues/new?template=report-a-problem.yml)

**Research update (27 December 2026):** [Try the experimental domestic model](research/) or [compare the forecasts](EXPERIMENTS.md#weekly-updates-27-december-2026). On the same 10,206 league matches, the new version lowered log loss from 1.00426 to 1.00235 with July forecasts and to 0.98654 with weekly updates. A simple Elo rating updated during the season scored 0.99550, and a [tougher one tuned on older seasons](EXPERIMENTS.md#a-stronger-elo-result-of-27-december-2026) scored 0.98943. The weekly version beat that tougher Elo clearly on 17,388 older matches, but not on the recent ones. The new version underestimates draws. We had already seen those results. The July version then [failed its confirmation test](EXPERIMENTS.md#july-confirmation-result-of-27-december-2026) on 17,388 older matches in 13 other divisions: it beat the original model, but not clearly enough over a simpler version, and it was further off for top and middle clubs. The weekly version has not had its own test. The provisional label comes off only if a revised model passes its own simulations and [release checks](PLAN.md#first-release).

| Document | What it covers |
| --- | --- |
| [DESIGN.md](DESIGN.md) | Working identity, how weak evidence is shown, the evidence each league-season must carry, visual direction, and the project decisions taken so far. |
| [FINDINGS.md](FINDINGS.md) | Phase 1 conclusions in the original A to P order, including La Liga, the peer leagues, and the global comparison problem. |
| [PLAN.md](PLAN.md) | The current path, the first release, the evidence needed to close each decision, and the public documentation commitments. |
| [PILOT.md](PILOT.md) | Competition-season coverage, source rights, and match links checked in the offline pilot. |
| [EXPERIMENTS.md](EXPERIMENTS.md) | Frozen methods, input manifests, and findings from the offline ranking experiments, plus the December review. |
| [DATA.md](DATA.md) | Provider terms, public records, coverage checks, open datasets, and ten separate sourcing assessments. |
| [METHODOLOGY.md](METHODOLOGY.md) | The lead model, which factors to add or leave out, how clubs become a league figure, and the release checks. |
| [RANKING-SYSTEMS.md](RANKING-SYSTEMS.md) | How existing rankings calculate scores, link leagues, and handle historical comparisons. |
| [HOSTING.md](HOSTING.md) | The free hosting direction and the alternatives, all without billing. |

Keep Git sources in `refs/<owner>/<repo>/`, which is ignored by this repository. The pilot links to the commit for each pinned input. For example, run `git clone --depth=1 --revision=abfaeddc2ee3d14f99ecc163c9ddb46cb4d67cef https://github.com/openfootball/champions-league.git refs/openfootball/champions-league` for the UEFA files. Local copies are for research; example data and ratings carry their own reuse and attribution requirements.

## Try it

Open [the site](https://league.squeakyfiddlepro.me/). There's nothing to install. Start with the home page, then see [how each check went](https://league.squeakyfiddlepro.me/checks/) or play with the [posters](https://league.squeakyfiddlepro.me/posters/).

To run the site yourself, install [Bun](https://bun.sh/), then:

```sh
git clone https://github.com/AaravJuneja/whole-table.git
cd whole-table/site
bun install
bun run build
bunx astro preview
```

This version uses made-up results and labels them as fictional. To try the forecast model, follow the [example with invented matches](research/README.md#try-it-with-invented-matches).

The site is built with Astro, HTML and CSS, with no JavaScript in the browser. The models are written in Python and C.

## Licence

| What | Terms |
| --- | --- |
| Code | [Apache License 2.0](LICENSE). If you share the code or something built from it, include the licence and the [NOTICE](NOTICE), and say which files you changed. |
| Our writing, tables, charts and results, here and on the site | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit Whole Table, link back and say what you changed. |
| Artwork in `site/public/art` and `site/src/art` | Original to Whole Table. Please ask before reusing it. |
| Match data and anything copied from it | The terms of each source in [DATA.md](DATA.md). The `live-results` branch is under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). |
| League logos | They belong to their leagues. See [DATA.md](DATA.md#what-the-project-publishes). |
| Fonts and icons | The licences listed in [site/ASSETS.md](site/ASSETS.md). |

A credit line you can copy:

> Whole Table by Aarav Juneja, https://league.squeakyfiddlepro.me, CC BY 4.0
