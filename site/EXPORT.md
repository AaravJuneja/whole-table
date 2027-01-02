# Release export, version 1

The site reads finished JSON files when it is built. A release uses the one export described here. The findings build also reads the file of each season, and can read the match forecasts. The site formats figures and never fits, ranks, or combines ranges. Every field here appears on a page or decides what a page may show.

## Conventions

- **Shares** are fractions from 0 to 1 at full precision. The site shows them as percentages. A win counts 1, a draw 0.5, a loss 0, at 90 minutes.
- **Estimate** is `{ "value", "low", "high" }`: the posterior median and the central 90% range.
- **Dates** are `YYYY-MM-DD`. **IDs** are lowercase words joined by hyphens.
- A figure that is not published is absent, with a `reason`. It is never zero, null, or a placeholder number.
- Unknown fields, versions and states stop the build.

## Top level

| Field | Content |
| --- | --- |
| `version` | `1` |
| `kind` | `"example"` for invented data, `"release"` for a checked export, `"findings"` for a run that failed a release-wide check. Each build command refuses the other kinds. |
| `season` | `"2024/25"` |
| `inputsFrom`, `cutoff`, `computedOn` | First match date used, last match date used, and the date of the fit. |
| `model` | `{ "commit", "inputManifest", "draws" }` |
| `divisions` | Every division in the opponent pool, in alphabetical order by name. |
| `pairs` | One entry for each unordered pair of divisions. |
| `checks` | Release-wide checks. |
| `accuracy` | Results of the forecast test. |
| `sources` | Credits. |

## Division

| Field | Content |
| --- | --- |
| `id`, `name`, `country`, `tier` | Identity. |
| `state` | `"placed"`, `"domestic"`, or `"not_rated"`. |
| `reason` | A reader-facing sentence. Required unless `state` is `"placed"`. |
| `rank` | `{ "best", "worst", "of" }`. Only when placed. `of` counts the placed divisions. |
| `figures` | Absent when not rated. See below. |
| `clubs` | `[{ "id", "name", "estimate", "newcomer" }]`, alphabetical. `estimate` is absent when not rated. `newcomer` means the club was in none of the nine divisions the season before. |
| `evidence` | See below. |
| `checks` | Checks that apply to this division alone. |
| `finalTable` | See below. |

**`figures`** has `scale`:

- `"shared"`, when placed: `whole`, `median`, `top`, `middle`, `bottom` and `spread`, each an estimate, plus `thirds: { "top", "middle", "bottom" }` with the number of clubs in each. All are expected points shares against the same pool of nine rosters. Spread is the highest club figure minus the lowest.
- `"own"`, for a domestic profile: `top`, `middle`, `bottom`, `spread` and `thirds`. Club figures are expected shares against the other clubs in the same division, minus that division's median, so they can be negative. They cannot be compared with any other division, and `whole` and `median` are absent.

**`evidence`**

| Field | Content |
| --- | --- |
| `domestic` | `{ "expected", "used", "notes" }`: regular-season matches in the release season and a sentence for each one left out. A season in progress adds `remaining`, the matches still to come at the cutoff. The four must add up. |
| `window` | `{ "from", "to" }`: the seasons the links cover. |
| `direct` | `{ "matches", "ownClubs", "latest" }`: matches against the other eight divisions. `latest` is absent when there are none. |
| `opponents` | `[{ "name", "division", "uefa", "cup" }]`: match counts for each of the other divisions met. `division` is its ID. |
| `outside` | UEFA matches against clubs outside the nine divisions. |
| `largest` | `{ "clubs", "matches", "share" }`: the names of the most-linked club or clubs, matches per club, and that club's share of `direct.matches`. Absent when there are none. |

**`finalTable`** is either `{ "status": "verified", "rows", "source", "notes" }` or `{ "status": "withheld", "reason" }`. A row is `{ "position", "club", "played", "won", "drawn", "lost", "goalsFor", "goalsAgainst", "adjustment", "points" }`, where `club` is the club ID and `adjustment` is the signed points change, usually 0. `source` is `{ "name", "url" }`.

## Pair

`{ "a", "b", "status", "gap", "aAhead", "bAhead" }`, with `a` before `b` alphabetically by ID.

