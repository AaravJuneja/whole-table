<img src=".github/banner.webp" alt="Whole Table: which football league is strongest when every club counts?" width="100%">

Whole Table compares football leagues by giving every club equal weight, from the champions to last place. It also shows how sure each answer is.

**[See the ranking](https://league.squeakyfiddlepro.me/)** · [Compare two leagues](https://league.squeakyfiddlepro.me/versus/) or [two clubs](https://league.squeakyfiddlepro.me/clubs/) · [How it works](https://league.squeakyfiddlepro.me/method/) · [How each check went](https://league.squeakyfiddlepro.me/checks/)

> [!NOTE]
> This is an experiment. The ranking passed [our checks](EXPERIMENTS.md#the-three-real-seasons-result-of-29-december-2026) on matches already played, one of them on the second try, but that doesn't prove the order is right.

## The ranking so far

Nine European divisions in 2025/26, the latest full season. There are also tables for [2026/27 so far](https://league.squeakyfiddlepro.me/2026-27/), [2024/25](https://league.squeakyfiddlepro.me/2024-25/), [2023/24](https://league.squeakyfiddlepro.me/2023-24/), [2022/23](https://league.squeakyfiddlepro.me/2022-23/), [2021/22](https://league.squeakyfiddlepro.me/2021-22/), [2020/21](https://league.squeakyfiddlepro.me/2020-21/), [2019/20](https://league.squeakyfiddlepro.me/2019-20/), [2018/19](https://league.squeakyfiddlepro.me/2018-19/), [2017/18](https://league.squeakyfiddlepro.me/2017-18/) and [2016/17](https://league.squeakyfiddlepro.me/2016-17/).

| Possible rank | Division | Expected points share |
| --- | --- | ---: |
| 1st to 2nd | Premier League | 70.0% |
| 2nd to 5th | La Liga | 57.3% |
| 2nd to 6th | Bundesliga | 56.6% |
| 2nd to 6th | Serie A | 55.9% |
| 2nd to 6th | Ligue 1 | 53.8% |
| 4th to 9th | Primeira Liga | 44.1% |
| 6th to 9th | Segunda | 38.3% |
| 6th to 9th | Championship | 37.6% |
| 6th to 9th | Eredivisie | 36.5% |

A win counts as one point, a draw as half and a loss as zero, so 50% is an even contest. **Most neighbours are too close to order.** The Premier League is clearly ahead of the rest. La Liga, the Bundesliga, Serie A and Ligue 1 are clearly ahead of the last three, but we can't say which of the four is strongest. The Primeira Liga could belong with either group.

## How it works

- **Every club counts.** A league's figure is the average of all its clubs, not just the ones that play in Europe.
- **Matches link the leagues.** European and cup games show how clubs from different divisions compare. League games show how clubs compare inside their own division.
- **Uncertainty stays visible.** Each division gets a range of possible ranks. We only call one stronger when the evidence is clear.
- **Checks come first.** We write down the limits before scoring forecasts, then publish what happened, including the failures.

## Where it stands

**The ranking comes from our second model.** The first one [failed a check](EXPERIMENTS.md#result-the-release-check-failed-26-december-2026): clubs in the top third of their division did better than it forecast. We marked its rankings as provisional and built another. Before the new one could replace them, it had to:

- **Forecast matches it had never been scored on.** It [beat Elo and a simpler model](EXPERIMENTS.md#sealed-test-result-29-december-2026) on 4,835 European matches from seven seasons.
- **Find answers we already knew.** It passed on [500 invented seasons](EXPERIMENTS.md#known-answer-simulations-counted-result-29-december-2026) and, after a fix, on [120 more](EXPERIMENTS.md#extra-invented-seasons-second-result-29-december-2026).
- **Give each league a steady place.** All nine passed [every check](EXPERIMENTS.md#the-three-real-seasons-result-of-29-december-2026) in all three seasons, such as taking away a league's most important matches.

**It's still an experiment.** We had already seen these seasons, and only new matches can test it properly. A version for league matches [forecasts them before kickoff](https://github.com/AaravJuneja/whole-table/tree/forecasts), with a public timestamp for each batch. That test counts matches from 1 January 2027. [PLAN.md](PLAN.md) has the next steps.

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
