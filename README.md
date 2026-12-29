<img src=".github/banner.webp" alt="Whole Table: which football league is strongest when every club counts?" width="100%">

Whole Table compares football leagues by giving every club equal weight, from the champions to last place. It also shows how sure each answer is.

**[See the ranking](https://league.squeakyfiddlepro.me/)** · [Compare two leagues](https://league.squeakyfiddlepro.me/versus/) or [two clubs](https://league.squeakyfiddlepro.me/clubs/) · [How it works](https://league.squeakyfiddlepro.me/method/) · [How each check went](https://league.squeakyfiddlepro.me/checks/)

> [!NOTE]
> This is an experiment, and every season's ranking is provisional. The model behind them failed one of our checks, so [this isn't the final version](EXPERIMENTS.md#provisional-ranking-27-december-2026).

## The ranking so far

Nine European divisions in 2025/26, the latest full season. There are also tables for [2026/27 so far](https://league.squeakyfiddlepro.me/2026-27/) and [2024/25](https://league.squeakyfiddlepro.me/2024-25/).

| Possible rank | Division | Expected points share |
| --- | --- | ---: |
| 1st | Premier League | 70.5% |
| 2nd to 5th | Bundesliga | 57.1% |
| 2nd to 5th | La Liga | 56.4% |
| 2nd to 5th | Serie A | 55.7% |
| 2nd to 5th | Ligue 1 | 54.5% |
| 6th to 9th | Championship | 41.6% |
| 6th to 9th | Primeira Liga | 40.0% |
| 6th to 9th | Eredivisie | 37.2% |
| 6th to 9th | Segunda | 36.7% |

A win counts as one point, a draw as half and a loss as zero, so 50% is an even contest. There are three groups: the Premier League, the next four, and the last four. The results can't put the leagues inside a group in order.

## How it works

- **Every club counts.** A league's figure is the average of all its clubs, not just the ones that play in Europe.
- **Matches link the leagues.** European and cup games show how clubs from different divisions compare. League games show how clubs compare inside their own division.
- **Uncertainty stays visible.** Each division gets a range of possible ranks. We only call one stronger when the evidence is clear.
- **Checks come first.** We write down the limits before scoring forecasts, then publish what happened, including the failures.

## Where it stands

**The ranking above is provisional.** On 508 matches between divisions from 2022/23 to 2024/25, the model's forecasts scored better than Elo ratings. In league matches, they [failed one check](EXPERIMENTS.md#result-the-release-check-failed-26-december-2026): clubs in the top third of their division did better than forecast. Our rule said not to publish a ranking after that. We [show it anyway](EXPERIMENTS.md#provisional-ranking-27-december-2026), marked provisional, because it's the best comparison we have.

**A newer model may replace it.** It updates every week. Two versions of it have each passed a one-time test on past seasons:

- **League matches:** the first version [beat Elo and a simpler model](EXPERIMENTS.md#result-passed-28-december-2026) on 47,886 matches. The same model, fitted to 22 divisions, now [forecasts matches before kickoff](https://github.com/AaravJuneja/whole-table/tree/forecasts), with a public timestamp for each batch. That has its own test, which counts matches from 1 January 2027.
- **European matches:** a wider version, which also learns from these, [beat Elo and a simpler model](EXPERIMENTS.md#sealed-test-result-29-december-2026) on 4,835 of them. That doesn't show which league is stronger.

Before it can rank leagues, it has to find the right answer in simulated seasons and pass checks on each league's place. [PLAN.md](PLAN.md) has the next steps.

## The posters

The main pages open with animated football posters, drawn for this project and animated with CSS alone. [Play all nine](https://league.squeakyfiddlepro.me/posters/).

<p>
  <a href="https://league.squeakyfiddlepro.me/posters/knit/"><img src="site/public/art/knit-print.webp" width="32%" alt="Away days: knitted football scarves, one reading Whole Table"></a>
  <a href="https://league.squeakyfiddlepro.me/posters/arch/"><img src="site/public/art/arch-print.webp" width="32%" alt="Over the wall: arched Whole Table lettering above a football"></a>
  <a href="https://league.squeakyfiddlepro.me/posters/ultra/"><img src="site/public/art/ultra-print.webp" width="32%" alt="World in motion: Whole Table lettering wrapped around a globe"></a>
</p>

## Run it

You don't need to install anything to [use the site](https://league.squeakyfiddlepro.me/). To run it yourself, install [Bun](https://bun.sh/) and the [Node.js](https://nodejs.org/) version in [`site/.node-version`](site/.node-version), then:

```sh
git clone https://github.com/AaravJuneja/whole-table.git
cd whole-table/site
bun install
bun run build
bunx astro preview
```

This version uses made-up results and labels them as fictional. To try the weekly model, follow the [example with invented matches](research/README.md#try-it-with-invented-matches).

The site is Astro, HTML and CSS, with no JavaScript in the browser. The models are Python and C.

## Read more

| File | What's in it |
| --- | --- |
| [EXPERIMENTS.md](EXPERIMENTS.md) | Every plan, test and result, in order |
| [METHODOLOGY.md](METHODOLOGY.md) | How clubs become a league figure, and what we left out |
| [DATA.md](DATA.md) | Where the match data comes from and what we can share |
| [PLAN.md](PLAN.md) | Where the project stands and what comes next |
| [FINDINGS.md](FINDINGS.md) | What we learned before building the model |
| [RANKING-SYSTEMS.md](RANKING-SYSTEMS.md) | How other rankings work |
| [PILOT.md](PILOT.md) | Which seasons and matches we checked first |
| [research/README.md](research/README.md) | The newer models, and how to try them |
| [site/EXPORT.md](site/EXPORT.md) | The file format the site reads |
| [DESIGN.md](DESIGN.md) and [HOSTING.md](HOSTING.md) | Design and hosting decisions |

The [`live-results`](https://github.com/AaravJuneja/whole-table/tree/live-results) branch holds OpenLigaDB match results, checked every three hours. Found a mistake? [Report a problem](https://github.com/AaravJuneja/whole-table/issues/new?template=report-a-problem.yml).

## Licence

- **Code:** [AGPL 3.0 only](LICENSE). You may use, change and share it, even commercially. If you share it, include or offer the full source under the same licence and mark your changes. If people use your changed version over a network, offer them its source too. Keep the copyright notices. Files that point to [NOTICE](NOTICE) also need the credit described there.
- **Our writing, charts and results:** [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Credit "Whole Table by Aarav Juneja", link to https://league.squeakyfiddlepro.me, and share adapted versions under the same licence.
- **Artwork:** please ask first. That includes the banner in `.github`, and the posters with their HTML, stylesheets and our images, in `site/src/art`, `site/public/art` and `site/originals`. If you publish your own version of the site, replace them.
- **Match lists, club names, league tables, league logos, fonts and icons:** their own terms, listed in [DATA.md](DATA.md) and [site/ASSETS.md](site/ASSETS.md).