- `status` is `"a_stronger"`, `"b_stronger"`, `"not_separated"`, or `"withheld"`.
- `gap` is the estimate of A's whole-roster figure minus B's. `aAhead` and `bAhead` are the fractions of the same joint draws with each one ahead; a tied draw counts for neither. All three are absent when withheld.
- If either division is not placed, the pair is `"withheld"`.
- One league is stronger only when it is ahead in at least 95.5% of draws. The site reads `status` and never derives it from ranges.

## Check

`{ "id", "name", "status", "summary", "values" }`, where `status` is `"pass"`, `"fail"`, or `"review"`, and `values` is `[{ "label", "value", "limit" }]` with display-ready strings and an optional `limit`.

Each required check appears exactly once:

| Scope | Required `id` |
| --- | --- |
| Release | `known-answers`, `log-loss-elo`, `log-loss-base-rates`, `calibration-uefa`, `calibration-thirds` |
| Every division | `starting-strength`, `direct-links`, `link-removal` |
| Second tiers only | `calibration-cup` as well |

A release build stops if a release-wide check is missing, repeated, or not `"pass"`, or if the same is true of a required check for a placed division. Each `link-removal` value names the cut and the number of matches it dropped, which differs from the direct-link counts in `evidence`. It gives the shift in points and the standardized sensitivity shift, with the `limit` that applies. The standardized value divides the shift by the square root of the increase in posterior variance after the cut. It is not a test statistic. When that increase is no more than twice its simulation error, the value is undefined and only the shift in points is given. The limit is then 10 points, including twice the simulation error of the shift.

## Accuracy

| Field | Content |
| --- | --- |
| `seasons` | `["2022/23", "2023/24", "2024/25"]` |
| `scores` | `[{ "group", "matches", "model", "elo", "baseRates" }]`: mean log loss. Groups are all cross-division matches, UEFA matches, domestic cup matches, league matches, and the cup matches of each second tier. An optional `note` marks a group that is reported but decides nothing. |
| `differences` | `[{ "against", "value", "byMatch", "byPairSeason" }]`: model minus benchmark across all cross-division matches, with two 90% intervals as `{ "low", "high" }`. Negative favours the model. |
| `calibration` | `[{ "group", "kind", "results", "observed", "expected", "standardized" }]`: `kind` is `"uefa"`, `"third"`, or `"cup"`. Points shares, and the residual in standard deviations. A group that cannot be tested has no `standardized` value and has a `reason`. A group with no matches has `results` 0, a `reason`, and none of the three figures. |
| `limits` | `{ "uefa", "third", "cup" }`: the simulated limit for the largest absolute residual in each family, at full precision. Both second tiers share the `cup` limit. A family with no limit is absent. The checks show the same limits rounded. A release build needs one UEFA row for each top tier, one cup row for each second tier, and the `top`, `middle` and `bottom` thirds. It stops if a UEFA row, a third, or the cup row of a placed division is untested or exceeds its limit. |

## Findings

`bun run findings <findings.json>` publishes a failed run. The format is the same, with these differences:

- At least one release-wide check is `"fail"`, and each forecast check must agree with the figures in `accuracy`.
- Every division is `"not_rated"` and every pair is `"withheld"`, so the file cannot hold a strength estimate.

The site uses these findings for the first model's record on the Checks page.

## Seasons

`site/season-2016.json` through `site/season-2026.json` hold the rankings. The exporter in [`research/ranking.py`](../research/ranking.py) uses the saved result of each season, and their `kind` is `"experimental"`. Each has the top-level fields of the findings file, without `checks`, `accuracy` and `sources`. Each division has its `clubs`, `finalTable`, `evidence` and `checks`: `starting-strength`, `direct-links`, `link-removal` and, in the second tier, `calibration-cup`. It also has:

- `whole`: the average share of points with the fitted UEFA effect, and the widest 90% range across both effects.
- `rank`: the widest range of places across both effects.
- `unresolved`: true when a check hasn't passed.

In a pair, `gap` is the difference between the two averages with its widest range, and `aAhead` and `bAhead` are the lower of the shares at the two effects. So they can add up to less than one. `draws` counts both sets of runs.

