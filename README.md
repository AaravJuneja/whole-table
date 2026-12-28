<img src=".github/banner.webp" alt="Whole Table: which football league is strongest when every club counts?" width="100%">

Whole Table compares football leagues by giving every club equal weight, from the champions to last place. It also shows how sure each answer is.

**[See the ranking](https://league.squeakyfiddlepro.me/)** · [Compare two leagues](https://league.squeakyfiddlepro.me/versus/) · [How it works](https://league.squeakyfiddlepro.me/method/) · [How each check went](https://league.squeakyfiddlepro.me/checks/)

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

On 508 matches between divisions from 2022/23 to 2024/25, the forecasts scored better than Elo ratings. They [failed one check](EXPERIMENTS.md#result-the-release-check-failed-26-december-2026) because clubs in the top third of their division did better than forecast. A [newer model that updates every week](research/README.md) has done better:

- **Inside leagues:** it passed [its one-time test](EXPERIMENTS.md#result-passed-28-december-2026) on 47,886 matches. It now [forecasts matches before kickoff](https://github.com/AaravJuneja/whole-table/tree/forecasts), with a public timestamp for each batch.
- **Between leagues:** a version that also uses European matches passed [another one-time test](EXPERIMENTS.md#sealed-test-result-29-december-2026) on 4,835 UEFA matches. It still has to pass simulations and placement checks before it can replace the table above.

## The posters

The main pages open with animated football posters, drawn for this project and animated with CSS alone. [Play all nine](https://league.squeakyfiddlepro.me/posters/).

<p>
  <a href="https://league.squeakyfiddlepro.me/posters/knit/"><img src="site/public/art/knit-print.webp" width="32%" alt="Away days: knitted football scarves, one reading Whole Table"></a>
  <a href="https://league.squeakyfiddlepro.me/posters/arch/"><img src="site/public/art/arch-print.webp" width="32%" alt="Over the wall: arched Whole Table lettering above a football"></a>
  <a href="https://league.squeakyfiddlepro.me/posters/ultra/"><img src="site/public/art/ultra-print.webp" width="32%" alt="World in motion: Whole Table lettering wrapped around a globe"></a>
</p>

## Run it

You don't need to install anything to [use the site](https://league.squeakyfiddlepro.me/). To run it yourself, install [Bun](https://bun.sh/), then:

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
- **Our writing, charts and results:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit "Whole Table by Aarav Juneja" and link to https://league.squeakyfiddlepro.me.
- **Artwork:** please ask first. That includes the banner in `.github`, and the posters with their HTML, stylesheets and our images, in `site/src/art`, `site/public/art` and `site/originals`. If you publish your own version of the site, replace them.
- **Match lists, club names, league tables, league logos, fonts and icons:** their own terms, listed in [DATA.md](DATA.md) and [site/ASSETS.md](site/ASSETS.md).