`counted` holds the number of league, UEFA and cup matches from that season, and `unconfirmed` the league scores Football-Data.co.uk doesn't have yet. [`research/latest.py`](../research/latest.py) writes a newer 2026/27 file after matches, and the build takes it as its third file: `bun run findings <findings.json> <predictions.json> <season-2026.json>`. When only the comparison was made again, `checkedTo` is the last match its checks cover, apart from direct links. If an update withdraws or changes inputs used by the last set of checks, we fall back to the checks from the original release until the next complete run. Adding previously unavailable shots to an unchanged result preserves the last checks.

The findings build stops if the divisions differ from the findings, or if a table or the match evidence doesn't add up. It stops if a division's `expected` matches aren't home and away against every other club. It also stops if a pair is withheld, if the stronger league of a pair has a rank range wholly below the other's, if a pair's gap contradicts its two estimates or its shares, or if a division's `unresolved` flag contradicts its checks. It doesn't recalculate the checks. It puts the latest full season at the usual addresses and the others under their own, such as `/2024-25/`. A season with matches still to come is labelled “so far” and can't take the usual addresses.

The domestic ledger's `used`, table-only `notes`, optional `remaining` and optional `cancelled` add up to `expected`. Official table games sum to twice the scheduled matches less the remaining and cancelled fixtures. A season with cancelled matches is complete once nothing remains.

Under their separate registered rules, [2016/17](../EXPERIMENTS.md#historical-placement-201617-rule-of-2-january-2027), [2017/18](../EXPERIMENTS.md#historical-placement-201718-rule-of-2-january-2027), [2018/19](../EXPERIMENTS.md#historical-placement-201819-rule-of-1-january-2027), [2019/20](../EXPERIMENTS.md#historical-placement-201920-rule-of-1-january-2027), [2020/21](../EXPERIMENTS.md#historical-placement-202021-rule-of-31-december-2026), [2021/22](../EXPERIMENTS.md#historical-placement-202122-rule-of-31-december-2026), [2022/23](../EXPERIMENTS.md#historical-placement-202223-rule-of-30-december-2026) and [2023/24](../EXPERIMENTS.md#historical-placement-202324-rule-of-30-december-2026) each need all nine divisions complete with passing checks. The site verifies the SHA-256 of each reviewed export's JSON content before it builds the archive. Each export comes from the single saved historical fit and the independently checked domestic tables; public builds don't have the private match data needed to repeat the schedule checks.

## Eleven-division comparison

`site/comparison-2025.json` has `kind: "expansion"` and its own address, `/2025-26/eleven/`. It carries the same ranking, checks and evidence fields as the season files, with the nine reference divisions followed by Pro League and Süper Lig. It must contain all 55 pairs, eleven passing divisions and the exact reviewed JSON digest. It is separate from the season switch and never changes the active comparison pool, club pages or forecast test.

The Pro League's `finalTable` holds its regular season. The top-level `playoffs` holds its `champions`, `europe` and `relegation` group tables. The rows have the final league position and group results, with `startingPoints` in place of `adjustment`. The first two groups start with half their regular season points rounded up; the relegation group keeps all regular season points. The standings and fixture checks reconcile the 240 regular matches and 72 group matches separately. Standalone qualification and relegation deciders are outside these tables.

## Current clubs

Pass `clubs.json` as the optional fourth file to `bun run findings`. Without it the site omits the club pages and links. `bun run build` uses invented data from `example.ts`.

The file contains `version: 1`, `season`, `asOf` (last match counted), an optional `inputs` checksum and `leagues`. Each league has its `id`, its own `asOf`, `clubs`, `chances` and `ahead`. The divisions and clubs must match the newest season by ID. Names and records come from the season files. The table cutoff can differ from `asOf`.

Each club has `id`, `strength` (an estimate of points share against every other club in its division, home and away) and `rank` (`best`, `worst`, `of` for the central 90% of positions by strength). The pair page reports the distance between the two estimates. There is no range for that difference in this file.

Both square matrices follow the order of `clubs` and have nulls only on the diagonal. `chances[i][j]` gives home win, draw and away win at 90 minutes with club `i` at home to `j`. These shares can be rounded to four decimal places. `ahead[i][j]` is the share of runs where `i` is stronger than `j`. The threshold is 95.5% before display rounding.

## Source

`{ "name", "url", "licence", "licenceUrl", "credit", "use" }`. `licence` and `licenceUrl` are absent when the source has no open licence.
