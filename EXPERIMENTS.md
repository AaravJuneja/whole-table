# Offline ranking experiments

This is the full record of our plans, tests and results, roughly in date order. Older entries can describe plans that later changed, and corrections are noted. The [pilot inventory](PILOT.md) records what the inputs cover, and [METHODOLOGY.md](METHODOLOGY.md) describes the method. Where things stand:

| Test | Result |
| --- | --- |
| [First model: release check](#result-the-release-check-failed-26-december-2026) | Failed. The rule said to publish no ranking, but we [showed it as provisional](#provisional-ranking-27-december-2026) until 30 December |
| [Newer model: league forecasts made once in July](#july-confirmation-result-of-27-december-2026) | Failed |
| [Newer model: league forecasts updated weekly](#result-passed-28-december-2026) | Passed |
| [Newer model: UEFA matches](#sealed-test-result-29-december-2026) | Passed |
| [Newer model: simulations](#known-answer-simulations-counted-result-29-december-2026) | Passed on invented seasons |
| [Newer model: extra simulations for 2025/26 and 2026/27](#extra-invented-seasons-second-result-29-december-2026) | Passed on the second set, after a fix. In the [first](#extra-invented-seasons-first-result-29-december-2026), three of 120 fits stopped with a numerical error |
| [Review of the settings search](#review-of-the-settings-search-30-december-2026) | One search failed with the first revision. The final revision kept the decisions and coverage of the second set |
| [Newer model: checks on each league's place](#the-three-real-seasons-result-of-29-december-2026) | Passed in 2024/25, 2025/26 and 2026/27 so far |
| [Historical placement: 2023/24](#historical-placement-202324-result-of-30-december-2026) | Schedule, invented seasons and real placement checks passed |
| [Historical placement: 2022/23](#historical-placement-202223-result-of-30-december-2026) | Schedule, invented seasons and real placement checks passed |
| [Historical placement: 2021/22](#historical-placement-202122-result-of-31-december-2026) | Schedule, invented seasons and real placement checks passed on the corrected input |
| [Historical placement: 2020/21](#historical-placement-202021-result-of-31-december-2026) | Schedule, invented seasons and real placement checks passed |
| [Newer model: forecasts before kickoff](#forecasts-before-kickoff-rule-of-28-december-2026) | Counting starts on 1 January 2027 |
| [Clubs inside their own division: ranges and claims](#second-club-check-result-29-december-2026) | Passed on invented seasons |
| [Shortcut for updating 2026/27 after matches](#quick-update-result-29-december-2026) | Failed, so we refit in full instead |

The [post-hoc review](#post-hoc-review-22-december-2026) reinterprets the league-effects comparison without changing its frozen rules or verdict.

## Cross-tier continuity: pre-registration, 14 December 2026

**Question.** In England and Spain's top two tiers, does a club carrying its rating between divisions establish enough of a tier gap to predict held-out cup results? Does adding earlier direct cup matches improve those predictions? Fit England and Spain separately. Primera Federación is outside this experiment: two pinned seasons do not give its clubs the continuous history needed for this test.

### Frozen method and split

- **Ratings:** plain 400-point Elo, updating on regulation-time win, draw, or loss without a goal-margin adjustment. For home rating difference `d` including home advantage, expected points are `1 / (1 + 10^(-d/400))`. Transfer `K × (actual points minus expected points)` from away to home. Use points of 1, 0.5, and 0. The rating at the start of a date is used for all forecasts that day; apply updates after making those forecasts.
- **Continuity:** start every club at 1,500 in 2016/17. Clubs that appear in the prior season in either tracked tier keep their ratings. A club entering from outside both tracked tiers takes the mean end-of-season rating of clubs that just left tier 2 for outside the tracked set. Apply that same assumption to returning clubs after an absence. Club histories that span divisions carry the link; no automatic bonus is applied for promotion.
- **Calibration:** per country, try `K` of 10, 15, 20, 25, or 30 and home advantage of 0, 25, 50, 75, or 100 Elo points. Warm up on 2016/17 and 2017/18. For each pair, fit a symmetric ordered logit to the one-step-ahead rating differences and home/draw/away results in 2018/19 to 2023/24. For scaled difference `x = d/400`, estimate positive `β` and `t`: `P(away) = logistic(-t - βx)`, `P(home) = logistic(βx - t)`, and `P(draw) = 1 - P(away) - P(home)`. Choose the pair with minimum domestic calibration log loss. This pre-target selection score is in-sample for the calibrator. Freeze the parameters for both arms before 2024/25.
- **Arm A:** domestic regular-season matches only. **Arm B:** the same domestic matches plus tier 1 versus tier 2 cup games played before 1 January 2025 in the pinned 2024/25 files, using the same `K`. Same-tier cup games and earlier cup seasons are excluded from both arms. After the cutoff, only domestic matches update ratings, using results from strictly earlier dates for each forecast. The target cup games never update either arm in Stage 1.
- **Stage 1 targets:** every pinned 2024/25 tier 1 versus tier 2 cup match on or after 1 January 2025 with an identifiable 90-minute outcome. One-leg ties sent to extra time or kicks are draws at 90 minutes. A second leg that went to extra time needs its own regulation score. The nominal home team receives home advantage unless the round is neutral by rule. Check venue sensitivity by dropping any known relocated target; the absence of a known relocation does not verify every venue.
- **Start-invariance:** repeat Arm A with a 200-point initial tier 1 lead. Use the same country settings and compare the tier gaps at the start of 2024/25, after the roster change and before any matches of that season. The test contrasts starting values with the same match and continuity rules.

### Scores and decision rules

- Report home/draw/away log loss, Brier score (sum over three outcomes), and ranked probability score (average over the two cumulative boundaries). Compare with that country's pre-2024/25 domestic home/draw/away frequencies; make the win and loss frequencies symmetric for a neutral ground.
- Report the top-tier club's observed minus expected points share and the difference in log loss, Arm A minus Arm B. Use 90% percentile intervals from 10,000 match-level bootstrap draws, seed 20261214. Keep predictions paired across arms; pooled resampling preserves country sample sizes. Repeated clubs and tournament selection mean these intervals are descriptive for the tested matches.
- Check domestic log loss from the cutoff through the end of 2024/25. If Arm B is worse by more than 0.005, investigate the implementation and the effect of earlier cup updates before interpreting its comparison with Arm A.
- **Keep the rule** if either country retains more than 25 Elo points of separation between the two starting assumptions, or if Arm A's absolute bias is at least 0.10 and its 90% interval excludes zero. **Deferred** if those failure conditions do not trigger and fewer than 50 targets are available, more than 20% are excluded, or cross-season identities are unresolved. Stage 1 can flag failure; it cannot establish a pass.
- **Continuity becomes supporting evidence** only if Stages 1 and 2 together have at least 50 targets, start-invariance passes in both countries, the Arm A bias interval includes zero with absolute bias below 0.10, and Arm A's pooled log loss is no more than 0.03 worse than Arm B's. Applies only to pyramids with at least eight continuous seasons in both tiers. Continuity alone still cannot place a division.
- **Stage 2:** verify the 2025/26 public-reference cup targets before evaluation, including outcomes and venue basis. Keep them out of both fits. Arm B may use all eligible 2024/25 cup results, including the Stage 1 targets now in the past. Public reference rows are evaluation inputs only and stay local. Record the Stage 2 target exclusions and protocol before running it if needed.

### Stage 1 input manifest

**Domestic sources.** Use the [pinned OpenFootball JSON export](https://github.com/openfootball/football.json/tree/3b8066e9c5825a84536185b8f11482cee3c7cb97), `en.1`, `en.2`, `es.1`, and `es.2` for 2016/17 to 2024/25. Use [England Football.TXT](https://github.com/openfootball/england/tree/6e4993ec11ef5f5951ad0d6406f2c98eafa57c34) for Championship 2016/17 and 2017/18, and [Spain Football.TXT](https://github.com/openfootball/espana/tree/2a585f770010c88d2bd9875f7ab9ecbcf8a9d5dd) for Segunda 2021/22 through 2023/24. Fill only the nine unscored Segunda 2024/25 fixtures in [matchday 42](https://www.laliga.com/en-GB/laliga-hypermotion/results/2024-25/gameweek-42) with [Football Charts v2026.10](https://doi.org/10.5281/zenodo.23348754): Málaga versus Burgos, Huesca versus Eldense, Almería versus Tenerife, Cartagena versus Mirandés, Deportivo versus Elche, Oviedo versus Cádiz, Levante versus Eibar, Racing Santander versus Granada, and Córdoba versus Albacete. The other two matchday 42 fixtures retain the OpenFootball records. Football Charts is CC BY 4.0; see [input rights](PILOT.md#inputs-and-reuse). Exclude all domestic play-offs, 21 Reus awards and the Bolton versus Brentford award. Unplayed, abandoned, and placeholder rows never supply an outcome.

**Identity.** Normalize punctuation, accents and case; drop English terminal `FC` and `AFC`, and treat `and` and `&` the same in club names. Resolve Spain's short/full aliases for Atlético de Madrid, Alavés, Espanyol, Celta, Rayo, Betis, Real Madrid, Real Sociedad and Valladolid against the rosters. Reserve suffixes stay in club identities. Every domestic season reconciles to its full directed pair set and the two rosters have no club in common. Every transition introduces and loses three tier-2 clubs outside the tracked English set and four outside the tracked Spanish set. The cross-tier edges within the tracked set are:

| New season | England up | England down | Spain up | Spain down |
| --- | --- | --- | --- | --- |
| 2017/18 | Brighton, Huddersfield, Newcastle | Hull, Middlesbrough, Sunderland | Getafe, Girona, Levante | Granada, Osasuna, Sporting Gijón |
| 2018/19 | Cardiff, Fulham, Wolves | Stoke, Swansea, West Brom | Huesca, Rayo, Valladolid | Deportivo, Las Palmas, Málaga |
| 2019/20 | Aston Villa, Norwich, Sheffield United | Cardiff, Fulham, Huddersfield | Granada, Mallorca, Osasuna | Girona, Huesca, Rayo |
| 2020/21 | Fulham, Leeds, West Brom | Bournemouth, Norwich, Watford | Cádiz, Elche, Huesca | Espanyol, Leganés, Mallorca |
| 2021/22 | Brentford, Norwich, Watford | Fulham, Sheffield United, West Brom | Espanyol, Mallorca, Rayo | Eibar, Huesca, Valladolid |
| 2022/23 | Bournemouth, Fulham, Nottingham Forest | Burnley, Norwich, Watford | Almería, Girona, Valladolid | Alavés, Granada, Levante |
| 2023/24 | Burnley, Luton, Sheffield United | Leeds, Leicester, Southampton | Alavés, Granada, Las Palmas | Elche, Espanyol, Valladolid |
| 2024/25 | Ipswich, Leicester, Southampton | Burnley, Luton, Sheffield United | Espanyol, Leganés, Valladolid | Almería, Cádiz, Granada |

**Cup outcomes and venues.** The following use [EFL Cup 2024/25](https://github.com/openfootball/england/blob/6e4993ec11ef5f5951ad0d6406f2c98eafa57c34/2024-25/eflcup.txt), [FA Cup 2024/25](https://github.com/openfootball/england/blob/6e4993ec11ef5f5951ad0d6406f2c98eafa57c34/2024-25/facup.txt), and [Copa del Rey 2024/25](https://github.com/openfootball/espana/blob/2a585f770010c88d2bd9875f7ab9ecbcf8a9d5dd/2024-25/cup.txt), home club first. All entries use nominal home by format. No neutral round occurs in this set and no relocation was identified in the records inspected. For example, the FA confirms [Plymouth versus Liverpool at Home Park](https://www.thefa.com/news/2025/feb/09/plymouth-stun-liverpool-in-emirates-fa-cup-20250209) and [Preston versus Aston Villa at Deepdale](https://www.thefa.com/news/2025/mar/30/emirates-fa-cup-quarterfinal-aston-villa-preston). Outcomes without a note use the file's regulation score. Zero eligible Stage 1 targets were excluded. No 2025/26 fixture enters Stage 1.

| Date | EFL Cup match used only by Arm B | 90-minute score | Score basis if extra time or kicks |
| --- | --- | --- | --- |
| 2024-08-27 | Crystal Palace vs Norwich City | 4-0 | |
| 2024-08-28 | Wolverhampton Wanderers vs Burnley | 2-0 | |
| 2024-08-28 | Cardiff City vs Southampton | 3-5 | |
| 2024-09-17 | Preston North End vs Fulham | 1-1 | Straight to kicks; [EFL match centre](https://www.efl.com/match-centre/g2484362) confirms regulation score |
| 2024-09-17 | Queens Park Rangers vs Crystal Palace | 1-2 | |
| 2024-09-18 | Coventry City vs Tottenham Hotspur | 1-2 | |
| 2024-09-24 | Manchester City vs Watford | 2-1 | |
| 2024-10-29 | Southampton vs Stoke City | 3-2 | |
| 2024-10-29 | Brentford vs Sheffield Wednesday | 1-1 | Straight to kicks; score separately recorded in the file |
| 2024-10-30 | Preston North End vs Arsenal | 0-3 | |

| Date | Held-out FA Cup match | 90-minute score |
| --- | --- | --- |
| 2025-01-09 | Fulham vs Watford | 4-1 |
| 2025-01-11 | Bristol City vs Wolverhampton Wanderers | 1-2 |
| 2025-01-11 | Leicester City vs Queens Park Rangers | 6-2 |
| 2025-01-11 | Norwich City vs Brighton & Hove Albion | 0-4 |
| 2025-01-11 | AFC Bournemouth vs West Bromwich Albion | 5-1 |
| 2025-01-11 | Brentford vs Plymouth Argyle | 0-1 |
| 2025-01-11 | Nottingham Forest vs Luton Town | 2-0 |
| 2025-01-12 | Southampton vs Swansea City | 3-0 |
| 2025-02-08 | Southampton vs Burnley | 0-1 |
| 2025-02-08 | Coventry City vs Ipswich Town | 1-4 |
| 2025-02-09 | Blackburn Rovers vs Wolverhampton Wanderers | 0-2 |
| 2025-02-09 | Plymouth Argyle vs Liverpool | 1-0 |
| 2025-02-28 | Aston Villa vs Cardiff City | 2-0 |
| 2025-03-01 | Crystal Palace vs Millwall | 3-1 |
| 2025-03-01 | Manchester City vs Plymouth Argyle | 3-1 |
| 2025-03-30 | Preston North End vs Aston Villa | 0-3 |

| Date | Held-out Copa del Rey match | 90-minute score | Score basis if extra time or kicks |
| --- | --- | --- | --- |
| 2025-01-03 | Granada vs Getafe | 0-0 | [LaLiga match report](https://www.laliga.com/en-GB/match/temporada-2024-2025-copa-del-rey-granada-cf-getafe-cf-4) separates regulation and the 0-1 extra-time result |
| 2025-01-03 | Racing Ferrol vs Rayo Vallecano | 1-3 | |
| 2025-01-04 | Huesca vs Real Betis | 0-1 | |
| 2025-01-04 | Tenerife vs Osasuna | 1-2 | |
| 2025-01-04 | Almería vs Sevilla | 4-1 | |
| 2025-01-05 | Elche vs Las Palmas | 4-0 | |
| 2025-01-05 | Racing Santander vs Celta Vigo | 2-3 | |
| 2025-01-05 | Cartagena vs Leganés | 1-2 | |
| 2025-01-07 | Eldense vs Valencia | 0-2 | |
| 2025-01-15 | Almería vs Leganés | 2-3 | |
| 2025-01-15 | Elche vs Atlético de Madrid | 0-4 | |

The 27 targets are 16 in England and 11 in Spain. None of the eligible England EFL Cup meetings occur after the cutoff. None of the eligible Spain cup meetings precede it, so the two arms must agree exactly in Spain in Stage 1.

### Stage 1 results, 14 December 2026

**Verdict: keep the rule.** After eight season transitions, England and Spain both retained more than the pre-registered 25-point limit from the 200-point starting assumption. In Spain, the continuity-only arm also underpredicted the top-tier clubs' points share by 0.221, with the 90% interval above zero. This result applies to the tested Elo replay and two pyramids; it does not establish that every continuity model will behave the same way.

| Country | Calibration matches | K | Home advantage | Ordered logit β, t | Tier gap with equal starts | Tier gap with +200 tier 1 start | Residual difference |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| England | 5,591 | 20 | 50 | 2.273, 0.551 | 227.4 | 256.2 | **28.8** |
| Spain | 5,031 | 15 | 75 | 2.342, 0.679 | 157.9 | 185.3 | **27.5** |

Tier gaps are at the start of 2024/25, in Elo points, averaged across each full roster. They are internal diagnostics of sensitivity to initialization. Holdout results below use 90-minute outcomes only. Bias is observed minus expected points share for the tier 1 club. A positive difference in log loss favours the model with earlier cup links.

| Country | Held-out matches | Tier 1 win/draw/loss | Arm A log loss | Arm B log loss | Base-rate log loss | A minus B, 90% interval | Arm A bias, 90% interval | Arm B bias, 90% interval |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- | --- |
| England | 16 | 13/0/3 | 0.8058 | 0.8007 | 0.9668 | +0.0051 (-0.0017 to +0.0110) | +0.080 (-0.095 to +0.239) | +0.076 (-0.098 to +0.234) |
| Spain | 11 | 8/1/2 | 0.9267 | 0.9267 | 1.2334 | 0.0000 | +0.221 (+0.029 to +0.388) | +0.221 (+0.029 to +0.388) |
| Pooled | 27 | 21/1/5 | 0.8551 | 0.8521 | 1.0754 | +0.0030 (-0.0010 to +0.0065) | +0.137 (+0.012 to +0.256) | +0.135 (+0.009 to +0.254) |

| Country | Brier A / B / base rate | Ranked probability score A / B / base rate | Domestic fixtures after cutoff | Domestic log loss A / B |
| --- | --- | --- | ---: | --- |
| England | 0.4206 / 0.4172 / 0.5823 | 0.1909 / 0.1893 / 0.2611 | 460 | 1.00486 / 1.00548 |
| Spain | 0.5440 / 0.5440 / 0.7559 | 0.2078 / 0.2078 / 0.3155 | 432 | 0.99078 / 0.99078 |
| Pooled | 0.4709 / 0.4688 / 0.6530 | 0.1978 / 0.1969 / 0.2833 | | |

The England improvement from ten earlier EFL Cup ties was small and its paired interval spans zero. Spain's identical forecasts in both arms follow from having no eligible earlier cup matches; they do not measure the value of cup results. All 11 Spanish targets were hosted by the nominal second-tier club. Cup entries, home draws and team selection make this a test of predictions on those matches, rather than a representative comparison across whole rosters. No known-relocation sensitivity run could remove a match, since the venue check found no documented relocation among the frozen targets.

**Verification.** Fitting used SciPy 1.18.1 and NumPy 2.5.5 after the pre-registration commit (`3e27b3e`). The replay checked that the held-out targets were identical across arms and that removing the targets from the input entirely left every domestic prediction unchanged. Spain's cup predictions matched exactly. Every daily batch conserved the Elo points of the clubs that played. The diagnostic used 27 of 27 frozen cup targets and met the domestic-loss check in both countries.

**Date correction, 25 December 2026.** The pinned JSON export dates 143 English fixtures from July 2020 as July 2019: 66 in the Premier League and 77 in the Championship. The replay above therefore processed them before the 2019/20 season began. The pinned England country text has the right dates. A rebuild from the written protocol reproduces the published England point estimates with the pinned dates, then gives these values with the years corrected:

| England | As published | Dates corrected |
| --- | ---: | ---: |
| K, home advantage | 20, 50 | 25, 50 |
| Ordered logit β, t | 2.273, 0.551 | 2.160, 0.553 |
| Tier gap, equal starts / +200 tier 1 start | 227.4 / 256.2 | 249.9 / 275.6 |
| Residual difference | 28.8 | **25.7** |
| Held-out log loss, Arm A / Arm B | 0.8058 / 0.8007 | 0.7960 / 0.7908 |
| Arm A / Arm B bias | +0.080 / +0.076 | +0.072 / +0.067 |

**The verdict stands.** England still exceeds the 25-point limit, now narrowly, and Spain fails independently on both its residual difference and its bias. The Spanish inputs have no misdated fixtures. The tables above keep the original values; use the corrected column for England.

**Decision after Stage 1.** Close Stage 2 as a route to changing the continuity policy. Keep the 2025/26 cross-tier cup matches as an untouched modeling holdout for the next method comparison. A future continuity test requires a new pre-registration and different evidence or a different model. Compare plain Elo with a model that estimates explicit league or tier effects from direct matches. Test each candidate under shifted starting ratings and verify that the first published season has enough prehistory to limit starting-value effects. The Stage 1 residuals show why that check matters; they do not establish a fixed warm-up length.

## League effects versus Elo: pre-registration, 14 December 2026

**Question.** With the same audited inputs, including direct matches between divisions, does a model with explicit division strengths predict held-out matches between divisions at least as well as plain Elo while depending less on its starting assumptions? This compares two candidates on one European panel. It does not select a production estimator, set publication thresholds, or produce league positions.

### Panel, window, and inputs

- **Divisions.** The nine audited divisions: Premier League, Championship, La Liga, Segunda, Bundesliga, Serie A, Ligue 1, Primeira Liga, and Eredivisie. Primera Federación stays out: its 2025/26 cup matches against the top two tiers remain reserved and unfitted for a later tier-3 test.
- **Window.** Both models start on 1 July 2024 and use 2024/25 and 2025/26 only. Five of the nine divisions have two audited seasons, so the panel uses the same window for all nine. The earlier English and Spanish seasons are not used, so no division has more prehistory than another.
- **Domestic inputs.** Regular-season matches in all nine divisions for both seasons, using the pinned sources and fixes recorded in [PILOT.md](PILOT.md) and the Stage 1 manifest above. Exclude play-offs, awards, and matches not played to completion in one sitting. This excludes Montpellier versus Saint-Étienne and Nantes versus Toulouse, both ended early, and NAC Breda versus Heerenveen, which finished the next day. Exclude [Union Berlin versus Bochum](https://www.bundesliga.com/en/bundesliga/news/dfb-rules-in-favour-of-bochum-win-union-berlin-lighter-hit-player-appeal-30346): the teams played out the final minutes without attacking and the result was later awarded.
- **Cup inputs.** The 37 verified 2024/25 tier 1 versus tier 2 cup matches in the Stage 1 manifest (10 EFL Cup, 16 FA Cup, 11 Copa del Rey). No other cup match is an input.
- **UEFA inputs.** From the local Batch 2 ledger: the 153 matches in 2024/25 between clubs from two different pilot leagues, plus the 15 matches between clubs from the same pilot league in either season. Matches between pilot leagues in 2025/26 are targets, never inputs.
- **Clubs outside the panel.** The primary run excludes every match against a club outside the nine divisions. One sensitivity run, described below, adds them.
- **Rows that stay local.** The Batch 2 ledger includes CC BY-SA 4.0 adapted rows, and target set C is built from offline verification sources. Both are used offline only. Any club-name alias drawn from those rows, where reuse rights are unresolved, also stays local. This document reports aggregate diagnostics, matching rules, counts, and file hashes, never those rows.

### Targets, frozen before any fit

- **Target set U.** The 161 matches in 2025/26 between clubs from two different pilot top flights, including qualifiers. In that set, 158 rows have nominal home venues and three are UEFA finals at neutral grounds.
- **Target set C.** All 2025/26 tier 1 versus tier 2 cup matches in England and Spain: the FA Cup proper, the EFL Cup, and Copa del Rey matches between La Liga and Segunda. The Batch 1 counts were 17, 8, and 15, for 40 in total. The list is a normalized join of RSSSF and Wikipedia records, which are offline verification sources under [Inputs and reuse](PILOT.md#inputs-and-reuse), so its rows stay local like the UEFA rows.
- **Outcome.** Every target is scored as a 90-minute win, draw, or loss for the home side.
  - A one-leg tie that went to extra time or kicks counts as a draw at 90 minutes. This includes EFL Cup rounds that go straight to kicks.
  - A second leg that went to extra time needs its own verified 90-minute score. Check the ledger's separately recorded regulation score for any such leg before including it.
  - A target whose outcome cannot be established under these rules is excluded, with a reason.
- **Venue.** Finals, and rows flagged as relocated or neutral, get no home advantage. Every other target uses the nominal home side "by format".
- **Targets never update either model.** Both models make each forecast without any target result, in either target set.

### Models

**Elo baseline (E).** Use the Stage 1 Elo formula, with every club in the nine divisions in one pool.
- Every club starts at 1,500 on 1 July 2024.
- A club entering a division in 2025/26 from outside the nine takes the mean end-of-season rating of the clubs that left that division for outside the nine. Clubs moving between tracked divisions keep their ratings.
- `K = 20`. Home advantage is 60 Elo points for every match with a nominal home side and 0 at a neutral ground. Both are fixed in advance; nothing is tuned.
- Convert rating differences to probabilities with the Stage 1 symmetric ordered logit:
  - Fit one domestic `β, t` pair per country.
  - Fit one pooled pair for UEFA and cup matches.
  - Fit them on Monday-snapshot forecasts (see the shared schedule) of input matches dated 1 January to 30 June 2025, then freeze them before 2025/26.

**League-effect model (L).** A draw-aware pairwise model with a strength for each club in each season and an explicit strength for each division, fitted by penalized maximum likelihood (a posterior mode).
- For a match between home club `a` and away club `b` in season `y`:
  - `η = s(a,y) − s(b,y) + h(g)`, where `h(g)` is zero at a neutral ground.
  - `P(home) = logistic(η − t(k))`, `P(away) = logistic(−η − t(k))`, and `P(draw) = 1 − P(home) − P(away)`.
- Home-advantage groups `g`:
  - domestic league matches, one per country;
  - UEFA matches, one shared group.
  - Cup matches use their country's domestic league home advantage, not a separate group. Spain's eleven 2024/25 cup inputs were all hosted by the second-tier club, so a free cup home advantage would absorb the tier gap the cups are meant to measure.
- Draw groups `k`: domestic league matches, one per country; and one shared group for UEFA and cup matches.
- `h` is unpenalized. `t` is positive and unpenalized.
- **Minimum data per group.** Every home-advantage and draw group must have at least 30 input matches at every fit date in every run, including bridge removals. The input manifest confirms this for the primary run. If a removal run leaves a group below 30, fix that group's parameter at its value from the primary fit at the same date, and record it.
- Gaussian penalties, in logit units. They are fixed in advance and not tuned.
  - **Club within division:** `s(c,y)` around `D(d,y)`, where `d` is the club's division in season `y`. Standard deviation `τ = 0.60`.
  - **Club between seasons:** for a club present in both seasons, wherever it plays, `s(c,2025)` around `s(c,2024)`, standard deviation `σ = 0.35`. This is the continuity link. It informs the estimate but is never the only link to a division: every top flight has direct UEFA matches with the other six, and each second tier has direct cup matches with its own top flight.
  - **Division prior:** `D(d,2024)` around `m(d)`, standard deviation `τ_D = 1.50`. The prior is deliberately weak, and `m(d) = 0` in the primary run.
  - **Division between seasons:** `D(d,2025)` around `D(d,2024)`, standard deviation `σ_D = 0.15`.
  - **Entrants:** a club entering a division in 2025/26 from outside the nine has prior mean `D(d,2025)` plus `ē(d)`, the mean 2024/25 deviation `s(c,2024) − D(d,2024)` of the clubs that left division `d` for outside the nine. `ē(d)` is a function of the fitted parameters, not a fixed number. If a division has entrants but no such leavers, `ē(d) = 0`.
  - **Which rule applies.** The two rules never both apply to one club. A club with a 2024/25 parameter, meaning it played in one of the nine divisions in 2024/25, uses the continuity penalty plus the penalty around its 2025/26 division's `D`, with no entrant offset. This includes clubs promoted or relegated between tracked divisions. Only a club without a 2024/25 parameter uses the entrant rule. Elo follows the same split: tracked clubs keep their ratings, and only clubs from outside the nine take the leavers' mean, or the division's mean if there were no such leavers.
- Optimizer: L-BFGS-B. Report any fit that does not converge, and check the implementation before interpreting results.

**What the division strengths rest on.** In this model `D` is informed by more than matches between divisions. The penalty around `D` ties each division's strength to its clubs; continuity ties 2025/26 clubs to their 2024/25 strengths; and `D(d,2025)` is tied to `D(d,2024)`. With no matches between divisions, those penalties and the prior `m(d)` would decide `D`. The panel has direct bridges by design (UEFA between every pair of top flights, and cups between each second tier and its top flight), so the experiment cannot show that `D` is estimated from matches between divisions alone. It measures how sensitive `D` is to two specified perturbations: a 200-point shift in one division's starting assumption, and the removal of named bridges.

**Shared schedule.** All dates are the match dates recorded in the sources, grouped into ISO weeks (Monday to Sunday).
- **Elo state.** Elo updates daily: every match on a date is forecast from the ratings at the start of that date, then all of that date's updates are applied together, as in Stage 1. Targets are forecast but never applied.
- **Elo forecasts.** Every Elo forecast that is scored or used for calibration comes from the rating snapshot at the start of the Monday of the match's week. That snapshot includes all daily updates through the previous Sunday. This applies to the 2025 calibration window as well as to 2025/26, so calibration and evaluation use the same forecast lag.
- **League-effect fits.** Fit the model once per ISO week, covering all 2025/26 domestic regular-season matches and both target sets. Each fit uses all non-target inputs dated before that Monday, from 1 July 2024 on, including parameters for 2025/26 rosters. Every match in the week is forecast from that fit. The model makes no forecasts in 2024/25 and needs no calibration window.
- **Domestic check window.** Score all 2025/26 domestic regular-season inputs.

**The 1 July 2025 checkpoint.** This is the state after every input dated up to 30 June 2025, with 2025/26 rosters applied and before any 2025/26 match.
- **Elo:** the mean rating of each division's 2025/26 roster after the entrant rule.
- **League-effect model:** `D(d,2025)` from a fit on inputs dated before 1 July 2025 that includes the 2025/26 roster parameters.
- **Relative strength** for both is that value minus the mean of the other eight divisions.

**Common unit.** For comparisons across models, convert logit units at 1 logit to `400 / ln 10`, about 173.7 Elo points. This is a reporting convention only. A division's relative strength is its mean club rating (Elo) or `D` (league-effect model), minus the mean of the other eight divisions.

### Measures

1. **Accuracy on U and C.** Report home/draw/away log loss, Brier score, and ranked probability score, each with a base-rate reference as in Stage 1. Report the paired mean difference in log loss, league-effect model minus Elo, with a 90% interval:
   - 10,000 match-level bootstrap draws with seed `20261215`;
   - for U only, also a cluster bootstrap that resamples league pairs with eligible targets (21 before exclusions).
2. **Bias.**
   - On C: the tier 1 club's observed minus expected points share (using 1, 0.5, and 0 for win, draw, and loss), for each model. Use the same match-level draws for the 90% bias interval.
   - On U: for each of the seven top flights, the same quantity across its matches. These seven are descriptive flags, not tests.
3. **Starting sensitivity.**
   - For each of the nine divisions in turn, rerun both models with that division shifted up by 200 Elo-equivalent at the start. In Elo, its clubs start at 1,700. In the league-effect model, `m(d)` becomes `200 / 173.7`.
   - Report how much of the shift remains in that division's relative strength, versus the primary run, on 1 July 2025 and on the date of the last U target.
   - The threshold is 25 Elo-equivalent on 1 July 2025.
4. **Bridge removal.** This measures sensitivity to bridges, so each run drops only bridge fixtures, meaning matches between clubs from two different tracked divisions. Domestic results, roster membership, continuity, entrant rules, and same-league UEFA matches are never removed. There are twelve runs per model, each against the primary inputs:
   - **Bridge club, one run per top flight.** Rank the division's clubs by their 2024/25 UEFA matches against clubs from the other six pilot top flights. Drop all such matches involving the top-ranked club. If clubs tie for the top count, drop the bridge fixtures of every tied club in the same run. The club stays in its division with its full domestic schedule.
   - **Bridge club, one run each for the Championship and Segunda.** Rank by the club's appearances among the 37 cross-tier cup inputs, and drop that club's cup inputs, with the same tie rule. If a tie would drop every cup input for that second tier, run it anyway and label the run "all cup bridges removed".
   - **Competition, three runs.** Drop every 2024/25 Champions League match, then every Europa League match, then every Conference League match, between clubs from two different pilot top flights.

   The input manifest names the club or clubs removed in each run, with their fixture counts.

   For each run:
   - **Elo** is replayed from 1 July 2024 without the dropped fixtures.
   - **The league-effect model** is fitted once, at the 1 July 2025 checkpoint.
    - **Probability settings.** Elo's ordered logit `β, t` stay frozen at the primary run's values because this measure reads strengths. The league-effect model's home-advantage and draw parameters are refitted with everything else, subject to the minimum-data rule above.

   Report how far every division's relative strength moves at the checkpoint, against the primary run. A move above 50 Elo-equivalent marks that division as bridge-sensitive. This is a diagnostic for later thresholds and does not change the verdict.
5. **Domestic check.** Report 2025/26 domestic log loss under the shared schedule. If the two models differ by more than 0.02, or any fit failed to converge, check the implementation before reading the target results.

### Sensitivity runs

- **Elo with `K = 40`.** Its own calibration on the same dates; all measures except bridge removal. This answers whether Elo only needs faster updates.
- **Clubs outside the panel.** Add every match against a club outside the nine, in both seasons, as an input. The 2025/26 matches against outside clubs are not targets, so they add cross-league evidence during the evaluation season.
  - In the league-effect model, each outside club has its own season strength around a single shared outside mean, with standard deviation 1.0 and the mean estimated. No association is treated as a division.
  - In Elo, outside clubs start at 1,500.
  - Report the change in U accuracy and in each division's relative strength. This measures what indirect links through shared outside opponents add.
- **Venue.** Rescore U and C without the targets that have no home advantage or a flagged venue. This needs no refit.

### Decision rules

**Gates, defined once.**
- **Implementation:** every fit converged, and 2025/26 domestic log loss differs between the models by at most 0.02.
- **Starting test:** a model passes if no division keeps more than 25 Elo-equivalent of the 200-point shift on 1 July 2025.
- **U margin:** the upper end of the 90% interval for the league-effect model's log loss minus Elo's on U is at most +0.01, under both bootstraps.
- **C margin:** the same upper end on C is at most +0.03.
- **C bias:** the league-effect model fails if its tier 1 bias on C has an absolute value of at least 0.10 and a 90% interval that excludes zero. Otherwise it passes.
- **C deferred:** more than 20% of C targets are excluded. The C margin and C bias are then untested, neither passed nor failed.

**Verdicts.** Apply these in order. The first that matches is the verdict.

1. **Not interpretable yet** if the implementation gate fails. Fix and rerun; this is not a verdict on either model.
2. **Deferred** if more than 10% of U is excluded or club identities across sources are unresolved.
3. **Identification unresolved** if the league-effect model fails the starting test, whatever its accuracy. The next step is more history, not a method choice.
4. **Elo stays the baseline** if the league-effect model fails the U margin, or C is tested and it fails the C margin.
5. **Advances for top flights; tier gap failed** if C is tested, the league-effect model passes the C margin, and it fails C bias. It becomes the lead candidate for comparing top flights. Its second-tier strengths are not usable for placement until a new pre-registered test of tier gaps passes.
6. **Advances for top flights; tier gap untested** if C is deferred. The consequence is the same as verdict 5, and the reason is recorded as untested rather than failed.
7. **Advances** if C is tested and the league-effect model passes the C margin and C bias. It becomes the lead candidate for both top flights and second tiers.

Report Elo's starting test result whatever the verdict. If Elo also passes, record that the league-effect model's case rests on accuracy and interpretability rather than on sensitivity to starting values.

### What a result can and cannot establish

**What an advance establishes.** Every claim is limited to this panel, these inputs, and the fixed settings above.
- **Starting values:** shifting one division at a time by 200 Elo-equivalent left at most 25 in that division's relative strength after one season of inputs. That is sensitivity to one finite, specified perturbation. It is not invariance to every start or prior, and it does not show the strengths come from matches between divisions alone (see "What the division strengths rest on").
- **Top flights (any advance):** on the eligible U targets, the league-effect model's 90-minute forecasts were within the 0.01 margin of Elo's log loss. That is non-inferiority within a margin, not superiority.
- **Second tiers (verdict 7 only):** on the C targets, its forecasts were within the 0.03 margin of Elo's, with no material tier 1 bias. Verdicts 5 and 6 establish nothing about tier gaps.

**It cannot establish:**
- **Any position, rank range, or publication state.** No positions, ranges, or states are produced.
- **Whole-roster validity.** UEFA and cup targets involve qualifiers and cup entrants, mostly from the upper parts of their leagues. The model carries a division's strength to its lower clubs through domestic results, and this experiment does not test that step.
- **Sparser regions.** Every pair of the seven top flights met directly in both seasons. Batches 3 and 4 will have far fewer links.
- **Settings or a warm-up length.** The penalties and `K` are fixed, not tuned or validated. A passed identification test on this panel says nothing about the warm-up a sparser region needs.
- **Venue precision.** Venues are provisional except where flagged, so venue precision is limited to the sensitivity run.

### Milestone before fitting

The [frozen input manifest](EXPERIMENT-INPUTS.md) records the source counts, season rosters, exceptions, and local file hashes.

**"Method comparison: inputs frozen."** Commit the following before any fit:
1. **Division membership.** The roster of each of the nine divisions for both seasons, with every entrant and leaver between 2024/25 and 2025/26. The tracked moves between divisions are recorded by name.
2. **Identity map.** One identity per club across domestic files, the cup files, and the UEFA ledger. Commit the matching rules and counts. Aliases from CC0 sources may be listed. Aliases taken from rows with unresolved reuse rights stay in a local file, represented here by its SHA-256 and alias counts. Unresolved identities are listed by count and source.
3. **Target set C.** Counts by competition, round, outcome basis, and venue basis, plus the SHA-256 of the local frozen target file. The full rows stay local. Each exclusion is listed with its reason and a link to the organizer or public record that shows it.
4. **Target set U.** Counts by league pair, venue basis, and outcome basis, plus the SHA-256 of the local frozen target file. The rows themselves stay local.
5. **Input counts** by division, season, and source, with every exclusion and its reason, and the minimum count in each home-advantage and draw group at every fit date of the primary run.

After that commit, the parent runs the primary, sensitivity, starting-shift, and bridge-removal runs and records a result section here, labelled as an internal diagnostic.

**After the result:**
- **Verdicts 5 to 7:** run the Batch 3 inventory and test the same model on Leagues Cup and CONMEBOL links. Verdicts 5 and 6 also queue a pre-registered tier-gap test using more cup seasons and Primera Federación.
- **Verdict 3:** audit 2023/24 domestic and UEFA results for the five newer divisions before Batch 3.
- **Verdict 4:** record why, and carry both candidates into Batch 3.
- **Verdict 2:** resolve the exclusions or identities and rerun without changing any rule above.

### League-effects comparison results, 14 December 2026

**Verdict: Elo stays the baseline (verdict 4).** The league-effect model passed the starting test in all nine divisions and had lower mean log loss on both holdouts. The upper ends of the paired 90% intervals exceeded the pre-registered margins: **+0.015 and +0.022** on UEFA matches against a +0.01 limit, and **+0.060** on cups against a +0.03 limit. The cup bias gate passed. Carry both candidates into Batch 3. This verdict concerns a forecast comparison on these matches; neither candidate is ready for league placement.

#### Held-out and domestic forecasts

Entries show **Elo / league effects / base rate**. The base rate uses 2024/25 domestic frequencies pooled across countries for U and by country for C and domestic matches. Neutral references split the win and loss frequency equally. Log-loss differences are league effects minus Elo, with paired 90% intervals. The match bootstrap preserves the two country counts in C.

| Set | Matches | Log loss | Brier score | Ranked probability score | Log-loss difference | Match interval | League-pair interval |
| --- | ---: | --- | --- | --- | ---: | --- | --- |
| U: UEFA | 161 | 0.9746 / 0.9465 / 1.0213 | 0.5855 / 0.5613 / 0.6140 | 0.2293 / 0.2161 / 0.2374 | -0.0281 | -0.0700 to +0.0154 | -0.0744 to +0.0219 |
| C: domestic cups | 40 | 1.0222 / 0.9587 / 1.1158 | 0.6031 / 0.5647 / 0.6802 | 0.2123 / 0.1957 / 0.2519 | -0.0635 | -0.1757 to +0.0598 | |
| Domestic check | 3,373 | 1.0279 / 1.0157 / 1.0743 | 0.6153 / 0.6080 / 0.6499 | 0.2125 / 0.2090 / 0.2294 | -0.0122 | | |

The domestic difference is below the 0.02 implementation threshold. In C, observed minus expected tier 1 points share was **+0.137** for Elo (+0.035 to +0.235) and **-0.058** for the league-effect model (-0.160 to +0.041). On U, per-league bias flags are descriptive because the same matches feed two leagues' summaries:

| League | U matches | Elo bias | League-effect bias |
| --- | ---: | ---: | ---: |
| Premier League | 70 | +0.175 | +0.039 |
| La Liga | 56 | -0.046 | -0.024 |
| Bundesliga | 51 | +0.054 | +0.153 |
| Serie A | 37 | -0.083 | -0.130 |
| Ligue 1 | 48 | -0.050 | -0.082 |
| Primeira Liga | 34 | +0.015 | +0.136 |
| Eredivisie | 26 | -0.288 | -0.194 |

#### Starting assumptions and bridge removals

Each cell shows the residual in the shifted division's relative strength in Elo-equivalent points **on 1 July 2025 / at the Monday snapshot for the last U target**. The start test threshold is 25 at the July checkpoint. The Elo residuals stay fixed after the checkpoint because the 2025/26 primary run takes updates only from matches within each division, including the same-division UEFA matches. With fixed rosters, those Elo transfers preserve the division means.

| Division shifted by +200 | Elo, K 20 | League effects | Elo, K 40 |
| --- | ---: | ---: | ---: |
| Premier League | 149.3 / 149.3 | 5.4 / 5.3 | 135.6 / 135.6 |
| Championship | 166.8 / 166.8 | 9.8 / 7.8 | 162.7 / 162.7 |
| La Liga | 152.3 / 152.3 | 5.9 / 5.8 | 140.6 / 140.6 |
| Segunda | 167.4 / 167.4 | 11.1 / 8.8 | 165.8 / 165.8 |
| Bundesliga | 186.9 / 186.9 | 8.8 / 8.7 | 175.5 / 175.5 |
| Serie A | 185.2 / 185.2 | 6.3 / 6.2 | 172.6 / 172.6 |
| Ligue 1 | 188.0 / 188.0 | 8.6 / 8.4 | 178.1 / 178.1 |
| Primeira Liga | 191.8 / 191.8 | 11.2 / 11.1 | 185.1 / 185.1 |
| Eredivisie | 190.7 / 190.7 | 11.2 / 11.1 | 182.9 / 182.9 |

The league-effect model's estimates were more sensitive to removing observed links. Dropping the 20 ties involving the two Eredivisie bridge clubs moved its effect by **-105.5** relative to the other divisions. Removing the Champions League moved six divisions beyond 50 points in absolute terms. Removing the Europa League moved the Eredivisie by **+63.5**. Elo moved at most **4.1** in any bridge removal and retained most of the imposed starting shift, so its small movements do not show strong anchoring.

Each cell below is the signed change at the July checkpoint, **Elo / league effects** in Elo-equivalent points. `PL`, `CH`, `LL`, `SE`, `BL`, `SA`, `L1`, `PT`, and `NL` correspond to the division order in the start table. The removal inputs are in the [frozen manifest](EXPERIMENT-INPUTS.md#bridge-exclusions-for-sensitivity-runs).

| Bridge removed | PL | CH | LL | SE | BL | SA | L1 | PT | NL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Premier League club | -1.9 / -8.4 | -0.2 / -8.3 | +1.4 / +15.5 | 0.0 / +15.0 | 0.0 / -2.2 | -0.3 / -5.2 | -0.3 / -10.5 | +0.8 / +7.9 | +0.4 / -3.8 |
| Championship clubs | 0.0 / +1.6 | 0.0 / -19.0 | 0.0 / +2.6 | 0.0 / +2.4 | 0.0 / +2.4 | 0.0 / +2.6 | 0.0 / +2.7 | 0.0 / +2.2 | 0.0 / +2.4 |
| La Liga club | 0.0 / -1.2 | 0.0 / -0.6 | -1.8 / -20.5 | -0.1 / -19.4 | +0.5 / +10.6 | -0.1 / +0.7 | -0.1 / -2.4 | +1.8 / +31.7 | 0.0 / +1.1 |
| Segunda clubs | 0.0 / +0.3 | 0.0 / -0.1 | -0.2 / +0.4 | +0.2 / +1.8 | 0.0 / -0.9 | 0.0 / 0.0 | 0.0 / -0.3 | 0.0 / -0.6 | 0.0 / -0.5 |
| Bundesliga club | 0.0 / -0.1 | 0.0 / 0.0 | -0.4 / -2.3 | -0.1 / -2.2 | -0.8 / -20.8 | -0.4 / -3.2 | +0.8 / +12.8 | +0.9 / +15.5 | 0.0 / +0.3 |
| Serie A club | +0.4 / +6.4 | 0.0 / +7.2 | 0.0 / -2.3 | 0.0 / -1.8 | +0.4 / -5.0 | -1.7 / -13.9 | -0.2 / -3.6 | 0.0 / -3.0 | +1.0 / +15.9 |
| Ligue 1 club | +0.7 / +19.9 | 0.0 / +18.1 | -0.3 / -7.3 | 0.0 / -7.6 | +0.1 / -5.1 | +0.5 / +7.1 | -1.0 / -15.4 | 0.0 / -2.2 | -0.1 / -7.6 |
| Primeira Liga club | 0.0 / +3.7 | 0.0 / +3.1 | -1.1 / -8.0 | 0.0 / -7.8 | -0.6 / -5.4 | +0.3 / +6.5 | +1.1 / +22.9 | +0.9 / -4.8 | -0.6 / -10.1 |
| Eredivisie clubs | +0.2 / +19.9 | 0.0 / +19.7 | +0.7 / +19.4 | +0.1 / +19.1 | -0.2 / +3.7 | -0.7 / +6.7 | -1.2 / -1.6 | +0.5 / +18.8 | +0.5 / -105.5 |
| Champions League | -3.4 / +58.2 | -0.4 / +53.4 | -0.2 / +26.7 | 0.0 / +24.7 | +2.6 / -57.7 | -0.4 / +56.0 | -1.4 / -99.6 | +2.6 / +41.5 | +0.5 / -103.4 |
| Europa League | -4.1 / -34.3 | -0.2 / -30.1 | +1.0 / -6.2 | -0.1 / -4.6 | +1.9 / +12.9 | -3.6 / -23.0 | +0.3 / +22.6 | +0.6 / -0.8 | +4.1 / +63.5 |
| Conference League | -1.0 / -7.8 | -0.1 / -7.1 | +0.1 / +3.3 | 0.0 / +3.5 | +0.6 / +5.0 | -0.2 / +3.9 | 0.0 / -0.2 | +0.6 / -1.0 | 0.0 / +0.6 |

#### Sensitivity runs

- **Elo with K 40.** Log loss was 0.9788 on U, 1.0136 on C, and 1.0234 domestically. Its tier 1 cup bias was +0.129 (+0.028 to +0.226). Recalibration and faster updating left all nine divisions above the 25-point starting threshold.
- **Outside opponents.** Adding 486 matches lowered U log loss from 0.9746 to 0.9523 for Elo and from 0.9465 to 0.9141 for the league-effect model. The larger run adds 2025/26 cross-league results before target dates, so this comparison measures the combined effect of the extra evidence and its timing. It does not change the primary verdict.
- **Venue.** The nominal-home-only results keep 158 UEFA and 39 cup targets. The league-effect log-loss differences are -0.0221 on U (-0.0645 to +0.0212, or -0.0675 to +0.0258 by league pair) and -0.0558 on C (-0.1710 to +0.0720). The forecast margins still fail.

Adding outside opponents moved relative strengths by the following amounts in Elo-equivalent points. The late snapshot is 25 May 2026, the Monday of the last U target's week.

| Division | Elo, July / late | League effects, July / late |
| --- | ---: | ---: |
| Premier League | +6.2 / +9.8 | +23.8 / +11.4 |
| Championship | -4.4 / -6.1 | +22.9 / +11.9 |
| La Liga | +2.2 / +3.0 | -0.6 / +2.9 |
| Segunda | -4.5 / -6.2 | -1.0 / +2.8 |
| Bundesliga | +5.3 / +6.7 | +39.1 / +52.2 |
| Serie A | -1.0 / +0.9 | -42.1 / -37.1 |
| Ligue 1 | -2.9 / -2.2 | -39.6 / -46.3 |
| Primeira Liga | +0.9 / -0.1 | +14.1 / +30.4 |
| Eredivisie | -1.8 / -5.8 | -16.5 / -28.2 |

**Verification.** Fitting used SciPy 1.18.1 and NumPy 2.5.5 after the input-freeze commit (`8b50d49`). All fits converged, the analytic gradient matched a finite-difference check, and all daily Elo updates conserved points. Replacing all 201 target outcomes and replaying both models left every target forecast identical. The match-level inputs and implementation used for this offline diagnostic stay local.

#### Input correction check, 25 December 2026

The frozen `primary-inputs.csv` has [four errors in its 2025/26 domestic rows](EXPERIMENT-INPUTS.md#input-corrections-25-december-2026): two wrong Portuguese outcomes, one Segunda match that should have been excluded, and one wrong Segunda date. Rerunning the frozen code on the original file reproduced every stored value exactly. Rerunning it with all four corrected, leaving 6,949 inputs, changed the following:

| Quantity | Frozen inputs | Corrected inputs |
| --- | ---: | ---: |
| U log-loss difference, match interval | -0.02809 (-0.07001 to +0.01541) | -0.02809 (-0.07000 to +0.01542) |
| U league-pair interval, upper end | +0.02187 | +0.02188 |
| C log-loss difference, match interval | -0.06353 (-0.17575 to +0.05981) | -0.06353 (-0.17575 to +0.05981) |
| Domestic matches | 3,373 | 3,372 |
| Domestic log loss, Elo / league effects | 1.02788 / 1.01571 | 1.02773 / 1.01552 |

**Verdict 4 is unchanged.** The bridge-removal results did not move, because they are fitted before the first 2025/26 match. The largest change anywhere in the diagnostics was 0.11 Elo points. The tables above keep the frozen values.

## Match context and rotation, 2017/18 feasibility: pre-registration, 14 December 2026

**Question.** In 2017/18 Big Five league matches:
1. Do schedule flags derived from fixtures track measured rotation?
2. Does measured rotation relate to the errors of a results-only forecast?
3. Does a flag term fitted only on earlier matches lower forecast loss?

This is descriptive feasibility for the [match-context direction](METHODOLOGY.md#rotation-selection-and-match-context). It makes no causal claim and no adoption decision. It says nothing about domestic cups, cross-tier or cross-league matches, other leagues, or any season after 2017/18.

Stakes and season phase are outside this test. Certifying stakes needs standings with known timing, and season phase overlaps with the calendar of UEFA rounds. Days to the next UEFA match enters only as the retrospective flag `F_next`.

### Inputs

- **Lineups and 2017/18 results.** The Pappalardo and Massucco match archive described in [DATA.md](DATA.md#lineup-and-match-context-feasibility), archived locally as `wyscout-matches-7770422.zip`. Use the five 2017/18 domestic top flights: 1,826 matches, each with both starting elevens. The archive has no lineup timestamps, cups, or lower tiers.
- **Ratings warm-up.** The 2016/17 regular seasons of the Premier League, La Liga, Bundesliga, Serie A, and Ligue 1, from pinned CC0 OpenFootball files. The 2017/18 domestic scores come from the archive and are cross-checked against the pinned OpenFootball 2017/18 files.
- **UEFA dates.** Every 2017/18 Champions League and Europa League match involving a club from the five leagues, from qualifying rounds to the final. These dates feed the flags only and never update ratings.
   - **Champions League proper:** the pinned OpenFootball `cl.txt`, via its `football.json` export.
  - **Champions League qualifying and all Europa League rounds:** dates from [RSSSF's 2017/18 European cups page](https://www.rsssf.org/ec/ec201718.html). The pinned OpenFootball 2017/18 folder has no file for them.
   - **Cross-checks:** reconcile Champions League proper club-days against RSSSF and check entrant lists and selected dates against UEFA records.
  - **Local only.** Only dates are taken from the public source, and they stay in local files.
- **Not available.** Domestic cup dates are not in these sources. Rest is therefore measured since the previous league or UEFA match, which can overstate true rest. This gap is stated, not filled.
- **Identity and agreement.** One identity per club across the sources. If more than 1% of the 1,826 matches have an unresolved identity, or a score disagreement not settled by an organizer record, defer the whole test. Exclude any remaining unresolved matches and count them.
- **Freeze.** Commit counts, matching rules, and file hashes before any fit. Derived rows stay local.

### Features

All day counts are differences between the recorded local match dates. A side is one club in one match.

- **`F_past` (primary flag):** 1 if the side's previous known competitive match (league or UEFA) was 1 to 3 days earlier. It uses only past dates, so it was knowable before kickoff.
- **`F_next` (retrospective flag):** 1 if the side has a UEFA match 1 to 3 days later. A club's next tie can depend on draws and results after the forecast date, so this flag is labelled retrospective. It is reported only alongside past-only results and never decides an outcome.
- **`F_any`:** `F_past` or `F_next`; retrospective for the same reason.
- **UEFA club:** a club with at least one 2017/18 UEFA match, qualifiers included. Used for stratifying.
- **Continuity `C`:** for a side with six earlier 2017/18 league matches, the share of the club's 66 starts in those six matches that belong to players in this starting eleven, as defined in DATA.md. It is measured from the lineups and is never a forecast input.
- **Relative continuity `ΔC`:** `C` minus the club's mean `C` over its eligible 2017/18 appearances. Because that mean uses the whole season, `ΔC` is descriptive only. One starter present in all six earlier matches accounts for 6/66, about 0.091, of `C`.

### Negative control

The negative control asks whether something unrelated to real congestion can produce the same pattern: a type of club, or a time of the season. It moves only UEFA dates, and it uses only appearances that have no real congestion.

- **Control population:** sides of UEFA clubs whose real `F_past` and real `F_next` are both 0. These appearances had no league or UEFA match in the three days before, and no UEFA match in the three days after.
- **`P` (pseudo flag):** within the control population, 1 if one of the club's own UEFA dates, moved seven days later, falls 1 to 3 days before the appearance. `P` is 0 for every appearance outside the control population. League dates are never moved.
- **Q1 control:** the mean `ΔC` when `P = 1` minus when `P = 0`, within the control population.
- **Q3 control:** variant M1 with `P` in place of `F_past`, on the same weekly fitting schedule. It is scored on the same window, using matches where either side has `P = 1`.
- **Readings:**
  - **Informative:** at least 50 control appearances with `P = 1` for Q1, and at least 30 scored matches with `P = 1` for Q3. Below those counts, the control is **not informative**.
  - **Clean:** informative, and its 90% interval includes zero.
  - **Positive:** informative, and its interval excludes zero in the same direction as the real effect.

### Ratings

- Use the Stage 1 Elo formula, with a separate pool for each country. Every 2016/17 club starts at 1,500 on 1 July 2016.
- Clubs promoted for 2017/18 take the mean end-of-season rating of the clubs relegated from their league.
- `K = 20`. `HA = 60`, applied to the nominal home side.
- The gap is `d = R_home − R_away + HA`. That is the Stage 1 home rating difference, and it includes home advantage.
- Ratings update daily as in Stage 1: forecasts use ratings at the start of the date, and all of that date's league matches update afterward.
- Calibrate the Stage 1 symmetric ordered logit separately for each country. Fit it on forecasts made at the start of each date for 2016/17 matches from 1 January 2017 to the season's end, then freeze it.
- **Points share:** 1, 0.5, or 0 for the side. **Expected share:** `P(win) + 0.5 × P(draw)`. **Residual:** observed share minus expected share.

**Implementation checks.** A failure here is a bug: fix it and rerun before reading anything.
- Daily updates conserve points.
- There is no leakage: changing every outcome on or after a date leaves all forecasts for that date unchanged.
- Identity reconciliation and score agreement meet the input rule above.

**Baseline diagnostic.** This is a finding, not a check. Report each country's 2017/18 baseline log loss against its 2016/17 home, draw, and away base rate. Nothing is refitted, tuned, or rerun because of it.
- A country that does not beat its base rate is labelled **weak baseline** in Q2 and Q3.
- If three or more countries are weak, Q2 and Q3 are **inconclusive**, because residuals from an uninformative baseline say little.
- Q1 does not depend on the baseline.

### Questions and measures

Every interval is a 90% percentile interval from 10,000 bootstrap draws with seed `20261216`.

**Q1. Do the flags track rotation?**
- Unit: side appearances with a defined `C`, about 3,064.
- For UEFA clubs and other clubs separately, report the mean `ΔC` when `F_past = 1` minus when `F_past = 0`, with an interval from resampling clubs.
- Repeat with `F_next`. Report results by country, and report the Q1 negative control.
- **Pass:** among UEFA clubs, the `F_past` difference is at most −0.045 (about half of one six-match regular starter), its interval excludes zero, and the negative control is clean.
- **Inconclusive:** the real result meets the pass size and interval, but the control is positive or not informative.

**Q2. Does rotation relate to forecast error?** The two sides of a match share one result, so the model uses one row per match, from the home side's view.
- Unit: matches where at least one side has a defined `ΔC`.
- **Regression:** `residual_home = a + b × (ΔC_home − ΔC_away) + missing-side indicators`, where a side without a defined `ΔC` enters as 0 with its indicator.
- **Interval:** from resampling ISO weeks.
- Report `b`, and `b × 0.091` for one starter.
- Also report, on the same rows and with week resampling, `g` from `residual_home = a + g × (F_past_home − F_past_away)`. No lineups are needed for `g`.
- **Pass:** `b` is positive and its interval excludes zero.

**Q3. Does a flag term fitted on earlier matches lower forecast loss?** Lineups play no part in Q3.
- **Variants.** Every variant uses the same matches, the same daily Elo state, and the same frozen calibration. They differ only in the flag term:
  - **M0:** the baseline, using `d`.
  - **M1 (primary):** `d − δ × (F_home − F_away)`, with `δ` bounded to −150 to +150 Elo.
  - **M2:** `λ × (R_home − R_away) + HA` when either side is flagged, otherwise `d`, with `λ` bounded to 0.5 to 1.5. Only the strength gap is compressed; home advantage is not.
- **Fitting.** Refit `δ` and `λ` each ISO week by maximum likelihood, on 2017/18 matches dated before that Monday.
- **Scoring.** Score every match from 1 November 2017 to the season's end. Earlier matches only feed the fits.
- **Other runs, each changing one thing with everything else fixed:**
  - `F_any` in place of `F_past` (retrospective);
  - a past-only flag set when a UEFA match was played 1 to 3 days earlier, ignoring domestic fixtures for this variant;
  - the Q3 negative control;
  - leaving out each country in turn, for the Q1 and Q2 estimates.
- **Report** the paired mean log-loss difference (variant minus M0) on flagged matches and on all scored matches. Resample ISO weeks for the interval. Unflagged matches are identical by construction.
- **Pass:** for M1 with `F_past`, the upper end of the interval on flagged matches is below zero, and the Q3 negative control is clean.
- **Inconclusive:** the real result meets that bound, but the control is positive or not informative.

### Interpretation

Apply these after the implementation checks pass. **Not passed** covers results that missed the pass rule, inconclusive results, and uncertain results whose intervals span zero. Record which of these applies, with the reason.

| Q1 | Q2 | Q3 | Reading | Next action |
| --- | --- | --- | --- | --- |
| Pass | Pass | Pass | In 2017/18 Big Five league matches, past-only schedule flags track rotation, rotation relates to forecast error, and a flag term helps. | The past-only flag term enters the future module comparison as a candidate. It is still untested in cups, cross-tier, and later seasons. |
| Pass | Pass | Not passed | Flags track rotation and continuity is associated with forecast errors, without a demonstrated forecasting gain. | Record flags as a context field and a stress-test stratum. No forecasting term. The next evidence comes from lineups in the 2026/27 holdout. |
| Pass | Not passed | Any | Flags track rotation, but rotation shows no clear relation to errors in league matches. | No league context term. The cup and cross-tier question stays open and needs direct lineup evidence. |
| Not passed | Any | Pass | A flag effect without measured rotation may be fatigue or scheduling, not selection. | Do not adopt. Rest can be pre-registered as its own module for the 2026/27 comparison. |
| Not passed | Any | Not passed | Schedule flags are not a usable proxy here. | Rotation remains a documented uncertainty in placement sensitivity. Only lineup evidence can address it. |

- **A positive negative control** means club type or calendar position may explain the real pattern. The pattern is not attributed to congestion, and the next test needs a better control rather than a wider sample.
- **No rescue.** Do not extend the window, add leagues, or change features to rescue a result. Any new attempt needs a new pre-registration.
- **Retrospective flags.** If `F_next` or `F_any` passes where `F_past` does not, record that knowing future fixtures may matter. Such a feature can only be used after showing it was knowable at forecast time.
- **Limits.** Every reading is limited to 2017/18 league matches in these five leagues, with domestic cup congestion unmeasured. Nothing here transfers to cups, matches between tiers or leagues, 2026/27, or other regions without its own test.

### Footprint to report

- **Counts:** matches, side appearances with a defined `C`, UEFA clubs, flagged appearances by flag, country, and month, and the size of the control population and of `P = 1` within it.
- **Exclusions,** each with its reason.
- **Calibration and diagnostics:** the calibration and baseline diagnostic for each country.
- **Checks:** the implementation checks and the software versions used.

### Rotation feasibility inputs frozen, 14 December 2026

The five divisions contribute 1,826 warm-up matches in 2016/17 and 1,826 eligible 2017/18 matches (380 per division except Bundesliga at 306). All 2017/18 ordered club pairs, local dates, and scores agree between the [Figshare match archive](https://doi.org/10.6084/m9.figshare.7770422) and pinned [OpenFootball domestic JSON](https://github.com/openfootball/football.json/tree/3b8066e9c5825a84536185b8f11482cee3c7cb97). No matches are excluded. Use the clubs' competition and season as the roster authority. Decode literal Unicode escapes in Wyscout labels, normalize accents and club prefixes, and reconcile short names such as `RC Celta` with `Celta de Vigo`, `Bor. Mönchengladbach` with `Borussia M'gladbach`, and `Lazio Roma` with `Lazio`. Preserve the same identity across seasons. Each league has the same number of clubs entering and leaving: three each in England, Spain, France and Italy, and two in Germany.

The UEFA ledger has 332 club-date records from 258 fixtures involving 33 distinct pilot clubs. It includes 117 Champions League fixtures (eight in qualifying) and 141 Europa League fixtures. Seven clubs entered from each of England, Spain, and Germany and six each from France and Italy. From the group stage onward, the Champions League dates agree between the pinned [OpenFootball export](https://github.com/openfootball/football.json/blob/3b8066e9c5825a84536185b8f11482cee3c7cb97/2017-18/uefa.cl.json) and RSSSF for all 109 matches involving pilot clubs. Organizer checks include the [Champions League play-off dates](https://www.uefa.com/uefachampionsleague/news/023c-0e976472f2d0-4d86ff8892ac-1000--uefa-champions-league-play-off-draw), [Europa League entrant lists](https://www.uefa.com/uefaeuropaleague/news/023c-0e974128b01c-bbfaf37af3b8-1000--who-is-in-this-season-s-uefa-europa-league), and the [Europa League final](https://www.uefa.com/uefaeuropaleague/history/seasons/2018/). The Europa League dates were not each checked against UEFA. The ledger includes no cup outcomes and no match outside the two UEFA competitions.

| Frozen input | SHA-256 |
| --- | --- |
| Figshare match ZIP | `c8f92bb7533e5c127e043cee764c991b5c25b4f5e70a65be931baae0b1765ce9` |
| RSSSF source HTML | `4acebbe1b70092308ee2801b31f4a99581c8ab0675f3687da2532c58a69d730e` |
| OpenFootball Champions League JSON | `e3fe437248d84c71a4b7ff4e09d4e9d41821cc5c26df7f9c8242474970164771` |
| Local warm-up results | `9d5657c9f822e5920d93abbdeb3725e6d008a229d35c9580ebb77aef21c0959f` |
| Local 2017/18 league results and XIs | `93ac33b4639b53bdbdf36560fb78904bf22a20c9e7f7e95fb3f2eb941b870262` |
| Local UEFA club-date ledger | `62b5ec81ee025e4bb7d172f0a0956a5bf92a2e9786820722e340ed2c1959c597` |

### Rotation feasibility results, 14 December 2026

**No rotation adjustment advances.** Starting selections were less familiar after short breaks, but the change missed the pre-registered size threshold among UEFA clubs. Starting-XI continuity did not explain Elo's forecast errors, and the primary rest adjustment did not demonstrate a forecast gain. The secondary compression term improved domestic forecasts in this sample; its gain did not survive restricting the flag to recent UEFA matches. It remains a result to investigate with independent data. The test does not measure injury, suspensions, substitute minutes, or the effect of choosing a different XI.

#### Selection continuity and forecast errors

Q1 uses 3,064 club appearances with six complete prior league XIs. Of 1,028 UEFA-club appearances, 267 were flagged. Recent starters' share was **3.44 percentage points lower** on flagged appearances (90% interval −4.77 to −2.23), short of the 4.5-point threshold. Among other clubs, 180 of 2,036 were flagged; the difference was −2.83 points (−3.95 to −1.64). The retrospective next-UEFA flag yielded +0.52 points (−1.34 to +2.46) across 59 flagged UEFA-club appearances. The negative control was informative: 73 of 714 eligible observations flagged, −1.21 points (−2.97 to +0.59). Leaving countries out one at a time changed the primary UEFA-club point estimate to between −3.92 and −3.18 points.

| League | Past flag: UEFA clubs, flagged / eligible | Continuity difference, percentage points (90% interval) | Past flag: other clubs, flagged / eligible | Continuity difference, percentage points (90% interval) |
| --- | ---: | ---: | ---: | ---: |
| Premier League | 65/224 | −4.31 (−8.43 to −1.11) | 62/416 | −3.38 (−5.66 to −1.27) |
| La Liga | 62/224 | −4.03 (−7.40 to −1.20) | 35/416 | −2.83 (−4.82 to −0.60) |
| Bundesliga | 39/196 | −1.02 (−3.22 to +1.62) | 13/308 | +0.99 (−2.94 to +4.51) |
| Ligue 1 | 57/192 | −3.52 (−4.99 to −2.34) | 35/448 | −2.65 (−4.76 to −0.36) |
| Serie A | 44/192 | −3.77 (−6.64 to −1.45) | 35/448 | −3.77 (−6.58 to −0.73) |

Q2 used 1,533 matches. A one-regular-starter increase in relative continuity corresponded to **−0.11 percentage points** in observed minus expected points share (−1.53 to +1.27), about zero at this precision. The raw coefficient was −0.0116 (−0.1685 to +0.1395); the interval still crossed zero when dropping any one country. A home side flagged for short rest relative to the away side underperformed by an estimated 6.29 percentage points in points share (−9.54 to −2.97) on the same rows. This association does not show whether rest, selection, scheduling, or another difference drove the result.

#### Forward-only forecast comparison

Q3 evaluated 1,318 league matches from 1 November. Differences are candidate minus Elo log loss with paired 90% week-bootstrap intervals. Negative means improvement. Unflagged forecasts were unchanged.

| Run | Flagged matches | Flagged log-loss difference (90% interval) | All matches (90% interval) |
| --- | ---: | ---: | ---: |
| Past, side-specific M1 (primary) | 298 | −0.0059 (−0.0161 to +0.0060) | −0.0013 (−0.0038 to +0.0013) |
| Past, gap compression M2 | 298 | −0.0148 (−0.0291 to −0.0020) | −0.0034 (−0.0067 to −0.0004) |
| Past or next UEFA, M1 (retrospective) | 327 | −0.0053 (−0.0124 to +0.0030) | −0.0013 (−0.0032 to +0.0007) |
| Past or next UEFA, M2 (retrospective) | 327 | −0.0128 (−0.0253 to −0.0011) | −0.0032 (−0.0066 to −0.0002) |
| Past UEFA only, M1 | 110 | +0.0074 (−0.0203 to +0.0326) | +0.0006 (−0.0016 to +0.0030) |
| Past UEFA only, M2 | 110 | +0.0076 (−0.0154 to +0.0309) | +0.0006 (−0.0011 to +0.0029) |
| Negative control, M1 | 48 | +0.0159 (+0.0079 to +0.0248) | +0.0006 (+0.0002 to +0.0011) |

The Q3 control was informative and worsened forecasts. It did not meet the pre-registered definition of a clean control, which requires the interval to contain zero, or of a positive control, which requires an apparent gain. The primary result itself missed the forecast gate. Q1, Q2 and Q3 all **did not pass**. Keep rotation as an uncertainty in placement and collect direct lineup and availability evidence on the scheduled cross-division holdout. This comparison does not select either method for production.

#### Coverage and verification

`Past`, `Next`, `Either`, `UEFA only`, and `Control flag` count club sides, including those without six preceding matches. `Control pool` is the number of UEFA-club appearances without either real flag. Countries are not weighted by club for this fixture-level diagnostic. League publication continues to require equal club weights.

| Slice | Matches | Continuity sides | UEFA clubs | Past | Next | Either | UEFA only | Control pool | Control flag |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 1,826 | 3,064 | 33 | 546 | 80 | 607 | 185 | 835 | 85 |
| England | 380 | 640 | 7 | 133 | 28 | 157 | 31 | 171 | 10 |
| Spain | 380 | 640 | 7 | 125 | 22 | 142 | 45 | 171 | 15 |
| Germany | 306 | 504 | 7 | 79 | 13 | 90 | 35 | 171 | 15 |
| France | 380 | 640 | 6 | 102 | 3 | 103 | 45 | 160 | 24 |
| Italy | 380 | 640 | 6 | 107 | 14 | 115 | 29 | 162 | 21 |
| Aug 2017 | 128 | 0 | 33 | 14 | 5 | 16 | 14 | 69 | 5 |
| Sep 2017 | 201 | 71 | 33 | 90 | 16 | 102 | 24 | 62 | 11 |
| Oct 2017 | 179 | 357 | 33 | 53 | 17 | 68 | 31 | 74 | 15 |
| Nov 2017 | 167 | 334 | 33 | 60 | 8 | 68 | 35 | 57 | 1 |
| Dec 2017 | 234 | 468 | 33 | 107 | 7 | 112 | 18 | 99 | 29 |
| Jan 2018 | 180 | 360 | 33 | 46 | 0 | 46 | 0 | 107 | 0 |
| Feb 2018 | 192 | 384 | 33 | 46 | 7 | 53 | 22 | 88 | 1 |
| Mar 2018 | 170 | 340 | 33 | 38 | 10 | 47 | 17 | 85 | 11 |
| Apr 2018 | 239 | 478 | 33 | 75 | 10 | 78 | 20 | 113 | 8 |
| May 2018 | 136 | 272 | 33 | 17 | 0 | 17 | 4 | 81 | 4 |

| League | Matches in calibration fit | Ordered logit β, t | Elo log loss | Base-rate loss |
| --- | ---: | ---: | ---: | ---: |
| Premier League | 192 | 4.259, 0.576 | 0.9973 | 1.0710 |
| La Liga | 221 | 4.279, 0.560 | 1.0196 | 1.0530 |
| Bundesliga | 162 | 3.060, 0.522 | 1.0290 | 1.0704 |
| Ligue 1 | 192 | 4.037, 0.617 | 0.9936 | 1.0684 |
| Serie A | 202 | 3.573, 0.538 | 0.9322 | 1.0686 |

All country baselines beat the 2016/17 base rates. No matches were excluded from the input pairings; 588 club sides without a six-match lineup history were ineligible for Q1. Daily Elo updates conserved points. Replacing all outcomes from 10 February 2018 onward left every forecast for that date unchanged, including the weekly variants. Fits used NumPy 2.5.5 and SciPy 1.18.1. The local result file SHA-256 is `21a586b9cb67942cae14edae0c82fee697b4b0d8966053c71a77b296666e786d`.

## Post-hoc review, 22 December 2026

**This section was written after the results were known.** It was not pre-registered. The frozen rules, results, and verdict 4 of the [league-effects comparison](#league-effects-comparison-results-14-december-2026) stand as recorded. The review asks whether that test could answer the project's question, and what to do next. It uses the same frozen inputs and fitting code, and publishes no league positions.

**Conclusion.** The comparison tested forecasts, and its margins were too tight for its sample. For placing leagues, its more useful result is the starting test: plain Elo failed it in all nine divisions and the league-effect model passed in all nine. The league-effect model becomes the lead research candidate under the [corrected plan](PLAN.md#path-correction-22-december-2026). This is a design decision, not a new experimental result.

### Could the margins have been met?

These figures assume that the two models are truly equal, that matches are independent, and that the spread of loss differences matches the one observed.

| Set | Matches used | Margin | Chance of passing at that size | Matches for a 50% chance | Matches for an 80% chance |
| --- | ---: | ---: | ---: | ---: | ---: |
| U: UEFA | 161 | 0.01 | 10% | about 2,900 | about 6,700 |
| C: domestic cups | 40 | 0.03 | 11% | about 600 | about 1,400 |

The pilot top flights produced 153 and 161 such UEFA matches in the two audited seasons. Even 1,500 matches, roughly ten seasons at that rate, would support a margin of about 0.021 at an 80% chance of passing. Missing the U margin therefore says little about which model is better.

### How wide are the ranges?

The stored model reports only its best estimate. The review approximated its uncertainty from the curvature of the fit at that estimate. Units are Elo-equivalent points, for the difference between two divisions' whole-roster averages.

| Inputs | Median 90% half-width for a pair | Smallest to largest | Pairs separated at 90%, of 36 |
| --- | ---: | ---: | ---: |
| Primary inputs, 1 July 2025 | 129 | 67 to 150 | 12 |
| Plus 2025/26 matches between divisions, 1 July 2026 | 91 | 51 to 110 | 18 |
| Plus clubs outside the nine divisions | 74 | 51 to 96 | 19 |

More links shorten the ranges substantially, yet about half the pairs still cannot be separated. The ranges treat the model's fixed penalties as known, so the true uncertainty is probably larger.

### Were the bridge-removal shifts a failure?

Removing data should move an estimate. The review compared each shift with the typical shift expected from losing that much evidence, approximated from the change in uncertainty. The Eredivisie moved by -106 against a typical 81. Across the 82 division and removal combinations with a typical shift above 5 points, none exceeded twice its typical size. The movements show that few matches connect these leagues. They do not show that the model is broken. Elo's small movements reflect how little it learns from those links.

### Are any leagues misplaced?

The review scored the 161 UEFA matches from forecasts fixed on 1 July 2025, so these figures differ slightly from the weekly forecasts above. The residual is observed minus expected points share.

| League | Matches | Residual | Standard deviations, match luck only | Standard deviations, including strength uncertainty |
| --- | ---: | ---: | ---: | ---: |
| Bundesliga | 51 | +0.151 | +2.6 | +1.7 |
| Eredivisie | 26 | -0.193 | -2.4 | -1.7 |
| La Liga | 56 | -0.019 | -0.3 | -0.2 |
| Ligue 1 | 48 | -0.074 | -1.2 | -0.8 |
| Premier League | 70 | +0.017 | +0.4 | +0.2 |
| Primeira Liga | 34 | +0.175 | +2.5 | +1.7 |
| Serie A | 37 | -0.142 | -2.1 | -1.6 |

Four leagues look misplaced if the point estimates are taken as exact, and none does once their uncertainty is counted. Each match counts for two leagues, so the rows are not independent. This is the strongest argument in the project's own data for publishing ranges, and one season is not enough to correct individual leagues.

### What carries forward

- Use the league-effect model as the lead and keep plain Elo as a forecasting benchmark.
- Use more seasons and outside opponents before adding context factors.
- Replace the forecast margins with the [release checks](METHODOLOGY.md#release-checks).
- Treat 2024/25 and 2025/26 as development data. The 2026/27 season remains the untouched confirmation.

**Reproduction.** The review scripts stay local with the frozen inputs. SHA-256: `diag.py` `6b83b313e113e6d3b3c569582d1cc23bc1c2d4e2c928fb38da6662e058a94155`, `bias.py` `84ab8eb4cbb6d09eae7842892f8099bb286f6eb0acd344f2b2b6e8ed663ffcdb`, `bridge.py` `8755ac548363757e1efa57c94f17653639123ee22fa55fe6785c6d270d9f3e1c`.

### Follow-up before preregistration

Prospective confirmation now begins at a [future cutoff](METHODOLOGY.md#release-checks). Matches that have already happened cannot contribute to it, even if they have not been scored in this experiment.

An exploratory prototype completed 240 simulations using synthetic outcomes. Across 96 simulations drawn from its priors, nominal 90% intervals for pairwise differences in roster-average ratings covered 87.3% of true gaps. Across 48 simulations with club-specific changes in European performance, coverage was 81.1%. These are exploratory estimates from the earlier prototype. Its promotion rule carries a club's deviation from its former division average into the new division. The revised model requires a fresh simulation check with an explicit transition for promoted and relegated clubs.

## European model preregistration

**Status (26 December 2026):** the registered simulations S0, S2 and S3 [passed](#known-answer-checks) on 25 December. Two clubs were then found split across seasons, so all three were repeated on the corrected network and [passed again](#identity-amendment-26-december-2026). The model was then fitted to real results and [failed a release check](#result-the-release-check-failed-26-december-2026). The rest of this section records the plan as it stood before those fits. An exploratory 30-world run on the older fixture network informed this specification. With a destination-relative transition and a UEFA term for clubs inside and outside the panel, mean coverage of league figures was 90.4% (standard error 1.7 percentage points), versus 83.8% in the earlier pilot with UEFA effects for panel clubs alone. The newer pilot also widened the UEFA prior and used different simulated worlds, so it does not isolate a single change. Segunda covered 24 of 30 times. Neither pilot counts toward the gates below.

### Model and comparison

Use the [five-season freeze](EXPERIMENT-INPUTS.md#expanded-european-development-freeze-22-december-2026), including matches between outside clubs and excluding qualifying in the primary fit (19,381 fixtures after the [input amendment](#s0-input-amendment-25-december-2026); 19,370 before it). Score every response at 90 minutes as a home win, draw, or away win, with equal weight per match. The likelihood is an ordered logit: home and away win probabilities are `logistic(η − t)` and `logistic(−η − t)`, with draw probability the remainder. Here `η` is the difference in club strengths plus home advantage. Use a country home term for domestic league and cup matches and a common home term for UEFA matches. The 2020/21 shift applies only where there is a home effect; both terms are zero at designated and relocated neutral venues. At UEFA matches only, add the difference of the two clubs' persistent European deviations.

| Part | Registered model, in logit units |
| --- | --- |
| Division strength | First year `N(0, 1.5²)`; each later year adds `N(0, σ²)` with `log σ ~ N(log 0.10, 0.6²)`. |
| Continuing club | Mean `D_new,y + ρ(s_old − D_new,y−1)`, variance `τ²(1−ρ²)`. This also applies to tracked movers and references the destination in both seasons. `log τ ~ N(log 0.5, 0.3²)`; `logit ρ ~ N(logit 0.8, 0.6²)`. |
| First season and entrants | First-season clubs have mean `D` and SD `τ`; later entrants without a panel club state in the immediately preceding season have mean `D + e` and SD `τ`, with one shared `e ~ N(0, 0.5²)`. |
| Outside clubs | One mean `N(0, 1.5²)` and `log τ_out ~ N(log 0.7, 0.4²)`. Retention over `g` seasons is `ρ^g`, innovation variance `τ_out²(1−ρ^(2g))`. Return from a season with a panel state begins a new outside spell. |
| UEFA performance | One persistent deviation `N(0, κ²)` for each club observed in UEFA matches, `log κ ~ N(log 0.30, 0.5²)`. Unseen UEFA clubs have zero mean for prospective forecasts, with uncertainty from the same prior. |
| Home and draw terms | Independent `N(0.35, 0.25²)` home terms; positive truncated `N(0.55, 0.15²)` draw thresholds by country, with a single separate threshold for UEFA and cups. The 2020/21 shift is `N(0, 0.2²)`. |

The release figure averages each 2024/25 roster over a common league-balanced pool using the UEFA home term and draw threshold. Club strengths exclude the UEFA deviations in the headline. Report a neutral-venue check, mean club strengths in Elo-equivalent points, and a sensitivity that includes the UEFA deviations. Posterior draws use the same nine rosters when removing match links. Qualification and progression are fixed by the observed schedule. A European performance shift shared by all entrants from a division can look like a change in the strength of the whole roster, even if the model forecasts UEFA matches well.

### Known-answer checks

[Simulation code](model/simulate.py) runs 300 worlds per scenario. The [registered HMC engine](#s0-hmc-amendment-25-december-2026) draws from the exact joint posterior and retains 2,000 posterior draws per world; S0 randomized ranks use 999 draws. Seed root `2026122601` is independent of the earlier runs. The `--smoke` mode uses a different stream and cannot clear a gate. Run S0 first. The earlier exploratory code, outcomes and rankings are not fit inputs.

| Scenario | Truth | Central 90% league-figure gate |
| --- | --- | --- |
| S0 | All parameters and latent states drawn from their priors. | Every division covers 85% to 95%. |
| S2 | Hyperparameters at their prior medians, initial division levels drawn with SD 0.5, and club spread multiplied by a division-specific log-normal factor with log-SD 0.25. Assign the highest first-season deviations to the clubs with most UEFA appearances in the network. No UEFA performance deviations. | Every division covers at least 85%. |
| S3 | Same selection rule and division settings as S2, with common club spread and a persistent UEFA performance deviation of SD 0.30. | Every division covers at least 85%. |

For S0, require uniform randomized ranks for each of the five hyperparameters and the joint match log likelihood (two-sided KS `p > 0.05/6` for each). Across each scenario, at most 5% of the claimed stronger-than pairs may be false. A claim requires at least 95.5% of draws in one direction. Record all fit failures as uncovered and fail above 1%. Also report pairwise headline and roster-average coverage, median Elo-equivalent interval half-width, claim counts, and standard errors clustered by world. Use the fixed run sizes. If S0 fails only the rank check, keep the same model, register a NUTS configuration and new seed before rerunning S0, and proceed to S2 and S3 only after S0 passes. Any failures of the coverage or false-claim gates require a revised registration before fitting real outcomes.

### S0 numerical amendment, registered before the independent rerun

The first S0 attempt used seed root `2026122231` and stopped after 73 of the 300 registered worlds. Four worlds (0, 17, 28, and 61) failed with `Hyperparameter fit did not converge: Desired error not necessarily achieved due to precision loss.` Four failures exceed the fixed gate of at most three in 300, so this attempt has an irrevocable fit-failure-gate breach. The other 227 worlds had no persisted result. Preserve the attempt as-is; do not resume it or reuse any of its rows. Its partial prefix does not establish coverage, false-claim, or rank results.

The error message identifies a numerical convergence symptom but does not prove its cause. Before a fresh gate run, make this solver-only correction to the outer hyperparameter mode fit:

- Keep BFGS, the same objective, zero initial state, `gtol = 0.15`, and `maxiter = 18`.
- Replace SciPy's forward finite difference with a callable centered finite difference using the fixed absolute step `h = 0.025` in each coordinate.
- Accept a fit only when its coordinates, objective, and Jacobian are finite and the Jacobian infinity norm is at most `0.5`. Do not require SciPy's `success` flag in addition to this existing numerical acceptance rule.
- Keep the model, priors, importance proposal, 100 importance nodes, 2,000 posterior draws, 999 rank draws, world count, and all S0 gates unchanged. Record the exact solver configuration in `run.json`.

Before the independent gate run, check the new gradient on synthetic development worlds only. Regenerate S0 worlds 0, 17, 28, and 61, plus control worlds 1, 2, 3, and 4, from the original seed root `2026122231`. Run only each outer mode fit. At both the zero start and its fitted mode, compare the production `h = 0.025` gradient with centered gradients at `h = 0.0125` and `h = 0.00625`. Each reference objective evaluation uses a fresh conditional fit with `start=None`, which initializes state entries to zero except draw-threshold entries at their prior means; it uses no warm start or cache. All eight mode fits must meet the finite-value and `0.5` acceptance rule. At both points, each adjacent gradient comparison must differ by at most `0.05` in infinity norm. At the fitted mode, the `h = 0.00625` gradient must also have infinity norm at most `0.5`. If any check fails, record it and settle a further amendment before starting the gate run. This is a numerical regression screen, not gate evidence.

**Development screen result, 22 December 2026.** All eight preregistered cases passed. The largest adjacent-gradient difference was `0.002326` at the zero start and `0.004667` at the fitted mode; the largest fitted-mode `h = 0.00625` gradient norm was `0.139498`. This result clears only the development screen and does not establish that any formal S0 gate passes.

The amended gate run uses the independent seed root `2026122232` and reruns all 300 S0 worlds from scratch. It does not retry selected worlds from the failed attempt. Run S2 and S3 only if this complete amended S0 run passes every registered gate. These are synthetic runs and do not use real target outcomes; earlier U and C forecast evaluations are documented separately in this file.

As a separate data-boundary guard, the S0 builder loads and verifies only the historical freeze; it does not parse the target roster or schedule. The registered target-manifest hash remains metadata only and is labelled accordingly in `run.json`. The synthetic network remains the same 19,370 main-phase historical fixtures and membership through 2024. This guard does not alter the estimand or any gate.

### S0 NUTS fallback preregistration, 24 December 2026

**Trigger.** The amended BFGS run at `.pilot-local/europe-history/registered-92ef3bd/S0/` completed all 300 worlds with zero fit errors. The reviewer independently recomputed the gates from the stored rows. All nine coverage rates were between 0.85 and 0.95, and the false-claim rate was 19/8,437 (0.2252%). Only rank uniformity failed: `outside_spread` had `p = 0.0000189112` and `log_likelihood` had `p = 0.0000001538`, both below `0.05/6`. The other four rank checks passed. This fallback therefore follows the existing rule at line 670: keep the model and gates, register NUTS and a new seed, and rerun all S0 worlds.

**Target.** Replace both the importance integration and conditional Laplace approximation with NUTS draws from the exact joint posterior of the unchanged model. The target has the five standardized hyperparameters and all 1,404 latent model states in the 19,370-fixture historical network. Keep the ordered-logit likelihood, historical fixture set, hyperpriors, state priors, truncation of positive draw thresholds, simulation truth, league figures, and S0 gates unchanged. Use a non-centered parameterization: standard-normal innovations reconstruct the state vector through the same unit lower-triangular prior equations in `Network.prior`. Represent each positive draw threshold as `t = exp(q)`, with its registered truncated-normal density and the `q` transformation Jacobian. The truncation normalizer is constant. No Laplace evidence, importance weights, BFGS mode, held-out outcome, or target roster enters this fallback.

**Registered sampler configuration.** Use NumPyro NUTS with JAX CUDA 12 and float64. Pin Python 3.13 and the direct environment dependencies in [`requirements-nuts.txt`](requirements-nuts.txt): JAX CUDA 12 0.12.2, NumPyro 0.23.0, NumPy 2.5.5, and SciPy 1.18.1. The available GTX 1650 Ti is a Turing GPU (compute capability 7.5), supported by JAX CUDA 12; the installed NVIDIA driver is 620.85.02. Use four independently initialized chains, run sequentially. Each chain has 1,500 warmup transitions and 3,000 post-warmup transitions. Adapt step size by dual averaging and a diagonal mass matrix during warmup only, with target acceptance probability 0.90 and maximum tree depth 12. Initialize each chain with independent `N(0, 0.1²)` jitter for the five standardized hyperparameters and non-threshold innovations; initialize log thresholds at `log(0.55) + N(0, 0.1²)`. Set `JAX_PLATFORM_NAME=gpu`, `JAX_ENABLE_X64=true`, `OPENBLAS_NUM_THREADS=1`, and `OMP_NUM_THREADS=1`. The runner fails rather than silently falling back to CPU.

Keep every sixth post-warmup draw within each chain, giving 2,000 draws total for league figures and interval coverage. The rank subset takes every second kept draw within each chain, giving 1,000 candidates. Drop the final candidate from chain four to retain the registered 999 draws for randomized ranks. Do not select rank draws by outcome, parameter value, or diagnostic result.

**Sampler diagnostics and failure handling.** A world is a fit failure if any chain is incomplete or nonfinite, any post-warmup transition diverges, or the post-warmup draws miss any of these diagnostics:

- Rank-normalized split `R-hat` must be below 1.01, and bulk and tail effective sample sizes must each be at least 400 for all five hyperparameters, joint match log likelihood, nine headline league figures, 36 headline pair contrasts, nine roster-mean strengths, and 36 roster-mean contrasts.
- The raw-scale effective sample size of each of the six rank quantities on the balanced 1,000-candidate rank subset must be at least 630, before dropping the final candidate. This is an MCMC diagnostic threshold, not proof that the 999 rank draws are independent.

Report tree-depth saturation and energy Bayesian fraction of missing information for every chain. They are diagnostics, not additional pass thresholds. Count every fit failure as uncovered under the existing 1% failure gate. Do not remove a failed chain, replace a world, selectively retry worlds, or tune the sampler after inspecting formal rank results. The six randomized-rank KS tests, coverage bounds, false-claim rule, and all other S0 gates remain unchanged.

In `summary.json`, the `nuts_diagnostics` rollup is explicitly for successful worlds only; `failed_worlds` retains diagnostics available from failed fits. A diagnostic absent from a failed-world record was not available, not zero.

**Synthetic development screen, before the gate run.** First test the exact prior transform, the actual NumPyro model log density, and its automatic gradient against the existing sparse prior and centered finite differences on small synthetic networks. Then run the full registered NUTS configuration on eight fixed full-network S0 synthetic worlds, IDs 0 through 7, using development seed root `2026122234`. Check all chain diagnostics, the rank-subset ESS bound, and per-world runtime. These are development checks only and cannot clear an S0 gate. If any development check fails, make and review another amendment before the formal run.

**Implementation amendment, before rerunning development.** The first development invocation exceeded the 600-second shell limit before completing or writing any world rows. Preserve its metadata and empty output at `.pilot-local/europe-history/registered-nuts-20261224/development/`; do not resume or overwrite that attempt. The state transform now solves the same lower-triangular prior equations by six topological dependency levels, evaluating independent rows in parallel within each level. This changes only evaluation order, not the target, prior, seed streams, sampler settings, diagnostics, or gates. The serial and level-parallel transforms match the sparse-triangular prior solve across all 1,404 full-network states. A Strobe full-network gradient comparison (experiment `exp_f865fc`) measured the warmed target value-and-gradient at 26.2 ms before and 1.04 ms after; this is a runtime measurement only and cannot clear any model gate. Rerun all eight development worlds from the registered seed into a separate output directory.

**First development ESS amendment and result.** The level-parallel screen at `.pilot-local/europe-history/registered-nuts-20261224/development-level-parallel/` completed, but seven worlds failed only the registered rank-subset ESS bound. Their minimum rank ESS values ranged from 799.7 to 861.8, below 900; the eighth world reached 918.7. All eight had zero divergences and zero tree-depth hits, and the R-hat, bulk ESS, and tail ESS gates passed. The reviewed follow-up raised post-warmup transitions from 2,000 to 3,000 per chain and retained every sixth draw instead of every fourth. This kept 2,000 posterior draws for league figures and 1,000 rank candidates, while widening rank-candidate spacing from every eight to every twelve NUTS transitions. The second screen at `.pilot-local/europe-history/registered-nuts-20261224/development-rank-ess/` again had seven worlds fail only rank-subset ESS, with minima from 811.0 to 895.0; the eighth reached 963.3. All other sampler diagnostics passed in all eight worlds. Preserve both attempts. The 12-transition spacing did not reliably improve ESS, so no formal run is authorized.

**Independent ESS reference check, before more sampler changes.** The raw-scale ESS rule passes a balanced `4 × 250 × 6` array to NumPyro. A minimum over six noisy ESS estimates can fail even when all draws are independent. Before another NUTS screen, use [`model/rank_ess_reference.py`](model/rank_ess_reference.py) to run 100,000 independent reference arrays. Each has four chains, 250 draws per chain, and six independent standard-normal quantities. Use NumPyro 0.23.0 `effective_sample_size`, float64 JAX on CPU, and seed `2026122403`. A reference array fails if any ESS is nonfinite or below the threshold. Report the failure count at the registered threshold 900 and its one-sided 95% exact Clopper-Pearson upper bound.

Calibrate the diagnostic threshold without changing the 999-rank procedure: choose the largest integer threshold from 400 through 900 whose one-sided 95% upper bound on the independent-array failure rate is at most 0.005. If no threshold in that range qualifies, stop for methodological review. If the selected threshold is 900, retain it and preregister a new eight-world screen with 6,000 post-warmup transitions per chain and every twelfth draw retained. That preserves 2,000 posterior figure draws and 1,000 rank candidates, now spaced every 24 transitions. If the selected threshold is below 900, preregister that exact threshold and rerun the eight worlds under the current 3,000-transition, every-sixth-draw configuration. In either branch, preserve all other gates and seeds, retain 999 randomized ranks, write and review the amendment before running NUTS, and keep formal S0 blocked until the development screen passes. The reference check is diagnostic calibration only, not a model fit or gate result.

Run and preserve the independent reference check with the pinned environment:

```sh
JAX_PLATFORM_NAME=cpu JAX_ENABLE_X64=true OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  uv run --with-requirements requirements-nuts.txt --python 3.13 \
  python -m model.rank_ess_reference \
  --output .pilot-local/europe-history/registered-nuts-20261224/rank-ess-reference.json
```

**Reference result and calibrated ESS amendment.** The saved no-fit result reports 67,770 failures among 100,000 independent arrays at threshold 900, with a one-sided 95% upper bound of 0.680132. The preregistered rule selected threshold 630: 457 failures and an upper bound of 0.004937, below the 0.005 risk budget. Apply 630 to the rank-subset ESS fit-failure check. Keep the 999-rank protocol, the current 3,000 post-warmup transitions per chain, every-sixth-draw retention, target, warmup, seeds, and every other diagnostic or model gate unchanged. This calibrates only finite-sample variability of the raw ESS estimator under the registered independent-normal reference; it is not evidence that NUTS chains are independent. Rerun all eight fixed development worlds from scratch in `.pilot-local/europe-history/registered-nuts-20261224/development-calibrated-ess/`. Do not start formal S0 unless this screen passes and the same reviewer approves it.

The 0.005 reference-array risk budget is not a 0.005 risk for the complete 300-world gate. If independent world failures occurred at the saved one-sided upper bound of 0.004936698, the exact binomial probability of more than three failures would be about 0.06282. This is an illustrative run-level risk calculation, not an estimate of NUTS failure probability, and it does not change the registered per-world threshold or formal gate.

**Calibrated development result.** All eight fixed worlds completed with zero fit failures. The minimum rank-subset ESS was 756.070, above the calibrated 630 cutoff; maximum split R-hat was 1.002674, minimum bulk ESS 2,033.084, and minimum tail ESS 4,105.392. There were zero divergences and zero maximum-tree-depth hits. The minimum of the six development rank KS p-values was 0.071824, above `0.05/6`. The saved rows and KS values were independently recomputed and matched the summary. This is a development-only sampler check, not evidence for the formal 300-world coverage or rank gates. Its coverage summaries at eight worlds do not clear any formal gate. GPT-6.2 Sol high independently checked `run.json`, all eight rows, and `summary.json`, and authorized formal S0 on 24 December 2026; the review ran no fit.

Command used for the completed calibrated development screen:

```sh
JAX_PLATFORM_NAME=gpu JAX_ENABLE_X64=true OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  uv run --with-requirements requirements-nuts.txt --python 3.13 \
  python -m model.simulate S0 .pilot-local/europe-history/registered-nuts-20261224/development-calibrated-ess --development
```

Historical command for the completed 3,000-transition, every-sixth-draw development screen:

```sh
JAX_PLATFORM_NAME=gpu JAX_ENABLE_X64=true OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  uv run --with-requirements requirements-nuts.txt --python 3.13 \
  python -m model.simulate S0 .pilot-local/europe-history/registered-nuts-20261224/development-rank-ess --development
```

**Formal rerun.** Reserve seed root `2026122233`, distinct from the original `2026122231`, amended BFGS `2026122232`, and development `2026122234` roots. For each world use `SeedSequence([seed_root, scenario_id, world_id, int(smoke)]).spawn(3)` for truth, fit, and randomized-rank streams. Spawn four chain streams in order from the fit stream. Each chain stream spawns separate initialization and NUTS-key streams; initialize with `default_rng` on the first and convert one `uint32` from `generate_state` to `jax.random.PRNGKey` for the second. Record the source commit, whether the working tree is clean, Python version, worker count, and `spawn` process start method in `run.json`. Rerun all 300 S0 worlds from scratch. Preserve prior attempts. S2 and S3 remain blocked unless this complete run passes every S0 gate. These synthetic runs do not use real target outcomes; earlier U and C forecast evaluations are documented separately in this file.

**Infrastructure interruption, 24 December 2026.** The server daemon stopped the formal S0 process after worlds 0 through 6 were saved in `.pilot-local/europe-history/registered-nuts-20261224/S0/`. The seven rows contain no fit errors, but `summary.json` was not produced and no formal gate was evaluated. The process started from commit `f058f51` with a clean working tree. Preserve this partial attempt as-is; it cannot clear a gate or supply rows to a later run. S2 and S3 remain blocked.

**Restart amendment, before another formal fit.** Preserve the interrupted directory above and start all 300 worlds from scratch with the same registered seed root `2026122233` in `.pilot-local/europe-history/registered-nuts-20261224/S0-restart-01/`. Recompute worlds 0 through 299; do not import, reuse, or selectively retry any of the seven saved rows. This is an infrastructure restart, not a sampler or model failure, and it changes no target, seed, sampler setting, or gate. The two attempts remain separate because the observed GPU NUTS diagnostics need not reproduce bit for bit. The same reviewer must approve this operational amendment before the restart.

Repeated development runs with the same seed and sampler settings produced different NUTS diagnostics. JAX random functions are deterministic for a given key, but the full GPU NUTS outputs differed; the source of the observed differences has not been isolated. Preserve each attempt separately and do not combine rows across attempts.

### S0 HMC amendment, 25 December 2026

**Reason.** The restarted NUTS run saved nine worlds at a mean of 1,222 seconds each, which projects to about 102 hours for S0 alone. It was interrupted, and is not being continued because of that cost. No formal gate was evaluated, and only its timing informed this amendment. Preserve `.pilot-local/europe-history/registered-nuts-20261224/S0/` and `S0-restart-01/` as they are. Neither may supply rows to another run. This amendment replaces the NUTS configuration and its restart rule. The model, priors, likelihood, simulation truth, league figures, 999 randomized ranks, and every S0, S2 and S3 gate stay unchanged. One sampler diagnostic changes: the rank-subset ESS cutoff, explained below. The R-hat, bulk ESS and tail ESS limits do not.

**Target check.** An independent rebuild of the registered model table matched every prior term and all 19,370 match likelihoods in the code. The sampler draws from the same joint density as the NUTS fallback.

**Coordinates.** Before sampling a world, fit a fixed, invertible map from its outcomes. Take the hyperparameter mode from the existing BFGS fit and scale the five axes by the curvature there. Compute the conditional Laplace mean and covariance of the innovations at the mode and at 1.2 units either side along each axis. The map shifts and rescales the innovations smoothly with the hyperparameters, and tapers its curved terms beyond about 2 units. Its log-determinant is included in the density, so an imperfect map affects speed and not the target. The earlier fallback excluded the BFGS mode and Laplace fits from the calculation. They are used here only to choose coordinates, never as posterior draws or weights.

**Sampler.** Use HMC with four chains started from `N(0, 1)` in the new coordinates, 200 warmup and 2,000 retained transitions per chain. Adapt only the step size, with target acceptance 0.85 and an identity mass matrix. Draw each trajectory length from `U(0.6, 1.4) × 2.4`. The four chains share the lengths, which are drawn without reference to any chain. Cap every transition at 256 leapfrog steps so that a badly adapted chain cannot stall the run. The cap applies in warmup; a fit is a failure if the longest possible trajectory, 3.36, could reach it at the adapted step size. NUTS was dropped for cost: in these coordinates it reached 511 steps on development world 1, while a run capped at 15 steps gave similar effective sample sizes. That is consistent with the known problem of NUTS missing its stopping point when all directions have nearly equal scale, but the cause was not isolated.

Keep every fourth draw, giving 2,000 for the figures. Every second kept draw gives 1,000 rank candidates, and the last is dropped. The exact settings are recorded in `run.json`.

**Fit failures.** A failed map fit, a nonfinite chain, a reachable step cap, any divergence after warmup, or a missed R-hat or ESS bound counts as a fit failure under the existing 1% allowance. A fault reported by the JAX runtime at any stage, or a worker that dies, stops the run without recording that world. The error and the number of saved worlds go to `faults.jsonl`, with the world and stage when JAX reports them. After a memory fault, resume with `--workers 1`. If the run faults three times with one worker without saving another world, stop for review. The operator enforces this rule; do not skip it or record it as a pass or a failure.

**Rank-subset ESS cutoff.** Lower it from 630 to 500 of the 1,000 candidates. The old cutoff was calibrated for one world, not for 300. These are plug-in estimates from 20,000 simulated worlds of six independent Gaussian AR(1) quantities, not estimates for the real chains. With no autocorrelation, 0.48% fell below 630, which gives a 5.8% chance of more than three failures in 300 from estimator noise alone. A lag-1 correlation of 0.02 raises that to 29%, and 0.05 raises it to 93%. At 500 the estimate is below 0.01% in all three cases, while a lag-1 correlation of 0.1 gives 3.6%. The development screen below had minima from 690 to 917, so it would pass either cutoff. This was decided after seeing the development rows and before any formal run under this amendment. The cutoff applies to raw values and does not bound the effective sample size of the ranks themselves.

**Pause and resume.** Worlds have independent seeds, and each row is written to disk when it finishes. `--resume` continues at the first missing world. It keeps every saved row, including failures, and discards only a final line cut off during writing. Rows are saved in world order, so a world that finished while an earlier one was still running is unsaved and will be recomputed from its own seed after an interruption. It requires a clean source tree and refuses to continue if the `model/` tree, settings, inputs, or pinned software differ from the start of the run. Each resumption is logged in `resumptions.jsonl`. A saved world is never rerun. At most two worlds run at a time, which changes scheduling and not the calculation for a world.

**Seeds.** Reserve seed root `2026122501` for formal S0, S2 and S3. Use `SeedSequence([seed_root, scenario_id, world_id, int(smoke)]).spawn(3)` for the truth, fit and rank streams. The fit stream spawns four chain streams and one trajectory-length stream; each chain stream spawns its initialization and key streams. Development keeps root `2026122234`.

**Tuning evidence.** All tuning used development worlds. With trajectory length 2.4 and 2,000 draws, three worlds gave minimum bulk ESS of at least 2,111 and maximum R-hat of 1.0053. Longer trajectories cost more without raising the minimum ESS consistently. At target acceptance 0.70 without the taper, world 1 diverged once in each of two stress runs of 16,000 and 64,000 transitions. With the taper and target 0.85 it had no divergences in 64,000, and almost no transitions had acceptance below 0.05.

**Development screen result.** All eight worlds passed in `.pilot-local/europe-history/registered-hmc-20261225/development/`, run at the 630 cutoff. There were no divergences; maximum R-hat was 1.0043, minimum bulk ESS 1,814, minimum tail ESS 2,557, and minimum rank-subset ESS 690. Rank positions were within 0.05 of the saved NUTS rows for the same worlds, and median half-widths within 3.4 points. The run was killed on purpose after two worlds and resumed at the third with no worker left behind. Worlds averaged 207 seconds with two running at once, which projects to about 8.6 hours for 300. The source tree was not yet committed and the step cap and fault handling were added afterwards, so repeat the screen from a clean commit before the formal run. This screen clears no formal gate.

**Clean repeat, 25 December 2026.** The screen was repeated from clean commit `81dba2e` in `.pilot-local/europe-history/registered-hmc-20261225/development-02/`, again killed after two worlds and resumed. All eight worlds passed at the 500 cutoff, with no divergences and the same diagnostics to the precision quoted above. Worlds averaged 210 seconds with two running at once, or about 8.8 hours for 300. An earlier start, `development-02-stopped/`, was stopped before saving a world so that the step-cap check could be corrected. GPT-6.2 Sol high reviewed the amendment and code, and approved formal S0 conditional on this repeat passing.

**Compiled CPU backend, 25 December 2026.** Before any formal world was run, the GPU calculation above was replaced by C code in `model/kernel.c`, called from Python through `model/native.py`. The laptop GPU runs float64 at 1/32 of its float32 rate, so it was the slower device. The model, priors, truth simulation, seeds, coordinates, trajectory lengths, draw counts, diagnostics and every gate are unchanged. This paragraph replaces the backend, step-size adaptation, worker layout and environment described above. The differences are:

- Sampling, conditional fits, match likelihoods and league shares run in C on the CPU. JAX remains the reference density in the tests and supplies the ESS and R-hat functions. The compiled potential agreed with it to 2e-10 and the gradient to 5e-13 on three development worlds.
- The four chains share one step size, dual-averaged over their mean acceptance, instead of adapting one each. It is fixed after warmup. `step_sizes` therefore repeats one value.
- Initial positions, momenta and acceptance draws come from NumPy generators seeded by the same chain streams, instead of JAX keys. The leapfrog rule is unchanged: take `ceil(length / step size)` steps of equal size, so that each trajectory has exactly the drawn length.
- The map's triangular factor is rounded to float32 before use. The rounded map is still fixed and exact, because the density is computed for the map that is used.
- Newton fits reuse a factorization while they converge quickly. Convergence and the evidence always use a fresh one. This only affects the choice of map.
- League shares use the identity that the two points shares in a pair sum to one. They match `summary.whole_rosters` to 1e-15.
- Each of the two workers is pinned to the three cores behind one L3 cache and uses three threads. More threads were slower. Float64 results can differ in the last digits between compilers and processors, so `run.json` records the compiler, flags, glibc, processor, and the hashes of the C source and compiled library, and `--resume` requires them to match. S2 and S3 require the same kernel hash.
- An out-of-memory error, or fewer OpenMP threads than registered, stops the run instead of counting as a fit failure. A nonfinite true value or rank likelihood fails its world.

**Compiled screen, 25 December 2026.** A first compiled screen, `development-c/` from commit `b4d5516`, passed and matched the uninterrupted `native-trial/` in every value except timing. GPT-6.2 Sol high then blocked that commit: a short OpenMP team could silently drop work, the step count was rounded down instead of up, and nonfinite true values were not rejected. None of these occurred in the screens. All were fixed in `1763c99`.

The eight-world screen was repeated from clean commit `1763c99` in `.pilot-local/europe-history/registered-hmc-20261225/development-d/`, killed on purpose and resumed at the fifth world. All eight worlds passed with no divergences. Maximum R-hat was 1.0050, minimum bulk ESS 1,825, minimum tail ESS 2,695 and minimum rank-subset ESS 798. Rank positions were within 0.056 of the GPU rows, and median half-widths within 3.2 points. Worlds averaged 23.9 seconds with two running at once, or about 60 minutes for 300. This screen clears no formal gate. Sol then approved formal S0 from the `1763c99` model tree.

**Formal S0 result, 25 December 2026.** The registered run completed all 300 worlds from clean commit `8f2b283` with seed `2026122501`, two workers and no fit failures. Its gate summary is recorded verbatim:

```json
{
  "worlds": 300,
  "failures": 0,
  "coverage": {
    "Bundesliga": 0.91,
    "Championship": 0.91,
    "Eredivisie": 0.9066666666666666,
    "La Liga": 0.92,
    "Ligue 1": 0.8933333333333333,
    "Premier League": 0.92,
    "Primeira Liga": 0.9033333333333333,
    "Segunda": 0.92,
    "Serie A": 0.91
  },
  "mean_coverage": 0.9103703703703704,
  "world_clustered_se": 0.005611469728973715,
  "claims": 8531,
  "false_claim_rate": 0.004337123432188489,
  "pair_coverage": 0.9030555555555556,
  "elo_pair_coverage": 0.9003703703703703,
  "median_elo_pair_half_width": 97.78743445217084,
  "sampler_diagnostics": {
    "scope": "successful_worlds_only",
    "worlds": 300,
    "max_rank_normalized_rhat": 1.0063933728404117,
    "min_bulk_ess": 1163.1553215692334,
    "min_tail_ess": 985.2564515648455,
    "min_rank_subset_ess": 622.0483681141191,
    "divergences": 0,
    "max_mean_leapfrog_steps": 11.375,
    "minimum_energy_bfmi": 0.8197511294480326,
    "backends": [
      "cpu"
    ],
    "devices": [
      "AMD Ryzen 5 4600H with Radeon Graphics"
    ]
  },
  "rank_p_values": {
    "club_spread": 0.40528591103697476,
    "retention": 0.787730251342382,
    "division_drift": 0.21470957085958375,
    "outside_spread": 0.36957332107542096,
    "europe_spread": 0.8307610619986634,
    "log_likelihood": 0.9841193918163886
  },
  "passed": true
}
```

### S0 input amendment, 25 December 2026

**Reason.** After S0 passed, a source recheck found errors in its 19,370 fixtures. Two should not have been there: Alcorcón versus Zaragoza, where an award replaced the played score, and Bochum versus Mönchengladbach, which was abandoned. A third, Granada versus Athletic Club, was finished the next day. It broke the single-sitting rule used until then, while 13 other matches had been left out under the same rule. S0 is repeated on the corrected network so that the simulations and the later real-data fit share one set of matches. This amendment was written after seeing the first S0 result, which passed; that result did not prompt the change.

**Eligibility rule.** A match counts once, on the day it finished, if regulation time was played to the end, even across two dates. Awards, scores replaced by an award, unplayed matches and matches that never finished stay out. A full replay counts with its own date and score. This replaces the single-sitting rule for the five-season model and its 2025/26 targets. A split match is still 90 minutes between the same clubs, and dropping it discards a real result. The finished [two-season comparison](#league-effects-versus-elo-pre-registration-14-december-2026) keeps its original rule.

**What changes.** The loader reads `development-v3` and, for target metadata, `development-targets-2025-v4`. Two matches leave the network and 13 split matches enter it, giving 19,381 fixtures. The [correction record](EXPERIMENT-INPUTS.md#input-corrections-25-december-2026) names them. One other fixture moves by a day, which the model does not use because it works by season. Rosters, divisions and the 1,404 latent states are the same. Formal S0, S2 and S3 use the new seed root `2026122502`, so no simulated world repeats one already seen.

**What does not change.** The model, priors, likelihood, sampler, compiled kernel, diagnostics, world count, 999 randomized ranks, and every S0, S2 and S3 gate. Because no numerical code changes, the eight-world development screen is not repeated.

**Earlier draft.** Commit `97d459c` registered a 19,367-fixture network under the single-sitting rule. Review stopped it before any run because Santa Clara versus Benfica (2020/21), another split match, was still included. No world was simulated on that network.

**Rules.** Run all 300 worlds once, from a clean commit, in `.pilot-local/europe-history/registered-hmc-20261225-network-v3/S0/`. Resume only after an infrastructure stop. The new run alone decides whether S2 and S3 may start. If it fails a gate, the earlier pass cannot stand in for it, and a revised registration is needed. Keep the first run in `registered-hmc-20261225/S0/` and report both results. No row from it may be reused. The same reviewer must approve this amendment and the code before the run.

**Formal S0 result on the corrected network, 25 December 2026.** GPT-6.2 Sol high approved commit `87ae5c8` with no blocking findings. The run then completed all 300 worlds from that clean commit with seed `2026122502`, two workers, no resume and no fit failures, in 68 minutes. Every S0 gate passed, and a separate recomputation from the 300 saved rows gave the same values. The smallest rank-subset ESS was 500.5, just above the registered minimum of 500. Its gate summary is recorded verbatim:

```json
{
  "worlds": 300,
  "failures": 0,
  "coverage": {
    "Bundesliga": 0.9066666666666666,
    "Championship": 0.9166666666666666,
    "Eredivisie": 0.92,
    "La Liga": 0.89,
    "Ligue 1": 0.9033333333333333,
    "Premier League": 0.9133333333333333,
    "Primeira Liga": 0.91,
    "Segunda": 0.9233333333333333,
    "Serie A": 0.8866666666666667
  },
  "mean_coverage": 0.9077777777777778,
  "world_clustered_se": 0.006343047480932367,
  "claims": 8337,
  "false_claim_rate": 0.0041981528127623844,
  "pair_coverage": 0.9046296296296297,
  "elo_pair_coverage": 0.9033333333333333,
  "median_elo_pair_half_width": 96.65733920543985,
  "sampler_diagnostics": {
    "scope": "successful_worlds_only",
    "worlds": 300,
    "max_rank_normalized_rhat": 1.0058337949242357,
    "min_bulk_ess": 1217.8439576271064,
    "min_tail_ess": 1218.5393906646862,
    "min_rank_subset_ess": 500.51930121870504,
    "divergences": 0,
    "max_mean_leapfrog_steps": 11.405,
    "minimum_energy_bfmi": 0.7900648348440504,
    "backends": [
      "cpu"
    ],
    "devices": [
      "AMD Ryzen 5 4600H with Radeon Graphics"
    ]
  },
  "rank_p_values": {
    "club_spread": 0.48634042707431213,
    "retention": 0.9277454440227316,
    "division_drift": 0.9641804867840553,
    "outside_spread": 0.5035142949838336,
    "europe_spread": 0.5333569640997833,
    "log_likelihood": 0.22249975054530013
  },
  "passed": true
}
```

This run replaces the first S0 as the gate for S2 and S3.

**Formal S2 result, 25 December 2026.** The run completed all 300 worlds from clean commit `42c6f69`, whose `model/` tree is the one S0 used, with seed `2026122502`, two workers, no resume and no fit failures, in 61 minutes. Every S2 gate passed, and a separate recomputation from the 300 saved rows gave the same values. The lowest division coverage was 88.3% (Eredivisie) against a minimum of 85%, and 41 of 5,795 claims were false (0.71%). S2 has no upper coverage limit and no rank check. Its gate summary is recorded verbatim:

```json
{
  "worlds": 300,
  "failures": 0,
  "coverage": {
    "Bundesliga": 0.9366666666666666,
    "Championship": 0.8933333333333333,
    "Eredivisie": 0.8833333333333333,
    "La Liga": 0.91,
    "Ligue 1": 0.9333333333333333,
    "Premier League": 0.9366666666666666,
    "Primeira Liga": 0.94,
    "Segunda": 0.92,
    "Serie A": 0.95
  },
  "mean_coverage": 0.9225925925925926,
  "world_clustered_se": 0.005618945509772434,
  "claims": 5795,
  "false_claim_rate": 0.007075064710957722,
  "pair_coverage": 0.9232407407407408,
  "elo_pair_coverage": 0.9234259259259259,
  "median_elo_pair_half_width": 78.30616882902048,
  "sampler_diagnostics": {
    "scope": "successful_worlds_only",
    "worlds": 300,
    "max_rank_normalized_rhat": 1.0075028782042585,
    "min_bulk_ess": 1451.4684765676639,
    "min_tail_ess": 1854.39950361862,
    "min_rank_subset_ess": 651.7699706097668,
    "divergences": 0,
    "max_mean_leapfrog_steps": 11.2125,
    "minimum_energy_bfmi": 0.8358755113360328,
    "backends": [
      "cpu"
    ],
    "devices": [
      "AMD Ryzen 5 4600H with Radeon Graphics"
    ]
  },
  "passed": true
}
```

**Formal S3 result, 25 December 2026.** The run completed all 300 worlds from clean commit `e88bbd4`, whose `model/` tree is the one S0 and S2 used, with seed `2026122502`, two workers, no resume and no fit failures, in 64 minutes. Every S3 gate passed, and a separate recomputation from the 300 saved rows gave the same values. The lowest division coverage was 89.3% (Bundesliga and Primeira Liga) against a minimum of 85%, and 63 of 5,533 claims were false (1.14%). S3 has no upper coverage limit and no rank check. Its gate summary is recorded verbatim:

```json
{
  "worlds": 300,
  "failures": 0,
  "coverage": {
    "Bundesliga": 0.8933333333333333,
    "Championship": 0.91,
    "Eredivisie": 0.9166666666666666,
    "La Liga": 0.9,
    "Ligue 1": 0.9,
    "Premier League": 0.9033333333333333,
    "Primeira Liga": 0.8933333333333333,
    "Segunda": 0.9166666666666666,
    "Serie A": 0.9
  },
  "mean_coverage": 0.9037037037037037,
  "world_clustered_se": 0.006432857194716032,
  "claims": 5533,
  "false_claim_rate": 0.01138622808602928,
  "pair_coverage": 0.9043518518518519,
  "elo_pair_coverage": 0.9079629629629631,
  "median_elo_pair_half_width": 86.19482317318287,
  "sampler_diagnostics": {
    "scope": "successful_worlds_only",
    "worlds": 300,
    "max_rank_normalized_rhat": 1.0059890416323498,
    "min_bulk_ess": 1453.0168952669715,
    "min_tail_ess": 1384.9146367208207,
    "min_rank_subset_ess": 525.5363042464007,
    "divergences": 0,
    "max_mean_leapfrog_steps": 11.1115,
    "minimum_energy_bfmi": 0.8188483940564747,
    "backends": [
      "cpu"
    ],
    "devices": [
      "AMD Ryzen 5 4600H with Radeon Graphics"
    ]
  },
  "passed": true
}
```

These three runs passed on the network with two split clubs. They were repeated under the amendment below, which gives the results that count. They use invented results, so they do not show how well the model forecasts real matches or place any league. Those checks follow.

### Identity amendment, 26 December 2026

**Reason.** An independent check of the 1 July rosters found that two clubs carry two identifiers each. OpenFootball renamed RC Strasbourg to RC Strasbourg Alsace and GD Estoril to GD Estoril Praia between 2022/23 and 2023/24, and the freeze kept both forms. The earlier matches were still counted, but the model would have cut the link to them and treated each club as a new entrant in 2023/24. This breaks the [identity rule](EXPERIMENT-INPUTS.md#division-rosters-and-identities). It was found before any fit to real outcomes, and the simulation results did not prompt the change.

**What changes.** The loader reads `development-v4` and `development-targets-2025-v5`. The [correction record](EXPERIMENT-INPUTS.md#identity-correction-26-december-2026) lists the changed rows. The matches, dates, scores, divisions and target rows are the same, and so is the number of club-seasons. Both clubs now have one continuing state from their first season in the panel. Formal S0, S2 and S3 use the new seed root `2026122601`.

**What does not change.** The model, priors, likelihood, sampler, compiled kernel, diagnostics, world count, 999 randomized ranks, and every S0, S2 and S3 gate. No numerical code changes, so the eight-world development screen is not repeated.

**Rules.** Run all 300 worlds of each scenario once, from one clean commit's `model/` tree, in `.pilot-local/europe-history/registered-hmc-20261226-network-v4/`. Resume only after an infrastructure stop. S2 and S3 start only if the new S0 passes. These runs replace the 25 December runs as the known-answer check. If one fails a gate, the earlier pass cannot stand in for it, and a revised registration is needed. Keep and report both sets, and reuse no earlier row. The same reviewer must approve this amendment and the code before the run.

**Results on the corrected identities, 26 December 2026.** All three scenarios ran from commit `0fd725f` with seed `2026122601`, two workers and no resume.

S0 passed every gate with 0 failed fits out of 300. A separate recomputation from the saved rows gave the same summary:

```json
{
  "worlds": 300,
  "failures": 0,
  "coverage": {
    "Bundesliga": 0.8933333333333333,
    "Championship": 0.8966666666666666,
    "Eredivisie": 0.9133333333333333,
    "La Liga": 0.8566666666666667,
    "Ligue 1": 0.9033333333333333,
    "Premier League": 0.8933333333333333,
    "Primeira Liga": 0.9233333333333333,
    "Segunda": 0.8733333333333333,
    "Serie A": 0.9133333333333333
  },
  "mean_coverage": 0.8962962962962963,
  "world_clustered_se": 0.006867476769406666,
  "claims": 8541,
  "false_claim_rate": 0.0018733169418100925,
  "pair_coverage": 0.895462962962963,
  "elo_pair_coverage": 0.8965740740740741,
  "median_elo_pair_half_width": 95.89559975658834,
  "sampler_diagnostics": {
    "scope": "successful_worlds_only",
    "worlds": 300,
    "max_rank_normalized_rhat": 1.0085326689820715,
    "min_bulk_ess": 1121.1365833106463,
    "min_tail_ess": 882.3479553103965,
    "min_rank_subset_ess": 571.5144279323213,
    "divergences": 0,
    "max_mean_leapfrog_steps": 11.3865,
    "minimum_energy_bfmi": 0.8133348170098146,
    "backends": [
      "cpu"
    ],
    "devices": [
      "AMD Ryzen 5 4600H with Radeon Graphics"
    ]
  },
  "rank_p_values": {
    "club_spread": 0.5763774265044821,
    "retention": 0.8852271592038857,
    "division_drift": 0.4517353739733839,
    "outside_spread": 0.13330705899503392,
    "europe_spread": 0.7277945401361582,
    "log_likelihood": 0.6523576023768232
  },
  "passed": true
}
```

S2 passed every gate with 1 failed fits out of 300. A separate recomputation from the saved rows gave the same summary:

```json
{
  "worlds": 300,
  "failures": 1,
  "coverage": {
    "Bundesliga": 0.9133333333333333,
    "Championship": 0.93,
    "Eredivisie": 0.9433333333333334,
    "La Liga": 0.9066666666666666,
    "Ligue 1": 0.9233333333333333,
    "Premier League": 0.9333333333333333,
    "Primeira Liga": 0.91,
    "Segunda": 0.8933333333333333,
    "Serie A": 0.9266666666666666
  },
  "mean_coverage": 0.92,
  "world_clustered_se": 0.006322944750493599,
  "claims": 5853,
  "false_claim_rate": 0.004954724073124893,
  "pair_coverage": 0.9208333333333333,
  "elo_pair_coverage": 0.9226851851851852,
  "median_elo_pair_half_width": 78.33463209228341,
  "sampler_diagnostics": {
    "scope": "successful_worlds_only",
    "worlds": 299,
    "max_rank_normalized_rhat": 1.0064282631656376,
    "min_bulk_ess": 1425.044291847721,
    "min_tail_ess": 1545.0749428520865,
    "min_rank_subset_ess": 507.1657946551392,
    "divergences": 0,
    "max_mean_leapfrog_steps": 11.057,
    "minimum_energy_bfmi": 0.8340173768231604,
    "backends": [
      "cpu"
    ],
    "devices": [
      "AMD Ryzen 5 4600H with Radeon Graphics"
    ]
  },
  "failed_worlds": [
    {
      "world": 12,
      "error": "Chain diagnostic gate failed: max_rhat=1.00376, min_bulk_ess=2314.98, min_tail_ess=3362.26, min_rank_subset_ess=451.27",
      "sampler_diagnostics": {
        "divergences": 0,
        "mean_leapfrog_steps": 10.4215,
        "step_sizes": [
          0.24067242447228168,
          0.24067242447228168,
          0.24067242447228168,
          0.24067242447228168
        ],
        "energy_bfmi": [
          0.9485431575341022,
          0.9138245126875104,
          0.9610092283089385,
          0.9746575223111127
        ],
        "mean_accept_prob": 0.8601788703083837,
        "max_rank_normalized_rhat": 1.0037621328933275,
        "min_bulk_ess": 2314.977317226609,
        "min_tail_ess": 3362.2620304575034,
        "rank_subset_ess": [
          1031.9830235228035,
          1063.069286019669,
          842.4885229582578,
          991.0339250514455,
          451.27020156331855,
          816.7344876340568
        ]
      }
    }
  ],
  "passed": true
}
```

S3 passed every gate with 0 failed fits out of 300. A separate recomputation from the saved rows gave the same summary:

```json
{
  "worlds": 300,
  "failures": 0,
  "coverage": {
    "Bundesliga": 0.89,
    "Championship": 0.9133333333333333,
    "Eredivisie": 0.89,
    "La Liga": 0.91,
    "Ligue 1": 0.89,
    "Premier League": 0.8966666666666666,
    "Primeira Liga": 0.92,
    "Segunda": 0.91,
    "Serie A": 0.91
  },
  "mean_coverage": 0.9033333333333333,
  "world_clustered_se": 0.006095184362837017,
  "claims": 5389,
  "false_claim_rate": 0.009834848766004824,
  "pair_coverage": 0.9021296296296297,
  "elo_pair_coverage": 0.9018518518518518,
  "median_elo_pair_half_width": 86.27797073328304,
  "sampler_diagnostics": {
    "scope": "successful_worlds_only",
    "worlds": 300,
    "max_rank_normalized_rhat": 1.0057504141622597,
    "min_bulk_ess": 1602.309700221769,
    "min_tail_ess": 1632.7680408825427,
    "min_rank_subset_ess": 534.0713908833392,
    "divergences": 0,
    "max_mean_leapfrog_steps": 11.198,
    "minimum_energy_bfmi": 0.814730039836838,
    "backends": [
      "cpu"
    ],
    "devices": [
      "AMD Ryzen 5 4600H with Radeon Graphics"
    ]
  },
  "passed": true
}
```

The data are invented, so these results say nothing about the real leagues.

### Checks before publication

- **Starting influence:** perturb each first-season division mean by `±200` Elo-equivalent points. Check that no more than 25 points of the corresponding offset relative to the other eight divisions remain at the final season. A finite range from continuity alone does not place an isolated division; require direct cross-division links for each placed division and separately test removing all domestic cups.
- **Forecasts:** fit once on each 1 July in 2022, 2023, and 2024 using only earlier matches and the then-known season roster. Compare pool-wide cross-division log loss to equal-start Elo (`K = 20`, home advantage 60) and earlier-match base rates; Elo outcome calibration must use only earlier season-start forecasts. Require no worse mean log loss than Elo and better than base rates. Report continental and domestic cup results separately and also report per-match and league-pair-by-season uncertainty. Score the 2025/26 split independently for local retrospective evaluation only; its two known qualifying legs are excluded from the main-stage targets. It does not decide the release.
- **Calibration:** compare observed and forecast points shares, propagating outcome variation and shared strength uncertainty. Estimate the joint 95th percentile of the maximum absolute standardized residual by simulation, separately for top-flight UEFA forecasts and for the pooled top, middle and bottom preseason thirds. Exceeding the relevant joint limit blocks release; individual residuals above two standard deviations and repeated signs prompt an investigation. Report cup residuals for the two second tiers on their own.
- **Removing links:** omit each division's most-linked club (all ties) and each UEFA competition across the window. For each division, divide the change in the relative roster mean by `sqrt(V_reduced − V_full)`, holding hyperparameters fixed at the full-fit mode. Investigate absolute shifts above 2 and withhold above 3; report the unscaled shifts and both ranges. An undefined normalization needs review, and removing all cups tests disconnection separately. Report refitted-hyperparameter and 2024/25 qualifying sensitivities alongside the main checks.
- **Prospective confirmation:** begin only at a future cutoff and keep a timestamped, pre-kickoff forecast record. No earlier 2026/27 match or development origin can count toward confirmation.

### Release scope addition, 25 December 2026

Recorded before the revised model was fitted to any real result or scored on any forecast. The gates above are unchanged. This adds one check for the second tiers and says what each failure means.

- **Release-wide checks:** the known-answer simulations, pooled cross-division log loss, and the joint calibration limits for top-flight UEFA forecasts and for the pooled top, middle and bottom thirds. If any of them fails, no rankings are released.
- **Pooled log loss** keeps every eligible cross-tier cup match, including when a second tier is withheld. The checks are scored on the original evaluation sample.
- **Division checks:** starting influence, direct links and link removal. A division that fails, or cannot be tested, is withheld from the shared scale.
- **Added second-tier check:** the Championship and Segunda must each also pass a calibration check on their own cross-tier cup matches. Before this addition those residuals were only reported. Register the exact limit before the first real-result fit and before inspecting any held-out outcomes. Each tier's separate cup log loss is still only reported.
- **After a division is withheld,** the opponent pool keeps all nine rosters. Rank ranges and stronger-than claims cover only the divisions that remain.
- **2025/26:** the [publication rule](DATA.md#what-the-project-publishes) allows these scores to be published as a separate retrospective result, which replaces "local" in the forecast rule above. Its two qualifying legs stay excluded and it still does not decide the release.

### Placement and forecast registration, 26 December 2026

Recorded before the revised model was fitted to any real result or scored on any match. Earlier experiments in this file scored other models on some 2024/25 and 2025/26 matches. This section fills in the [checks before publication](#checks-before-publication) and changes no gate. [Placement code](model/placement.py), [forecast code](model/forecast.py), [benchmarks](model/benchmarks.py), [scoring](model/scoring.py) and the [shared fitter](model/fits.py) implement it.

**Authorization.** Every real command refuses to start unless `model/`, `requirements-nuts.txt` and this file are committed and unmodified, the pinned software is installed, and the complete S0, S2 and S3 runs in `registered-hmc-20261226-network-v4` pass. Those runs must come from commit `0fd725f` with `model/` tree `24b9259841d8490d8c5d4fae2999196eebe9a118`. Each time, the command recomputes all three gates from the saved worlds. It also checks every world that reported no error against the registered sampler limits, and refuses if one missed a limit without reporting it. It records the hashes of those files with the source commit, input manifest, kernel and library hashes, compiler and fit settings. Placement, forecasts and export all use one commit.

**Code since the simulations.** The simulations ran at `0fd725f`. The sampler has since gained starting shifts, a fixed-hyperparameter map and a returned map center. None of them is used by an ordinary joint fit. `kernel.c`, `simulate.py`, `summary.py` and `inputs.py` are unchanged. Before this registration, S0 worlds 0 and 217 and S2 world 0 were rerun with an untouched copy of `0fd725f` and with the current code, in the worker process that the formal runs use. The SHA-256 of all 8,000 raw state and hyperparameter draws was the same in each world, as were the compiler, library and kernel records. Both reruns also matched the saved row in every field except the run time. The hashes and script are in `.pilot-local/europe-history/sampler-equivalence-20261226/`. The script records the thread count that each OpenBLAS library reports, which was three. A first attempt there loaded NumPy before the thread count was set. Old and new code agreed with each other but differed from the saved rows by rounding, so it was replaced.

**Seeds.** Use `SeedSequence([2026122602, purpose, year, *words])`, where `words` is the first 16 SHA-256 bytes of the UTF-8 stream name read as four little-endian uint32 words. Forecast generators use PCG64. The root is separate from the simulation root `2026122601`, and no stream name repeats within a purpose and year.

| Purpose | Year | Streams |
| --- | --- | --- |
| 1, main fits | 2024 | `full` |
| 1, main fits | each July origin | `forecast` |
| 2, next-season innovations | origin | `division:<id>`, `club:<id>`, `uefa:<id>` |
| 3 and 4, bootstrap by match and by league pair | origin | `U`, `C` |
| 5, calibration reference | origin | `draw-selection`, `categorical-outcomes` |
| 6, invented outcomes only | 2024 or 0 | `placement-truth`; `forecast-truth`, `forecast-outcomes` |
| 7, fixed-hyperparameter fits | 2024 | `full`, `cut:<kind>:<id>` |
| 8, starting shifts, refits and sensitivities | 2024 | `shift:<division>:-1`, `shift:<division>:+1`, `cut:<kind>:<id>`, `all-cups`, `qualifiers` |

**Fits.** Every fit uses the registered compiled HMC engine: four chains, 200 warmup and 2,000 retained transitions per chain, with the same map, step-size rule, trajectory lengths and step cap. A fit passes only with finite complete chains, no divergence after warmup, no reachable step cap, rank-normalized folded split R-hat below 1.01, and bulk and tail ESS of at least 400. Those limits cover the sampled hyperparameters, log likelihood, headline figures and roster means, and every pair contrast of the last two, over all 8,000 draws. The randomized ranks and rank-subset ESS belong to the simulation study and do not apply. A failed fit is kept and never retried with a new seed.

**Files.** Each fit is written atomically with a hash of every array. A resumed run must match the saved provenance, inputs and settings. Before using a fit, it checks those hashes, recomputes the league figures from the saved draws, and checks the saved diagnostics again. They must cover every registered quantity and meet every limit, whatever status the file gives. Forecasts and export apply the same checks. At most two fits run at once, on separate groups of three cores. Every fit, forecast and export process sets OpenBLAS to three threads before NumPy loads, asks both loaded libraries for their actual count, and stops if either differs. The simulations used the same setting.

#### Placement checks and release draws

**Inputs.** Use the corrected five-season `development-v4` freeze named in `model/inputs.py`, seasons 2020/21 through 2024/25, with the Strasbourg and Estoril identities joined across seasons. Order fixtures by completion date, competition, home club and away club. Use every eligible main-phase result at 90 minutes, including fixtures between outside clubs. The nine 2024/25 rosters and their weights are fixed. Mask fixtures and outcomes together. Keep the original domestic rosters, club seasons, UEFA deviations and every other latent state in each main-phase deletion fit. Add only eligible 2024/25 qualifying fixtures for the qualifying sensitivity. An added fixture in that sensitivity can require additional latent states.

**Before opening results.** The cut ledger comes from the schedule alone. Its SHA-256 is `f5c37299d5ecde117662ea508159a26a56099c3e123315db3618f4744e3d1d5f`, and a real run stops before reading a score if its own ledger differs. It lists direct match counts, own clubs, most recent dates, opponent counts, outside UEFA counts, connected components, and removed fixture keys and counts for every cut. Count a direct link only for a main-phase UEFA match or selected cross-tier cup match between two different rostered divisions at the time of the match. A division with no direct match fails. For each division take all clubs tied for its highest positive direct count. Their cut removes their counted links and their main-phase UEFA matches against outside clubs, only while they belong to that division. Keep their same-division UEFA matches and domestic league matches. A division with no positive count has an empty club cut. In this ledger all nine divisions have direct matches, from 56 for Segunda to 383 for the Premier League, and no club or competition cut disconnects the nine. Removing all domestic cups isolates the Championship and Segunda. Each of the three UEFA competition cuts removes that entire main phase, including fixtures with outside clubs and fixtures between clubs of the same division. Independently remove all three domestic cups for the disconnection sensitivity.

**Fits.** Run one full joint fit and 18 independent starting fits, one for each division and sign. Change only the 2020/21 prior mean of that division by `±200 / ELO_UNIT`, with `ELO_UNIT = 400 / log(10)`. Relearn the five hyperparameters. For the main deletion comparisons, run the full schedule and all 12 cuts with the same five standardized hyperparameters fixed to the full joint map's BFGS center. This is the deterministic approximate marginal mode already used to choose coordinates. A fixed fit has an affine map: its own conditional innovation mean and covariance at those coordinates, with the five hyperparameter positions, momenta and gradients held at zero. The remaining states are drawn from their exact conditional posterior. Refit all 12 cuts with the five hyperparameters free, plus the full-schedule qualifying and all-cups sensitivities. Those 14 fits report shifts from the full joint fit and decide nothing by themselves. There are 46 fits in total: 2 full, 18 starting shifts, 12 fixed cuts, 12 refitted cuts and 2 sensitivities.

Fixed coordinates have no R-hat or ESS. If one of the 32 fits behind a check fails, the run stops for review and nothing is released from it. If one of the 14 reported fits fails, the run continues and says which figure is unavailable. That failure does not change a division's decision. A run is complete only once every planned fit has a saved record, all decisions and release draws have been rebuilt from the archives, and `complete.json` holds the hash of each file. Export refuses a run without it.

**Relative roster means.** In each draw for division `d`, calculate `R_d = ELO_UNIT * (mean(s_d) - mean of the other eight roster means)`, with equal club weights inside each division, equal weights for the other divisions, and no UEFA deviations. Use all 8,000 unthinned draws for means, variance with `ddof=1`, and linear 5th and 95th percentiles. Report both intervals for each comparison and fixed-pool headline ranges. For Monte Carlo errors, split each chain into 20 non-overlapping batches of 100 draws. Use the standard deviation of the 80 batch means divided by `sqrt(80)` for each mean. For the variance use the batch means of `(R_d - M_d)^2` with the overall posterior mean `M_d`. Combine the two independent fits' errors by root sum of squares. A nonfinite draw, mean, variance or error, or a variance of zero, stops the run. No rule below applies to such numbers.

For each starting shift compare the corresponding division's posterior mean to its full joint posterior mean. The absolute shift must be at most 25 points. Take the smallest and largest absolute shifts within two Monte Carlo errors of the signed shift. If that range spans the boundary between passing and failing, mark `review`. Report the effects on other divisions separately.

For every division evaluate all 12 fixed cuts. Let `delta` be the reduced mean minus the full conditional mean, and `D` the reduced variance minus the full conditional variance. If `D` is strictly greater than twice its Monte Carlo error, use `delta / sqrt(D)`. Investigate absolute values strictly above 2, as set out below. The limit for placement is 3. Take the minimum and maximum absolute statistic over the rectangle formed by adding and subtracting twice the Monte Carlo errors of `delta` and `D`. If the rectangle spans the boundary between passing and failing, mark `review`. A resolved absolute statistic above 3 fails, regardless of the size of the raw shift.

If the variance difference is at most twice its Monte Carlo error, the normalization is undefined. The earlier rule said that such a case "needs review" without saying how to settle it. This is the rule, fixed before any fit. Record the raw shift, both ranges, both variances, their difference and error, and the full conditional posterior SD for context. This cut clears only if `abs(delta) + 2 * MCSE(delta) <= 10` Elo-equivalent points. Otherwise mark `review` and withhold the division while unresolved. Ten points is 40% of the starting-strength limit and small beside the pair half-widths of 78 to 98 points in the simulations. The fallback never replaces a defined statistic.

**Investigation above 2.** A value between 2 and 3 does not withhold a division. After the run, `--review` writes `review.json` in the placement directory. It lists every cut above 2 and every cut that failed or is unresolved, with the raw and standardized shifts, both ranges, the refitted shift for the same cut, and how many other cuts move the division the same way. It also lists each undefined statistic that cleared the 10-point rule. Check that the removed matches agree with the ledger and write a finding for every listed cut. The review is tied to the source commit, the ledger and the hash of `complete.json`. Export refuses to run if a finding is missing or a listed number has changed. A finding explains a result and cannot change a decision. Copy the findings into this file after export, so that the run and its export share one commit. The site shows the value on that division's page. If the check finds a data or code error, stop and register the correction before any rerun. With 108 comparisons some values above 2 are expected, so a value alone is not evidence of an error.

The statistic is a sensitivity measure. Its denominator is a difference of posterior variances, not a sampling variance or a hypothesis test.

Each division's `decisions.json` records the numerical checks and `starting-strength`, `direct-links` and `link-removal` decisions. Each link-removal check lists all 12 cuts and their dropped-match counts. A failed or unresolved division is withheld from the shared scale. Withheld divisions keep their weight in every opponent-pool draw.

**Release draws.** Keep indices `0,4,...,1996` from each full joint chain, in chain order, for 2,000 aligned draws. Save each roster's whole, top, middle and bottom third, median, spread, and club shares. Let a win count 1, a draw 0.5 and a loss 0. Average home and away, using the common UEFA home and threshold terms. Weight the nine opponent rosters equally and all opponents within each roster equally, excluding self. Sort clubs anew for thirds in each draw and put any remainder in the middle. Spread is highest minus lowest club share. Also save the same figures at neutral venues and after adding the fitted UEFA deviation of each club with such a state. Clubs without a fitted UEFA state have a zero adjustment in this descriptive sensitivity. Save roster-mean strengths in Elo-equivalent points. For the own-scale profile, average against the other clubs of that division only and use its country's home and draw terms. Subtract the draw's median club figure from each club's share before reporting the thirds. The export uses the own-scale profile only when a division is withheld and eligible for a domestic profile.

Use linear 5th, 50th and 95th percentiles for estimates. After all placement and forecast checks, supply the final list of placed division IDs to `joint_comparisons`. In each draw a division's rank is 1 plus the number strictly ahead of it. Range endpoints are its 5th and 95th percentile ranks by `inverted_cdf`. For each pair of placed divisions use the signed within-draw whole-roster gap and both fractions of draws strictly ahead. Ties add to neither fraction. A stronger claim requires at least 95.5% of draws in that direction. Withhold any pair involving a division absent from the placed list. Official standings and forecast checks are linked at export from their separately audited sources.

**Synthetic screen.** Before the real run, fit eight of the 46 on invented outcomes with the full sampler: both full fits, the two starting shifts and both versions of the club cut for the first division alphabetically, the all-cups and qualifying fits. It tests the code and clears no gate.

```sh
run() { uv run --with-requirements requirements-nuts.txt --python 3.13 python -m "$@"; }
run model.placement .pilot-local/europe-history/placement-synthetic-20261226 --synthetic
placement=.pilot-local/europe-history/registered-placement-20261226
clearance=.pilot-local/europe-history/registered-placement-20261226-clearance.json
run model.placement "$placement" --real --workers 2
run model.placement "$placement" --clear "$clearance"
```

Repeat the real command with `--resume` after an infrastructure stop. `--clear` works only on a finished run. It rebuilds the plan of 46 fits from the fixed cut ledger, and checks the record of every fit and the current source, environment and known answers. It records the source, the known-answer hashes, and the path and hash of `complete.json`, and no placement result.

#### Retrospective July forecasts

Use 1 July 2022, 2023 and 2024 as the three release origins. At each origin fit the registered joint model to the corrected `development-v4` history from 2020/21. Include every eligible main phase match finished strictly before 1 July in the organizer's local civil date. Keep outside versus outside and same division UEFA matches in training. A split match counts once on completion and a full replay keeps its own key. Exclude awards and unfinished regulation. Assert that training ends by the preceding season and that training and target keys do not overlap at that origin. The dated July ledger must equal the season rosters, including at the July 2021 replay boundary. Stop on any mismatch. Later citations can corroborate a preexisting assignment only when the ledger and its accompanying evidence record document the earlier basis. The archive includes retrospective corrections. This is a reconstruction of the information at each cutoff.

Score the recorded 90-minute outcome, including stoppage time, on three disjoint samples. U is the main phase of the Champions League, Europa League and Conference League between two different audited top flights. C is FA Cup proper and EFL Cup between Premier League and Championship, and Copa del Rey between La Liga and Segunda. D is regular season league fixtures between clubs in the same audited division. Select matches by the realized matchup and venue. A fixture's place in the draw, its leg, its date within the season, the result of the first leg and later form do not affect its issued probability. The forecast applies to regulation given the matchup; it does not forecast the matchup or progression.

Run one fit per origin. Apply the R-hat and ESS limits as well to the conditional expected points shares by each mandatory forecast group at that origin. A constant group expectation is identified separately; an absent group is recorded. Stop a failed fit for review. Retain indices `0,4,...,1996` within each chain.

Extend each joint draw one season. Add the fitted division drift SD times a standard normal to each division level. Carry a continuing panel club's prior deviation with the fitted retention, measured against the destination's prior level even for a mover, and add the registered innovation. A club without a panel state in the immediately preceding year takes the new division level plus the common entrant term and a club innovation. For a current outside club, use the outside mean and the outside SD unless it has an earlier outside state after its most recent panel state. In the latter case retain the outside deviation by `rho**gap`, using the registered gap adjusted innovation. A gap without observations does not end the spell. UEFA adds the fitted persistent club deviations, or one new `N(0, kappa²)` deviation per previously unseen UEFA club per draw, shared across its matches. Domestic matches use country home advantage; UEFA uses its common home advantage. Neutral and relocated neutral omit that term. Use the UEFA draw threshold for UEFA and cups, and the country threshold for leagues. The closed door term applies only in training. Average the three outcome probabilities over the retained draws in log space before taking losses. Normalize each triplet and use unrounded values without clipping.

Elo starts at 1,500, uses `K = 20`, home advantage 60 at nonneutral venues, and scores wins, draws and losses as `1, .5, 0`. Calculate all changes on the same civil day from the opening ratings for that day and then apply them together. At each July boundary use the dated roster. A tracked mover keeps its rating. A club with no immediately preceding panel membership takes the mean preboundary rating of the destination's leavers from the panel, or the previous roster mean if none left, or 1,500 if the division had no previous roster. Compute all entrant ratings together. An outside club keeps its last rating, or starts at 1,500 when unseen. For the three-way Elo forecast calibrate the ordered logit on eligible completed seasons from July 2021 using the fixed July ratings from each season. The predictor is `(home_rating - away_rating + home_advantage) / 400`. Use a single slope and draw threshold for U and C together, and one pair per domestic league country for D. Minimize total negative log likelihood plus `0.5*((beta-log(10))/2)**2 + 0.5*((t-0.55)/0.5)**2` with L-BFGS-B, analytic gradients, `ftol=1e-14`, `gtol=1e-8`, `maxiter=1000`, and both parameters bounded below by `1e-6`. Start at `(log(10), 0.55)` and require projected gradient infinity norm at most `1e-6`. An empty stratum uses the starting values and is flagged. Base rates use all earlier nonneutral eligible outcomes, add half a match to each category, and pool by U, by cup country for C and by league country for D. For a neutral fixture make the home and away rates equal by averaging them. Empty strata are uniform and flagged.

If the projected gradient from L-BFGS-B exceeds `1e-6`, take up to eight Newton steps with the analytic ordered logit Hessian and the penalty curvature. Fix a parameter at its bound when its gradient points out of the feasible region. If the Newton direction would move another parameter out from a bound, fix that parameter for the step and solve again on the free coordinates. Start with the largest feasible step up to one. Halve it at most 24 times until the objective does not rise by more than four units in the last place at `max(1, abs(objective))`. Stop as soon as the same projected gradient limit is met. If the finish is nonfinite or misses that limit, stop for review. The penalty makes the objective strictly convex, so the finish solves the same calibration problem.

Pool U and C with one vote per match. The release requires that the observed mean model log loss is at most Elo's and strictly below the base rates. Separately report model minus benchmark differences, in nats per match, and paired 90% percentile intervals at `.05,.95`, using 10,000 replicates and linear quantiles. For the match interval resample matches within each class and season. For the other interval resample unordered league pairs within each class and season, preserving every match of each sampled block. Keep the original cell match counts as pooling weights in both intervals. The intervals describe the fixed cohort; they do not decide the gate or establish general superiority. Report U, C, D, each season, and each second tier's cup log loss separately. Neither second tier's separate log loss decides anything. For the pooled difference compute the linearized Monte Carlo standard error from the draw probabilities of the recorded outcomes, using 20 batches of 25 retained draws per chain and 80 batch means per origin, and combine the origin errors in quadrature. A potential pass within two positive Monte Carlo standard errors of zero is held for review; record the observed decision as well.

Test calibration in three families. U has seven top flight rows. D has three rows for the top, middle and bottom July thirds pooled over the audited divisions. Form thirds by ordering each July roster by mean posterior club figure against the same league balanced opponent pool, averaging both venues, without UEFA performance deviations. Break exact ties by ascending club ID. Each end has `floor(n/3)` clubs; the rest are middle. The cup family contains the Championship and Segunda, each from the second tier's side of its fixtures. Each row compares observed and expected points shares. Use `1, .5, 0` for home and the complement for away, weighting each endpoint equally. A same third match is a constant total of one. Center each row on its mean across draws and scale by the square root of its predictive variance. Sum contributions over origins. Within an origin, predictive variance is the mean sum of weighted conditional categorical variances plus the population variance across draws of the conditional group expectation. This keeps shared draw variation across a group's matches.

Simulate 20,000 replications with one independently selected uniform retained draw per origin, shared by all groups and matches of that origin. Given the draws, simulate one categorical outcome per match and use the same outcome for both endpoints. Apply the fixed group weights, predictive means and variances. Each family gets its own limit from the 19,000th smallest simulated maximum absolute standardized residual, with no interpolation. Report that limit, the observed maximum and worst row, the inclusive empirical tail and the binomial order statistic band for simulation error. Strictly exceeding the U or D limit blocks the release; equality passes. Any untestable required row blocks clearance. For cups compare each tier with the common limit and withhold only a tier that does not clear its check. Keep both cup rows even if one tier fails placement. If the schedule has no eligible match for a tier, withhold that tier and construct the limit with the one scheduled row. Missing or invalid inputs require review; do not remove rows or change limits after scores are opened. Report sparse groups, residuals beyond two standard deviations and repeated signs over the three seasons for investigation.

These are three separate model-based references conditional on the realized schedules. They do not give a joint 5% error rate across families, establish prospective calibration, or validate the whole roster rankings. The earlier fits overlap and outcomes can affect later schedules and training. Independent selections from the three fitted mixtures are a working reference for this check. They are not the joint distribution of a repeated protocol that simulates schedules and refits after each season.

The `prepare` command requires the clearance from a finished placement run at the same commit, and checks that run again. That check hashes the placement files and reads the metadata of each fit, but no draw or league figure. It also requires the July ledger and its evidence record to match the SHA-256 values fixed in [`model/forecast.py`](model/forecast.py). It writes separate training, schedule and score files for each origin, and records their manifest hashes with a copy of the clearance. Every later command first checks the clearance, source, environment, known answers and July ledger against the current ones, and the hash and identity of each manifest it uses. The `fit` command takes one origin per process. Apart from these records it opens only that origin's training bundle. The `predict` command opens no score files and locks probabilities, July thirds, group weights, predictive moments and simulated limits for all three origins. An interrupted `predict` leaves no lock and starts again with the same streams. Once the forecasts are locked they cannot be replaced. `score` verifies the forecast hashes before opening any score file.

```sh
out=.pilot-local/europe-history/registered-forecast-20261226
run model.forecast prepare "$out" --clearance "$clearance" &&
run model.forecast fit "$out" --origin 2022 &&
run model.forecast fit "$out" --origin 2023 &&
run model.forecast fit "$out" --origin 2024 &&
run model.forecast predict "$out" &&
run model.forecast score "$out"
```

The 2025/26 diagnostic uses the same four commands with `--diagnostic-2025`, and `fit` takes no `--origin`. Pass `--full-fit "$placement/1-full.npz"` to `fit` for this diagnostic alone. That is the registered primary five season placement archive. Its history, roster and outcome identities must match the diagnostic's own training bundle. Use the corrected `development-targets-2025-v5` targets and exclude the two Nice versus Benfica qualifying legs. Use the frozen 2025 roster for this separate retrospective origin, since the dated ledger ends in 2024. Keep its probabilities, limits and results separate. It decides nothing about release or placement. For the synthetic dry run use `--synthetic` on all commands and a separate output directory; it uses invented outcomes over the realized fixture network and a labelled synthetic roster ledger substitute.

#### Export

```sh
run model.placement "$placement" --review   # then write a finding for each listed cut
commit=$(git rev-parse HEAD)
export=.pilot-local/europe-history/registered-export-20261226.json
run model.export build "$placement" "$out/release/results.json" "$commit" "$export" --real
run model.export audit "$placement" "$out/release/results.json" "$commit" "$export" --real
```

Every build recalculates the placement decisions, release draws, forecast scores and calibration from the saved draws and stops if any differs. It also requires each published pass to agree with the published figure behind it. The export holds the simulated calibration limits at full precision, and the check compares unrounded values. `audit` repeats this and compares the result with the finished file.

#### Result: the release check failed, 26 December 2026

**No rankings are released from this run.** The forecasts failed the calibration check for the top, middle and bottom thirds, one of the [release-wide checks](#release-scope-addition-25-december-2026). The rule was registered before the real fits, and the numerical limits were locked before the forecasts were scored. Both stand.

The run used commit `2fa737e` with the registered placement and forecast commands, and stopped without a release export. All 46 placement fits, the three July fits and every numerical check completed without a failed fit or a retry.

| Release-wide check | Result | Limit | Status |
| --- | --- | --- | --- |
| Known-answer simulations | S0, S2 and S3 passed | Registered gates | Pass |
| Mean log loss minus Elo, 508 matches | -0.0444 | At most 0 | Pass |
| Mean log loss minus base rates, 508 matches | -0.0839 | Below 0 | Pass |
| Largest UEFA residual (Serie A) | 1.024 | 2.649 | Pass |
| Largest thirds residual (top) | 2.825 | 2.360 | **Fail** |

**What went wrong.** In domestic league matches, clubs forecast in the top third did better than expected and clubs in the middle third did worse.

| July third | Match endpoints | Expected share | Observed share | Difference | Standardized |
| --- | --- | --- | --- | --- | --- |
| Top | 6,510 | 61.8% | 63.7% | +1.9 percentage points | 2.83 |
| Middle | 7,394 | 48.0% | 46.3% | -1.7 percentage points | -2.81 |
| Bottom | 6,508 | 40.4% | 40.5% | +0.1 percentage points | 0.07 |

Each of the 10,206 matches has two endpoints, one for each club. The gap for the top third was +1.9, +2.1 and +1.7 percentage points in 2022/23, 2023/24 and 2024/25, and it was positive in all nine divisions over the three seasons together. The middle third was below its forecast each season, by 2.8, 2.0 and 0.3 percentage points. About 1.5% of simulated maxima were at least as large as the observed one. A separate calculation from the locked probabilities and the frozen scores gave the same shares. The run itself did not test an explanation. [Later exploratory checks](#exploring-the-miss-26-december-2026) have not found one yet.

**Forecast scores.** The model beat Elo by 0.044 nats per match across divisions, with 90% intervals of -0.061 to -0.027 by match and -0.062 to -0.030 by league pair. It also scored better than Elo on UEFA matches (1.005 against 1.040), domestic cups (0.810 against 0.889) and league matches (1.004 against 1.013). Both second tiers passed their cup calibration check: -0.61 for the Championship and -1.47 for Segunda, against a limit of 2.233. Serie A did better than forecast in UEFA matches in all three seasons, by 4.1 to 5.5 percentage points, but stayed inside the limit.

**Placement checks.** These could not have rescued the full comparison. Every division passed the starting-strength and direct-link checks. No link removal gave a resolved failure and no standardized shift exceeded 1.5. Six divisions still had an unresolved removal, so the registered rules would have withheld them. Only the Championship, Ligue 1 and Serie A cleared every check.

| Division | Unresolved removal | Shift in Elo-equivalent points | Standardized |
| --- | --- | --- | --- |
| Bundesliga | Conference League | +11.0 | 1.13 |
| Eredivisie | Conference League | -14.9 | Undefined |
| La Liga | Most linked La Liga clubs | -13.9 | -1.48 |
| La Liga | Conference League | +14.0 | 1.42 |
| Premier League | Most linked Ligue 1 clubs | +3.4 | 0.39 |
| Primeira Liga | Most linked Serie A clubs | +10.5 | Undefined |
| Primeira Liga | Conference League | -13.9 | Undefined |
| Segunda | Most linked La Liga clubs | -16.2 | Undefined |
| Segunda | Conference League | +11.6 | Undefined |

The shift itself is always measured. Its standardized value is undefined when the cut does not measurably widen the estimate, and the shift must then be within 10 points, including twice its simulation error. The four defined values are unresolved because the simulation error in the shift and in the variance change leaves a range that crosses the limit of 3. The nine rows come from four distinct cuts. Refitting those cuts moved every row in the same direction, by amounts within 2.2 points. For Segunda, neither cut removes a match of its own: it moves with La Liga, its only link to the other leagues.

**2025/26.** This separate retrospective check decides nothing. All its calibration checks passed. The model beat base rates by 0.095 nats per match. Its 0.014 advantage over Elo had 90% intervals that include zero, and Elo did better on cup and league matches. The top third did 0.8 percentage points worse than forecast that season, the opposite of the earlier pattern. One season does not undo the failed check.

**What the site shows.** [`model/findings.py`](model/findings.py) writes the public record: the forecast scores, every check, match counts and final tables, with no strength estimate, rank or pair decision. It refuses a run in which every check passed. It was added after the run and changes no calculation. Run it from a clean checkout of `2fa737e`, with `$repository` set to a current checkout:

```sh
PYTHONPATH=$PWD uv run --with-requirements requirements-nuts.txt --python 3.13 python -P "$repository/model/findings.py" \
  "$placement" "$forecast/release/results.json" .pilot-local/europe-history/findings-20261226.json
```

**What follows.** The strength estimates from this run stay unpublished. A changed model needs a new registration and new simulations. The 2022/23 to 2025/26 scores have now been seen, so a later test on those seasons must say so and cannot count as an untouched one.

### Exploring the miss, 26 December 2026

**Status:** exploratory and unfinished. It uses scores already seen, clears no gate and does not change the published result. Each variant was fitted to the matches before each July cutoff, with hyperparameters set at their Laplace-evidence mode instead of sampled. For the unchanged model this shortcut gives gaps close to the locked forecasts. Gaps below are observed minus forecast points share, in percentage points, over 2022/23 to 2024/25.

| Variant | Top | Middle | Bottom | League-match log loss |
| --- | --- | --- | --- | --- |
| Locked forecasts | +1.89 | -1.72 | +0.06 | 1.0043 |
| Unchanged model, shortcut fit | +2.04 | -2.00 | +0.23 | 1.0047 |
| Separate entrant shift for second tiers | +2.09 | -1.91 | +0.08 | 1.0038 |
| Lasting level for each club | +1.30 | -2.28 | +1.29 | 1.0060 |
| Both of the above | +1.37 | -2.29 | +1.23 | 1.0052 |
| Separate club spread for each division | +2.11 | -1.92 | +0.07 | 1.0042 |
| Separate spread and entrant shift | about +2.1 | about -1.9 | about +0.1 | about 1.0035 |

- **None of these variants removed both gaps in the shortcut fit.** That does not show how each would do on the registered joint check. The last row averages the three seasonal results, because that run stopped before 2025/26.
- **The lasting-level variant changes more than persistence.** It also ties a club that changes tier to its first division and adds variance between clubs, so its result does not isolate persistence.
- **Club spread seems to differ by division.** The fits put the Championship and Segunda well below the shared spread, and the penalized fit improves at every cutoff. A better fit is not proof of better forecasts, and the pooled gaps stayed where they were.
- **The cause is still open.** In 2025/26 the top third fell short of its locked forecast by 0.8 points. That could be chance or a real difference between seasons.

### Older league seasons, plan of 27 December 2026

Written before any of these scores were downloaded.

**Question.** Does the unchanged model also place the top third too low and the middle third too high in seasons it has never been tested on?

- **Data:** league results for the same nine divisions from football-data.co.uk. Raw files stay local. There are no cups or UEFA matches, so this tests the shape of each division, not the comparison between divisions.
- **Exploration seasons:** 2000/01 to 2011/12. Forecast each season from 2004/05 to 2011/12 on its own, using the four seasons before it. Eight seasons in nine divisions give 72 division-seasons.
- **Sealed seasons:** the forecasts for 2012/13 to 2018/19. Those scores are not downloaded until a revised model is registered with its pass rule. Some of them, for England and Spain from 2016/17 and the Big Five in 2017/18, appeared in earlier Elo experiments, but never with this model.
- **Left out:** 2019/20, which the pandemic cut short or moved behind closed doors.
- **Method and reading:** set by the amendment below, which replaced the first version before any forecast for these seasons was scored.

**Amendment, 27 December 2026.** GPT-6.2 Sol reviewed the plan and asked for a tighter protocol. The scores had been downloaded and checked for missing fixtures and club names, but no forecast had been fitted or compared with them.

- **Lock first.** Fit each season's forecast from the four earlier seasons, then save its probabilities, thirds and reference draws with their hashes. Scoring is a separate step that checks the hashes before reading that season's scores.
- **Forecast.** Fix the hyperparameters at their Laplace-evidence mode, and stop if the largest gradient exceeds 0.5. Average over 2,000 joint draws of strengths, home terms and draw thresholds. Hyperparameter uncertainty is left out.
- **Thirds.** Rank clubs by their forecast points share over their own league season. The registered run used a pool of clubs from all nine divisions, which league results alone cannot place.
- **Gaps.** Pool the observed minus forecast points share over both clubs in every match.
- **Uncertainty.** Use the largest of three standard errors: residual sums clustered by division-season, the same sums clustered by division, and the spread of outcomes simulated from the locked joint draws. The last one carries the shared uncertainty in club strengths. Clustering by season is reported but not used, because there are only eight. Training windows overlap, and no standard error here covers that fully.

| Result | Rule |
| --- | --- |
| Repeats | The top gap is at least +1 point and the middle gap at most -1 point, each more than two standard errors from zero. |
| Does not repeat at that size | The top gap plus two standard errors is below +1 point, or the middle gap minus two standard errors is above -1 point. |
| Unclear | Anything else. |

Only a repeat justifies a change aimed at the thirds. Neither other result proves that the original miss was chance. The rule can miss a real gap much smaller than the original one. Results for top flights and second tiers are reported separately and decide nothing.

**Fix before scoring.** The first lock stopped at 2009/10 because one of the 2,000 draws put the UEFA draw threshold below zero. League matches never use that threshold, so without UEFA data it stays at its wide prior. The check now covers only the thresholds the forecast matches use. The seeds and draws did not change, and the five seasons already locked came out byte-identical. All eight seasons were locked on 27 December 2026 before any was scored. SHA-256 of the lock file: `4c5b7a2a9c05a66b20de43336e3487576002b32729c971c5f3863d179bf81070`.

**Bridge check on seasons already seen.** The same code was run on 2022/23 to 2024/25 to see what league-only inputs change. The pooled gaps stay close to the registered ones in these three seasons. That does not show that seasons from another era, or with a different training window, are fully comparable.

| Inputs | Top | Middle | Bottom |
| --- | --- | --- | --- |
| Registered run | +1.89 | -1.72 | +0.06 |
| This method, all matches | +1.92 | -1.91 | +0.25 |
| This method, league matches only | +2.01 | -1.99 | +0.25 |

The registered run and the bridge had two, three and four earlier seasons to learn from. The older seasons always have four.

**Sealed seasons.** Once a revised model and its rules are registered, an earlier sealed season may join the training data for a later one, with no tuning in between. They are unused by this model, not wholly unseen, because of the Elo and match-context experiments above.

### Older league seasons, result of 27 December 2026

*Corrected below: these figures predate a club identity fix. See [Correction and second-round results](#correction-and-second-round-results-27-december-2026).*

**Unclear.** Under the rule above, this does not justify a change aimed at the thirds. Sol checked the locked forecasts and the scoring code before they were scored, and the scoring script applied the rule to unrounded values.

| 27,220 matches, 2004/05 to 2011/12 | Top | Middle | Bottom |
| --- | --- | --- | --- |
| Gap, points | +0.82 | -0.79 | +0.11 |
| Standard error used by the rule | 0.75 | 0.48 | |

Both gaps have the same sign as the original miss but are less than half its size. The top gap is within two standard errors of zero, and neither gap reaches one point. The data also do not rule out gaps of one point.

The groups below were set to be reported but decide nothing. Standard errors are the largest of the same three.

| Group | Top | Middle | Bottom |
| --- | --- | --- | --- |
| Seven top flights | +1.98 (0.49) | -1.23 (0.38) | -0.48 (0.57) |
| Championship and Segunda | -1.79 (0.74) | +0.36 (1.40) | +1.41 (1.19) |

The pooled top gap hides two opposite patterns: top thirds of top flights did better than forecast, and top thirds of second tiers did worse. On 2022/23 to 2024/25 the same method gave +2.71 and +0.40. This is an idea for a future model, not a finding: it was noticed after scoring, and no rule was set for it. Giving each division its own club spread did not remove the pooled gaps in the 2022/23 to 2024/25 shortcut fits.

The 2012/13 to 2018/19 scores have not been downloaded and stay sealed.

**Correction, 27 December 2026.** That was too strong. We have not downloaded these seasons from Football-Data.co.uk, but copies of other open datasets kept for reference include scores from some of them. See the [full correction](#correction-what-we-had-already-downloaded-27-december-2026).

### Tier model, exploration plan of 27 December 2026

The top flights and second tiers missed in opposite directions, so the next idea is that they need different settings. This is a new hypothesis suggested by scores already seen. It is not a consequence of the older-season test, whose rule gave no support for a change aimed at the thirds. None of the candidates below uses thirds.

| Candidate | Change for the Championship and Segunda | Prior |
| --- | --- | --- |
| `tierspread` | Their own club spread | Log ratio to the top flights, normal(0, 0.25) |
| `tierrho` | Their own carry-over from one season to the next | Logit difference from the top flights, normal(0, 0.6) |
| `tierspread+tierrho` | Both | Both |

A club that changes tier takes the settings of the division it joins. Everything else stays the same, with the same lock and score steps on 2004/05 to 2011/12.

**Choosing.** Take the candidate with the lowest log loss over the 27,220 older matches. It goes forward only if:

- its log loss is below the unchanged model's;
- the top gap is closer to zero in both the top flights and the second tiers; and
- its log loss on 2022/23 to 2024/25, using all inputs, is no more than 0.0005 worse than the unchanged model's.

If none qualifies, stop, open no sealed season, and keep the published result. If one qualifies, register it with a pass rule and simulations before downloading 2012/13 to 2018/19.

### Goal margins, exploration plan of 27 December 2026

Written before any of these candidates was fitted, and before the tier results were read.

The model learns only from win, draw or loss, so a 5-0 win counts the same as 1-0. With less to go on, it pulls strong and weak clubs toward the middle. Goal margins may measure club strength better. This change does not refer to thirds.

**Change.** For each match the model sees one of seven results: away by 3 or more, 2 or 1, a draw, or home by 1, 2 or 3 or more. The chance that a side wins by at least 2, or at least 3, uses the same strength gap as the chance that it wins, with a higher cutoff. The two extra steps between cutoffs are shared by all divisions, each with a normal(1.1, 0.3) prior. Win, draw and loss chances keep the same formula, so forecasts and scores stay comparable with the unchanged model. Goals are used only for matches before each cutoff.

**Candidates.** `margin` alone, then with each of: `tierspread`, `tierrho`, both tier settings, `spread` (a club spread for each division) and `anchor` (a lasting level for each club). The last two are defined above.

**Choosing.** One candidate goes forward from the tier and margin candidates together: the one with the lowest log loss over the 27,220 older matches. It must meet the three conditions in the tier plan, and its pooled top and middle gaps on those matches must each be closer to zero than the unchanged model's. If it misses a condition, the next lowest is considered. With this many candidates tried on seen scores, the choice proves nothing by itself. The sealed seasons decide.

### Amended choosing rule, 27 December 2026

GPT-6.2 Sol searched the research literature and reviewed the plan. This rule replaces both "Choosing" paragraphs above. The tier results had been read when it was written: the best, `tierspread+tierrho`, improved log loss by 0.0004. No margin result had been read.

- **Paired comparison.** Compare each candidate with the unchanged model match by match. The standard error is the larger of two: clustered by division-season, and clustered by season.
- **Worthwhile gain.** A candidate needs a mean gain of at least 0.0005 in log loss, more than two standard errors from zero.
- **Same groups.** Measure top and middle gaps with the unchanged model's thirds, so every candidate is judged on the same clubs. The pooled top gap and pooled middle gap must each be closer to zero than the unchanged model's, and so must the top gap in the top flights and in the second tiers. Gaps by each model's own thirds are reported too.
- **Simplest first.** Among candidates that qualify, find the lowest log loss, then take the candidate with the fewest added settings within 0.0002 of it.
- **Recent seasons.** The chosen candidate may not be more than 0.0005 worse than the unchanged model on 2022/23 to 2024/25 with all inputs.
- **Draws.** Report the forecast and observed draw rate, because points share can hide a draw error.

**One added candidate, `movers`.** Clubs changing tier get their own mean shift, one for promotion and one for relegation, each normal(0, 0.5), and their own summer volatility, as a log ratio to other clubs with a normal(0, 0.4) prior. It is tried on top of the best margin candidate.

**Not covered by this test.** League results say nothing about how divisions compare with each other. A better domestic forecast does not make the comparison between leagues safer, and that keeps its own checks.

### Candidate results, 27 December 2026

*Corrected below: these figures predate a club identity fix, and the chosen candidate no longer qualifies. See [Correction and second-round results](#correction-and-second-round-results-27-december-2026).*

One candidate met the amended rule: goal margins with a separate club spread and carry-over for the second tiers, `margin+tierspread+tierrho`. These are the 27,220 league matches from 2004/05 to 2011/12, grouped by the unchanged model's thirds.

| Candidate | Log loss gain | Standard error | Seasons better | Top | Middle | Top flights, top | Second tiers, top |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Unchanged model (log loss 1.01833) | | | | +0.82 | -0.79 | +1.98 | -1.79 |
| `tierspread+tierrho` | 0.00044 | 0.00019 | 6 of 8 | +0.95 | -0.75 | +1.83 | -1.01 |
| `margin` | 0.00074 | 0.00051 | 6 of 8 | +0.55 | -0.72 | +1.61 | -1.82 |
| `margin+tierspread` | 0.00093 | 0.00054 | 6 of 8 | +0.67 | -0.69 | +1.59 | -1.37 |
| `margin+tierrho` | 0.00086 | 0.00054 | 6 of 8 | +0.53 | -0.71 | +1.54 | -1.74 |
| **`margin+tierspread+tierrho`** | **0.00110** | **0.00054** | **7 of 8** | **+0.73** | **-0.70** | **+1.49** | **-0.97** |
| `margin+anchor` | 0.00030 | 0.00069 | 4 of 8 | +0.35 | -0.71 | +1.29 | -1.76 |
| `margin+spread` | 0.00088 | 0.00058 | 7 of 8 | +0.74 | -0.73 | +1.70 | -1.39 |
| `margin+tierspread+tierrho+movers` | 0.00106 | 0.00059 | 6 of 8 | +0.83 | -0.84 | +1.36 | -0.35 |

`tierspread` and `tierrho` alone improved log loss by about 0.0002 and 0.0001, below the 0.0005 needed.

On 2022/23 to 2024/25 with all inputs, the candidate improved log loss by 0.00089 (standard error 0.00104) and was better in two of three seasons, so it met the recent-seasons condition. Its own top and middle gaps were +1.08 and -1.08, against +1.92 and -1.91 for the unchanged model. Measured on the unchanged model's thirds they did not move (+1.93 and -1.91), so the smaller gaps come from sorting clubs into thirds differently.

The gain on the older seasons is 2.04 standard errors, after trying ten options on scores already seen. That is a reason to test this candidate on the sealed seasons, not evidence that it works.

### Second round of ideas, plan of 27 December 2026

Written before any of these was fitted. The chosen candidate improves the forecasts, but it hardly moves the gaps for a fixed set of clubs in recent seasons. Before building it into the full model, try four different approaches. Each keeps the separate second-tier spread and carry-over.

| Candidate | Change |
| --- | --- |
| `poisson` | Model each side's goals directly with independent Poisson counts, in place of the capped margin. One strength gap sets how the goals split, and each country has its own scoring rate, normal(0.3, 0.3) in logs, with a separate one for UEFA and cups. Win, draw and loss chances come from the two counts. |
| `long` | Learn from every season back to 2000/01 instead of the last four. |
| `curve` | A continuing club's expected strength also depends on how far from average it finished last season. The measure is its standardized points share squared, minus one, with one coefficient for top flights and one for second tiers, each normal(0, 0.1). A positive coefficient lifts both extremes. |
| `toptail` | As `curve`, but the measure marks clubs in the top fifth of last season's table, centered within the division. Champions League money is a plausible reason for such an effect. |

`toptail` and `curve` aim at the pattern that failed the check. The older-season rule said an unclear result does not justify such a change, so trying them departs from that rule. They are included because the owner asked for every reasonable approach to be tried. They have no support beyond exploration unless they pass on the sealed seasons.

The amended choosing rule applies, but against the chosen candidate as well as the unchanged model. A new idea replaces it only with a further gain of at least 0.0005 that is more than two standard errors from zero. Combinations are tried only for ideas that gain at least 0.0002 on their own.

### Correction and second-round results, 27 December 2026

**The error.** The older-season loader treated "U.Las Palmas" and "Las Palmas" as one club. They are different clubs, Universidad de Las Palmas and UD Las Palmas, and both played in 2000/01, in different divisions. Only the forecast for 2004/05 learns from that season, so only that forecast changed among the four-year fits. The other seven unchanged-model forecasts moved by less than 0.00000000001. The mistake was found after scoring, while testing the goals model. The loader now stops if a club appears in two divisions in one season, and every older candidate was fitted and scored again. The published site, the registered run and the 2022/23 to 2024/25 results never used this loader.

The corrected file of hashes for the unchanged model's locked forecasts, `lock.json`, has SHA-256 `1b8cf0da11b89beea803c7fd3614f386b5eb5b75c30eb9cb2bd06a901ce2793a`.

**The older-season result is still "Unclear".** The top gap is +0.75 (standard error 0.73) and the middle gap is -0.72 (0.47).

| Group | Top | Middle | Bottom |
| --- | --- | --- | --- |
| Seven top flights | +1.88 (0.62) | -1.10 (0.43) | -0.54 (0.56) |
| Championship and Segunda | -1.79 (0.94) | +0.28 (1.33) | +1.49 (1.10) |

**The chosen candidate no longer qualifies.** Its gain is 1.98 standard errors, and the rule needs more than two. Before the fix it was 2.03, not the 2.04 stated above, which came from rounded figures. No first-round candidate now meets the rule. All gaps use the unchanged model's thirds.

| Candidate | Log loss gain | Standard error | Ratio | Seasons better | Top | Middle | Top flights, top | Second tiers, top |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Unchanged model (log loss 1.01832) | | | | | +0.75 | -0.72 | +1.88 | -1.79 |
| `tierspread` | 0.00019 | 0.00016 | | 5 of 8 | +0.83 | -0.67 | +1.80 | -1.33 |
| `tierrho` | 0.00011 | 0.00009 | | 6 of 8 | +0.74 | -0.71 | +1.84 | -1.73 |
| `tierspread+tierrho` | 0.00041 | 0.00021 | 1.98 | 6 of 8 | +0.88 | -0.68 | +1.74 | -1.02 |
| `margin` | 0.00074 | 0.00051 | 1.45 | 6 of 8 | +0.47 | -0.64 | +1.49 | -1.83 |
| `margin+tierspread` | 0.00093 | 0.00054 | 1.72 | 6 of 8 | +0.59 | -0.61 | +1.47 | -1.38 |
| `margin+tierrho` | 0.00084 | 0.00054 | 1.57 | 6 of 8 | +0.45 | -0.64 | +1.42 | -1.74 |
| `margin+tierspread+tierrho` | 0.00108 | 0.00055 | 1.98 | 7 of 8 | +0.65 | -0.62 | +1.37 | -0.97 |
| `margin+anchor` | 0.00034 | 0.00069 | | 5 of 8 | +0.26 | -0.64 | +1.17 | -1.77 |
| `margin+spread` | 0.00090 | 0.00057 | 1.57 | 7 of 8 | +0.66 | -0.65 | +1.59 | -1.42 |
| `margin+tierspread+tierrho+movers` | 0.00105 | 0.00059 | 1.79 | 6 of 8 | +0.75 | -0.77 | +1.24 | -0.34 |

**Second round.** Each row adds one idea to the first-round candidate, except `poisson`, which replaces the margin.

| Idea | Gain over unchanged model | Ratio | Further gain over first-round candidate | Ratio | Seasons better | Top | Middle | Top flights, top | Second tiers, top |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `curve` | 0.00158 | 2.32 | 0.00050 | 1.57 | 7 of 8 | +0.12 | -0.08 | +0.56 | -0.88 |
| `toptail` | 0.00137 | 1.99 | 0.00028 | 0.99 | 7 of 8 | -0.04 | -0.17 | +0.32 | -0.83 |
| `long` | 0.00109 | 1.87 | 0.00001 | 0.03 | 6 of 8 | +0.76 | -0.63 | +1.37 | -0.62 |
| `poisson` | -0.00142 | | -0.00250 | | 3 of 8 | +1.51 | -0.80 | +2.39 | -0.45 |

- **No idea meets the second-round rule as written.** It asked for clear gains over both the unchanged model and the first-round candidate. `curve` alone clears the first part, including every condition on the gaps. Its further gain is 0.0005016, just over the size required, but only 1.57 standard errors.
- The rule did not say what happens if the first-round candidate is later disqualified. Reading it as "beat the unchanged model" would make `curve` the choice. That reading was only considered after seeing these results, so it cannot be claimed as the plan.
- `curve` has now been compared on the same eight seasons as thirteen other candidates. Its result is a reason to consider a test on unseen seasons, not evidence that it works.
- `poisson` forecasts too few draws, 24.7% against 27.0% observed. A bug that dropped some probability in lopsided matches was fixed before it was fitted.
- `toptail` ranks clubs by last season's points share, not official standings, so points deductions and playoffs are ignored.
- Ciudad de Murcia was sold and moved to Granada in 2007 as Granada 74. The two are kept as separate clubs.

### One combination, plan of 27 December 2026

Written before this was fitted, at the owner's request to try mixing ideas. The second-round plan allows combinations only of ideas that gained at least 0.0002 on their own. `curve` and `toptail` did, by 0.00050 and 0.00028 over the first-round candidate. `long` and `movers` did not, and `poisson` made forecasts worse, so none of those is mixed in.

- `curve+toptail` keeps the first-round candidate and gives a continuing club both effects, each with its own top-flight and second-tier coefficient, all four normal(0, 0.1).
- The two effects overlap, because both describe clubs far from the middle, so a large extra gain is unlikely.
- The second-round rule applies unchanged. Because more settings need a reason, the combination is preferred to `curve` alone only if it also gains more than 0.0002 over it.
- It is the fifteenth option compared on these eight seasons. Meeting the rule would make it a candidate for a test on unseen seasons, not evidence that it works.

### Combination result, and ideas kept open, 27 December 2026

**The combination did not help.** `curve+toptail` gained 0.00134 over the unchanged model (standard error 0.00070), 0.00024 less than `curve` alone. It is not carried forward.

**Unfinished ideas are parked, not rejected.** Several were tried only in their simplest form. Retrying them on the same eight seasons would make a lucky winner more likely, so further work moves to matches not used so far.

| Idea | Why the first version may have undersold it | What a fair second try needs |
| --- | --- | --- |
| Goals model | It forecast 24.7% draws against 27.0% observed, a known weakness of independent goal counts | A correction for low-scoring draws, and separate attack and defence strengths |
| Longer memory | Every past season used the same yearly carry-over | Let the size of summer changes differ by club or era |
| Clubs changing tier | It brought the second tiers' top gap closest to zero of the first-round ideas (-0.34) but added noise | More promotions and relegations to learn from |
| Top finishers | It overlaps with `curve` | Confirmed European places instead of a top-fifth cutoff |
| More countries | Not tried | Domestic results for clubs that our nine divisions meet in Europe |
| Player movement | Not tried | Appearance data with a licence that allows this use |

**Proposed fresh development set.** Football-Data.co.uk also covers divisions this project has never opened: the third to fifth English tiers, four Scottish tiers, the second tiers of Germany, Italy and France, and the top flights of Belgium, Turkey and Greece. Only 2000/01 to 2011/12 would be used.

- Forecasts for 2004/05 to 2007/08 are for developing ideas, as often as needed.
- Forecasts for 2008/09 to 2011/12 are opened once, for a fixed list of finished versions, to confirm them.
- `curve` is scored there exactly as it stands, as an independent check on the pattern found above.
- These divisions differ from the nine in the project, so a good result there supports an idea but does not prove it for these nine. The sealed seasons remain the final test and stay unopened.
- The details, including the pass rule, will be recorded before the first fresh forecast is scored.

### Fresh development set, rules of 27 December 2026

Written after checking the files' structure and before fitting or scoring any forecast on them. GPT-6.2 Sol reviewed the split and the order of work.

**Data.** The owner downloaded the 2000/01 to 2011/12 files by hand, within Football-Data.co.uk's terms. The raw files stay private. The 13 fresh divisions hold 34,442 matches from 2004/05 on, all with scores. Three clubs appear under two spellings and are joined: Raith and Raith Rvs, Yiannina and Giannina, Kalithea and Kallithea. AFC Wimbledon and Wimbledon stay separate, and so do Airdrie and Airdrie Utd.

**Forecasts.** Each July forecast learns from the four earlier seasons. The English, German, Italian and French divisions used before are included for learning only, because clubs move between them and the fresh ones. Only fresh divisions are scored. The fifth English tier starts in 2005/06 and is scored only once it has two earlier seasons. Settings for "second tiers" apply to every division below the top flight.

**Split.** Forecasts for 2004/05 to 2007/08 are for development and may be scored repeatedly. Forecasts for 2008/09 to 2011/12 are for confirmation. They are fitted and scored once, together, for at most five frozen versions: the unchanged model, `margin+tierspread+tierrho`, that candidate with `curve` exactly as above, and up to two new versions.

**Confirmation rule.** The standard error is the largest of three: clustered by division-season, by country-season, and by season. A version is confirmed if all of these hold:

- its log loss gain over the unchanged model is at least 0.0005 and more than two standard errors
- the gain averaged over the eight countries with equal weight is positive, so the many lower English and Scottish matches cannot carry it alone
- its pooled top and middle gaps, on the unchanged model's thirds, are both closer to zero than the unchanged model's

`curve` is the reference. A new version replaces it only if it is confirmed and also gains at least 0.0005 more than `curve`, by more than two standard errors. If `curve` is not confirmed and no new version is, there is no candidate for the sealed test.

**Order of work.** First a goals model with separate attack and defence strengths and a correction for low-scoring draws. Then clubs that change tier. Then longer memory. `curve` is not tuned.

**What this can show.** These are other divisions, mostly smaller or lower ones. A confirmed version has earned the one-time test on the sealed seasons, and nothing more. None of this validates a comparison between leagues.

### Domestic forecast recheck, 27 December 2026

**The original release still fails.** We rebuilt the public findings from the saved draws in a clean checkout of `2fa737e`. The result matched the published input byte for byte (SHA-256 `292a2824fcd35ba05ab14d45f0e203d3cf8f41cd245c859507895cc394cf21c2`). This replay checked simulation clearance, placement decisions, forecasts, calibration and tables. It reused the fits. All files in the placement completion record matched their hashes. Nine removals across six divisions remain unresolved. None of the refitted shifts differed from its original by more than 2.12 Elo-equivalent points at two decimals.

We independently matched every locked outcome to the frozen records, including the separate 2025/26 diagnostic, and recomputed log loss from the probabilities. For 2022/23 to 2024/25 the 508 cross-division matches gave 0.96374 for the model, 1.00814 for Elo and 1.04764 for base rates. The top and middle residuals were +2.825 and -2.812 against a limit of 2.360. Even changing one result as far as possible could only bring their magnitudes down to 2.802 and 2.789 respectively, holding the forecasts fixed. The 2025/26 diagnostic reproduced its passes, including the reversal of the top gap to -0.76 percentage points. It decides nothing.

**Correction to the older subgroup table.** Replaying the 27,220 older matches still gives “Unclear”. The corrected subgroup table above inadvertently included season clustering when taking the largest standard error in two cells. Using only the three specified measures, the top-flight top gap is +1.88 (0.46) and the second-tier top gap is -1.79 (0.74). Their season-clustered errors were 0.62 and 0.94. The pooled decision used the right errors. Rechecking all 15 locked alternatives leaves the older selection unchanged: no version met both comparison hurdles.

#### What the original model missed

Keep the **exact July groups from the registered run**. In games within a third, one club's points gain cancels the other's loss. Of the top third's 123.1 excess points, 83.5 came against middle clubs and 39.6 against bottom clubs. This identifies the fixtures behind the miss without establishing a cause.

| First group vs second, 2022/23 to 2024/25 | Matches | Original gap | N gap | `clue` gap |
| --- | ---: | ---: | ---: | ---: |
| Top vs middle | 2,472 | +3.38 | +3.20 | +2.15 |
| Top vs bottom | 2,190 | +1.81 | +1.80 | +0.57 |
| Middle vs bottom | 2,470 | -1.76 | -1.50 | -1.88 |

Gaps are observed minus forecast points share for the first group, in percentage points. Each game counts once. A win is worth one and a draw half. `clue` improves both rows involving top clubs but makes the third a little worse.

| 10,206 league matches, original groups | Log loss | Top | Middle | Bottom | Draws, forecast minus actual |
| --- | ---: | ---: | ---: | ---: | ---: |
| Registered model, full fit | 1.00426 | +1.89 | -1.72 | +0.06 | -0.22 |
| Registered Elo benchmark | 1.01254 | +2.35 | -1.88 | -0.21 | -0.65 |
| Same model, approximate fit (`base`) | 1.00466 | +2.03 | -1.72 | -0.07 | -0.32 |
| Margin and tier effects (`C`) | 1.00377 | +2.02 | -1.74 | -0.05 | -0.52 |
| C with `curve` | 1.00423 | +1.30 | -0.93 | -0.24 | -0.85 |
| N | 1.00277 | +1.82 | -1.57 | -0.04 | -0.73 |
| N with lasting club level | 1.00339 | +1.46 | -1.47 | +0.21 | -0.79 |
| N with lasting club level and summer Elo | 1.00335 | +0.81 | -1.29 | +0.65 | -1.07 |
| **N with summer Elo (`clue`)** | **1.00235** | **+1.01** | **-1.35** | **+0.52** | **-1.07** |

`clue` gains 0.00191 over the full fit, 0.00186 weighting the nine divisions equally. It improves six divisions. By season the gains are +0.00359, +0.00260 and **-0.00050**. The gain over the approximate fit is 0.00231 (SE 0.00149). Neither comparison establishes a reliable improvement. On the 3,377 separate 2025/26 matches, the registered model scored 1.02344, N 1.01749 and `clue` 1.01752. The top gap for `clue` was -1.28, worse than the original. All four seasons were seen during development. A previous comparison saying N won three out of three used `base`; it wins two out of three against the full fit.

For context, on 3,452 matched league games in 2022/23, [FiveThirtyEight's club forecasts](https://github.com/fivethirtyeight/data/tree/master/soccer-spi) scored 0.9884 against 1.0072 for `base`. The first three appearances of both teams gave 0.9917 and 1.0128 across 266 games. FiveThirtyEight updated during the season. This comparison suggests a reason to test more frequent updates, but cannot isolate their effect. We matched all home teams, away teams and scores, excluding the promotion playoffs. Calculations from FiveThirtyEight's SPI match file under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), filtered and aggregated here. No SPI ratings enter our model.

#### Development benchmark on other divisions

These are the 16,040 league matches from 2004/05 to 2007/08. Gain is the reduction in mean log loss against `base`. We hold `base` groups fixed here. They are formed from expected points share over each club's own schedule, so they differ from the registered groups used above. The SE takes the largest of the three estimates in the fresh-set rules.

| Version | Loss | Gain | SE | Equal-country gain | Top | Middle |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `base` | 1.03266 | | | | +0.5253 | -0.7728 |
| `C` | 1.03176 | +0.00090 | 0.00080 | +0.00061 | +0.9322 | -0.8320 |
| `curve` | 1.03170 | +0.00096 | 0.00099 | +0.00058 | +1.0030 | -0.8917 |
| N before the missing-shot correction | 1.02951 | +0.00316 | 0.00116 | +0.00193 | +0.75 | -0.83 |
| N | 1.02934 | +0.00332 | 0.00116 | +0.00226 | +0.6925 | -0.8031 |
| N with lasting club level | 1.02915 | +0.00351 | 0.00125 | +0.00216 | +0.57 | -0.86 |
| N with lasting club level and summer Elo | 1.02914 | +0.00352 | 0.00126 | +0.00242 | +0.41 | -0.83 |
| **`clue`** | **1.02922** | **+0.00344** | **0.00115** | **+0.00249** | **+0.4347** | **-0.7669** |

`clue` is the lead because it improves the fixed groups and scores well across both panels. The development middle gap improves by only 0.006 percentage points. It gains 0.00248 (SE 0.00086) over `curve`. The gain over `base` is +0.00388, +0.00492, +0.00294 and +0.00220 by season and stays at least +0.00297 if any one season is omitted. Removing any one match or changing its outcome to either alternative left **all 48,120** comparisons eligible, with gain at least 0.00338. These checks hold the forecasts fixed. They do not remove selection bias, test changes to training history or establish that a future season will improve.

**Last July feature.** Adding the lasting club level to `clue` gains 0.00008 (SE 0.00038) on these matches and loses 0.00100 on the recent ones. It also widens the middle gap past `base`, so it would fail the group rule. We keep `clue` and stop adding July features here.

There are limits to the transfer. The four fresh divisions with consistent shot records (E2, E3, EC and SC0) account for 5,880 games. `clue` gains 0.00612 there and 0.00189 on the other 10,160. Some other divisions have partial records. These splits are descriptive. Redrawing divisions within the same four seasons gave unstable decisions for the earlier candidates. Those redraws omitted the `curve` hurdle and treated divisions as countries in the recent panel. They cannot estimate the chance of confirmation.

**Other attempts.** Separate attack and defence with a low-score correction scored 1.03325, or 1.03277 with `curve`. Returning-club memory alone on C gained 0.00125 over `base`, extending the history gained 0.00148, and adding shot style and total shots to the four-season version gained 0.00224. Using just shots on target with style gained 0.00159, weighting on-target and other shots gained 0.00181, and adding a temporary finishing effect to total shots gained 0.00221. January movement made a larger difference. The first mover experiment classified moves between lower tiers incorrectly; accounting for direction in a second version gained only 0.00077 over `base`. Two early lasting-level fits with returns counted some prior history twice and are discarded. The N row with a lasting level uses the fix. Averaging N with 25% Elo gained 0.00325 and reduced both development gaps, but this average only supplies match probabilities. The fitted Elo term retains joint club states.

#### Model and data

The [experimental implementation](research/) uses a Laplace approximation. It fits settings by penalised evidence, checks that the largest absolute gradient is at most 0.5, and uses 2,000 joint draws at the fitted settings. This leaves out uncertainty in those settings. The model is conditional on the **realised fixture list and dates**. This includes postponements and Scottish pairings decided after the split. It is a retrospective comparison, not a record of predictions available in July.

- N starts from C. Clubs returning after an absence carry their last tracked strength relative to the destination division, discounted by persistence raised to the number of seasons away. A tracked club can change strength on 1 January. The next season carries that change forward. A postponed game uses its played date.
- Shots depart from the original results-only plan. In earlier league matches, `log((HS + 0.5) / (AS + 0.5))` has a normal model with mean equal to a multiple of the match strength gap plus a country term and a club-season style difference. The seven-category margin then uses the gap plus a fitted multiple of the unexpected part of the log ratio. This accounts for dependence between shots and goals. See [Heuer (2020)](https://arxiv.org/abs/2003.03774) for the distinction between measuring strength and explaining a single match.
- Missing counts or two zero counts leave the shots unobserved. Training approximates integration with a scaled logistic curve on every such row, including cup and UEFA rows in the recent comparison. Forecasts integrate by drawing fresh noise. The earlier version omitted the scale adjustment and required both shots-on-target fields. A numerical spot check at noise SD 0.30 found a discrepancy of about 0.001 in cumulative probability. This is an approximation, not an error bound.
- `clue` adds a coefficient with normal(0, 0.3) prior for earlier-results Elo, centred on known clubs in each July division and divided by 174. It resets at the start of each training window. Ratings start at 1,500 less 150 per level below the first. Later newcomers start 40 below the returning mean where available. Updates use K 15, home 65 and a multiplier of `log2(1 + max(1, abs(capped margin)))`. The benchmark constants came from 2001/02 to 2003/04. The coefficient is estimated jointly. This reuses results and can indirectly affect division estimates. A simulation would need to regenerate the feature from its own history.

Source: [Football-Data.co.uk](https://football-data.co.uk/data), [usage policy](https://football-data.co.uk/contact.php). We use dates, identifiers, full-time goals, HS and AS for non-commercial research. No prices, halftime results or target-season shots enter these fits. We publish aggregate findings and code; raw records stay private. Development input SHA-256 over the sorted JSON filename-to-hash map: `a3a46316bca36ae2f42277b1153d699401a595d359bc8a42b6869ae62d22657e`. The recent comparison used 45 additional files, checksum list `16c268fb795cf5fb27f158f28236c4a149172fa45dca1eab484dfe4f88bfd016`, name map `94c376744311a1234c9cfd37d7bf5cb81d0995c7c7223152a9cae7ebb54d25d6`. All 17,106 eligible league fixtures from 2020/21 to 2024/25 had shots and matching scores after the six existing exclusions. Groningen vs Ajax used 16 May 2023 in our results and 14 May in the shot file. Matching by season, division and both clubs resolves that discrepancy.

| Training matches with both shot counts, by July origin | 2004 | 2005 | 2006 | 2007 |
| --- | ---: | ---: | ---: | ---: |
| E0 / E1, learning only | 1,520 / 2,208 | 1,520 / 2,208 | 1,520 / 2,208 | 1,520 / 2,208 |
| D1 / I1 / F1, learning only | 918 / 0 / 0 | 918 / 0 / 0 | 918 / 366 / 379 | 1,224 / 746 / 759 |
| E2 / E3 / EC | 2,206 / 2,204 / 0 | 2,206 / 2,204 / 0 | 2,206 / 2,204 / 462 | 2,208 / 2,208 / 1,014 |
| SC0 / SC1 / SC2 / SC3 | 910 / 350 / 360 / 359 | 911 / 175 / 180 / 180 | 911 / 0 / 0 / 0 | 912 / 0 / 0 / 0 |
| D2 | 447 | 303 | 0 | 306 |
| I2, F2, B1, T1, G1 | 0 each | 0 each | 0 each | 0 each |
| Total with shots / training matches | 11,482 / 22,788 | 10,805 / 23,018 | 11,174 / 23,768 | 13,105 / 24,510 |

### Weekly updates, 27 December 2026

**Weekly forecasts scored far better than any July version we tried, on both sets of seasons.** The July versions never learn from the season they forecast. [`research/weekly.py`](research/weekly.py) keeps the settings fitted in July and refits every club's strength at seven-day intervals from 1 July. Each forecast uses only matches played before its update day. We ran one interval, seven days, and did not tune it.

This is a replay, not a record of forecasts we could have issued. It uses the realised fixture list and played dates, including postponements and Scottish pairings decided after the split, and rosters read from the finished season. Domestic rosters are settled before the season starts. Results and shots count as known from the day after the match, without checking when the source published them.

All of these seasons had already been seen, and we tried weekly updates after comparing with FiveThirtyEight on 2022/23. These are development results. They confirm nothing.

| Log loss | 2022/23 to 2024/25, nine divisions | 2004/05 to 2007/08, 13 other divisions |
| --- | ---: | ---: |
| Matches | 10,206 | 16,040 |
| Registered model, July | 1.00426 | not run |
| `base`, July | 1.00466 | 1.03266 |
| `clue`, July | 1.00235 | 1.02922 |
| Elo, updated after every match day | 0.99550 | 1.02221 |
| `base`, weekly | 0.99213 | 1.01927 |
| **`clue`, weekly** | **0.98654** | **1.01687** |

The Elo benchmark uses the constants fixed earlier from 2001/02 to 2003/04, with no refitting. It sees each match day's results sooner than the weekly model does.

| Gain of weekly `clue` (SE) | Recent | Divisions better | Older | Divisions better |
| --- | ---: | ---: | ---: | ---: |
| Over `clue`, July | 0.01581 (0.00252) | 9 of 9 | 0.01234 (0.00243) | 12 of 13 |
| Over `base`, weekly | 0.00560 (0.00143) | 9 of 9 | 0.00239 (0.00095) | 11 of 13 |
| Over Elo, updated | 0.00896 (0.00249) | 9 of 9 | 0.00534 (0.00205) | 10 of 13 |

The SE is the largest of the division-season, country-season and season estimates. There are only three and four seasons. Weekly `clue` beats updated Elo in all seven seasons, by as little as 0.0008 in 2006/07. In the older set it loses to updated Elo in the German second tier, the Scottish second tier and Turkey, and in the German second tier it also loses to its own July forecast.

**No single match decides this.** Removing any match, or changing its result to either alternative, leaves all three gains above 0.0005 and above two SE in every one of the 30,618 recent and 48,120 older cases. The narrowest is the older gain over weekly `base`. This holds the forecasts fixed. A changed result would also alter later weekly forecasts, which this does not test.

| Recent matches, registered July groups | Top | Middle | Bottom | Draws, forecast minus actual | Top vs middle |
| --- | ---: | ---: | ---: | ---: | ---: |
| Registered model, July | +1.89 | -1.72 | +0.06 | -0.22 | +3.38 |
| `clue`, July | +1.01 | -1.35 | +0.52 | -1.07 | +2.15 |
| Elo, updated | +2.09 | -0.94 | -1.02 | +0.09 | +2.96 |
| `clue`, weekly | +0.40 | -0.83 | +0.55 | -0.91 | +1.09 |

The gap for top clubs shrinks by about four fifths. Bottom clubs and draws are worse than in the registered model. This does not repair the failed release check, which applies to the registered July forecasts.

On the same 3,452 matches in 2022/23, FiveThirtyEight scored 0.9884, still ahead of weekly `clue` at 0.9906 and updated Elo at 0.9963.

**Checks for leakage.** The public code reproduced the exploratory weekly `clue` forecasts exactly for 2022/23, 2023/24 and 2024/25. In each of those seasons we replaced every result and shot count from the 30 December update onwards with random values. Every forecast made up to and including that update was bit for bit unchanged. A synthetic version of this check runs with the tests.

Scrambling results cannot test the join between the shot file and our results, because the join first matched club names using dates and final scores. We rebuilt all 896 season entries from kickoff dates alone, and again from matches before November alone. Both gave the same clubs, and all 234 source names refer to one club in every season.

The July forecasts average 2,000 draws, while the weekly ones integrate directly. Computing the July `clue` forecasts the weekly way changes each recent season's loss by at most 0.00005, so the method does not explain the gain.

**Is Elo too easy to beat?** Refitting its probability map on the older set lowers its recent loss from 0.99550 to 0.99437, still 0.0078 behind weekly `clue`. The reverse transfer makes it worse. We have not tested better rating updates, so a stronger Elo remains a fair challenge.

#### Leaving out one match at a time

We also hid each match in turn and learned from every other match, including later ones. Settings stayed at their July values. We removed each match with one Newton step. On 210 random matches, 15 per version and season, the probabilities were within 0.00011 of a full refit.

| Log loss | July | Weekly | All other matches |
| --- | ---: | ---: | ---: |
| Recent, `base` | 1.00466 | 0.99213 | 0.98449 |
| Recent, `clue` | 1.00235 | 0.98654 | 0.97921 |
| Older, `base` | 1.03266 | 1.01927 | 1.01150 |
| Older, `clue` | 1.02922 | 1.01687 | 1.00948 |

Hindsight improves the score by 0.0073 (SE 0.0013) on the recent set and 0.0074 (SE 0.0007) on the older one. Early in the season the advantage is 0.017 in both, and it falls to 0.002 and 0.003 from March. That is the expected pattern when later matches inform earlier forecasts. [Bürkner, Gabry and Vehtari](https://arxiv.org/abs/1902.06281) describe the same bias, and [Cerqueira and colleagues](https://arxiv.org/abs/1905.11744) find that evaluation in time order is more accurate when conditions change.

Both methods agree on which version is better. `clue` beats `base` by 0.00529 (SE 0.00105) recently and 0.00202 (SE 0.00058) in the older set when leaving out one match, against 0.00560 and 0.00239 week by week. We use this as a second check. The weekly score stays the headline because it only learns from the past. Leaving out one match would also be unfair to compare with Elo or FiveThirtyEight, which never see later results.

#### Why it predicts too few draws

Weekly `clue` forecasts 0.91 points too few draws on the recent set (SE 0.47) and 0.09 too many on the older one (SE 0.44). The recent miss alone is compatible with noise. The difference from `base` is not: it spreads clubs further apart and barely moves the draw threshold. That improves wins and losses, but real draws fall by only about half as much as the forecast says.

Moving the threshold could gain at most 0.0002, and it made both sets worse when tuned on the other. Averaging in the draw chance from `base`, with the weight chosen on the older set, gained 0.00094 (SE 0.00029) recently. The reverse gained only 0.00015 (SE 0.00019), and the same idea lost 0.00013 on July forecasts for 2025/26. That was the best of 14 adjustments. We are not adopting any of them.

**What comes next.** Weekly forecasting is a different task from the registered July comparison, so it stays out of that confirmation. It needs its own published rule before we score it on any unseen match. It forecasts matches within a division and gives no evidence about how divisions compare.

### July confirmation, final rule of 27 December 2026

Written after development ended and before fitting or scoring any forecast for the fresh divisions in 2008/09 to 2011/12. The split, the four-season training window and every numerical threshold in the [fresh-set rules](#fresh-development-set-rules-of-27-december-2026) still apply. Development did not follow the order of work planned there. This rule names the final versions, adds a single-match check and fixes the order in which a version is chosen.

**What is tested.** July forecasts for 2008/09 to 2011/12 in the 13 fresh divisions: 17,388 matches, eight countries and 52 division-seasons. The published 34,442 also includes 1,014 fifth-tier matches from 2005/06 and 2006/07 that are never scored. If the counts differ, the runner stops before saving the prepared files, and again before opening the saved scores. Weekly forecasting is not part of this test.

**What we had already seen.** These files are not untouched. A structure check read the fresh divisions through 2011/12 when they arrived. A second check before this rule counted matches from team names, and reported only pass or fail for columns, dates, scores, shots, duplicates and club names. Neither printed a result. Scores from 2008/09 to 2011/12 in nine other divisions were used in the [older-season work](#older-league-seasons-result-of-27-december-2026) that led to `C` and `curve`. Five of those, the top two English and the top German, Italian and French, are used here for training only and are not scored.

**Versions.** Exactly five, as defined in [`research/domestic.py`](research/domestic.py):

| Name | Adds | Role |
| --- | --- | --- |
| `base` | Nothing. The registered model's structure with the approximate fit | Baseline |
| `C` | Goal margins and separate spread and carry-over below the top flight | Reported only, cannot be chosen |
| `curve` | C, plus a curved carry-over between seasons | Comparison every new version must beat |
| `N` | C, plus returning clubs, shots, shot style and a January shift | New version |
| `clue` | N, plus July Elo as a hint about each club's strength | New version and lead |

**Priors.** The five original settings keep their [registered priors](#european-model-preregistration). The added ones are below, where normal(mean, SD) is on the scale named in the row:

| Setting | Prior |
| --- | --- |
| Log ratio of club spread below the top flight | normal(0, 0.25) |
| Logit difference in carry-over below the top flight | normal(0, 0.6) |
| Two extra steps between margin cutoffs | normal(1.1, 0.3) each, above zero |
| Two `curve` coefficients | normal(0, 0.1) each |
| Log slope of shots on the strength gap | normal(log 0.5, 0.5) |
| Log SD of the noise in the shot ratio | normal(log 0.7, 0.4) |
| Coefficient of unexpected shots in the strength gap | normal(0.4, 0.5) |
| Log SD of club-season shot style | normal(log 0.15, 0.5) |
| Log SD of the January shift | normal(log 0.1, 0.5) |
| Country term for shots | normal(0, 0.3) |
| Elo coefficient in `clue` | normal(0, 0.3) |

**How much was tried.** On the four development seasons we saved forecasts for 21 fitted versions besides `base`, 13 blends, four rescalings, an Elo forecast on its own and one based only on finishing. A chart script holds six more Elo blends. Shots were not in the original plan, and the strongest versions combine them with other changes. The development gain of 0.00344 for `clue` was therefore picked from many, and may overstate what it gains on new seasons.

**Passing.** Differences are measured match by match. The standard error is the largest of three, clustered by division-season, by country-season and by season. A version qualifies only if all of these hold:

1. Its log loss is at least 0.0005 lower than `base`, and the gain is more than two standard errors.
2. Its gain averaged over the eight countries with equal weight is positive.
3. Its top gap and its middle gap, on the thirds from `base`, are each closer to zero than those of `base`.
4. For `N` and `clue`, condition 1 also holds against `curve`, whether or not `curve` itself qualifies.
5. **No single match decides it.** Conditions 1 to 4 still hold after removing any one match, and after changing any one result to either alternative. That is 52,164 altered samples.

Conditions 1 to 3 are the published checks against `base`. Condition 5 is new and stricter. The standard errors are worked out again for each altered sample, while the forecasts and the thirds from `base` stay fixed. It therefore does not show how a changed result would have altered later training.

**Choosing.** The order is fixed now: `clue` if it qualifies, otherwise `N`, otherwise `curve`, otherwise no candidate. A version is never chosen for having the lowest loss. Each check on the original sample is reported separately, but only the full rule counts.

**Also reported, deciding nothing.** Mean log loss and forecast minus observed draw rate by season, for the four divisions with consistent shot records together (E2, E3, EC and SC0), and for the other nine together. Gains leaving out each season.

**Dates.** The forecasts use the realised fixture list and played dates, including postponements and Scottish pairings decided after the split. Training stops on 30 June before each season. This is a retrospective test, not a record of forecasts available in July.

**Order of steps.** Each step after the first needs the SHA-256 digest from the one before it.

1. **Freeze.** Record hashes of the code, package versions, thread count and raw files. This step does not parse the confirmation files.
2. **Prepare.** Once that digest is in this file on GitHub, one process parses the raw files and separates training matches, fixtures and scores.
3. **Lock.** Fit all 20 forecasts and seal each one. Each fit runs in a sandbox with no network. It can read the code and installed software, but the only match data it receives is its own training matches and fixture list.
4. **Score.** Once the digest of the full locked set is in this file on GitHub, score all versions together, once.

As the seasons move forward, results from 2008/09 become training data for 2009/10, and so on. They reach a fit only as history.

The digests make changes visible after publication. Before that, the procedure relies on us: prepared scores sit unencrypted on one computer, and deleting the folder would erase the record of a run. Anyone with the same files can refit the forecasts and compare.

The whole procedure was rehearsed on the four development seasons with the code at commit `5cb8961`. All 20 forecasts matched the saved development ones in fixtures and thirds, and no probability differed by more than 0.0000000001. `clue` was the only version to pass the full rule. It held in all 48,120 altered samples there, although its middle gap was only just closer to zero than that of `base` (0.767 against 0.773 points). That shows the public code reproduces the forecasts used in development. It does not show that the model is right.

**Failures.** One process runs each step.

- An interrupted prepare or lock may resume with the same frozen code, inputs and environment. Lock continues from the first unsealed forecast.
- A fit that fails numerically is sealed as failed and never retried, and its version is out. If `base` or `curve` fails, the saved scores stay closed and we publish that the test could not be evaluated.
- An interrupted score may resume with the same locked digest only if no score or decision has been seen.
- **Before scoring starts**, meaning before `scoring.json` is first written, we may fix an error in file handling or in running the steps that stopped the run. This applies only if nobody has seen any confirmation result or summary beyond what is disclosed above. We publish the reason and the fix, keep the old folder and repeat every step from the rehearsal on. The raw files, how they are read, the prepared matches, the model, the fitting environment, the versions, the rule and the scorer cannot change. Forecasts already sealed must come out with the same fixtures and thirds, and every probability within 0.000001. The original sealed forecasts are the ones scored, and sealed failures stay failures.
- **After scoring starts**, even if `scoring.json` is later lost, only the unchanged retry described above is allowed. If `results.json` exists, it is published without scoring again. Any other error ends the test without a decision.

**What follows.** The result is published either way, and a test that no version passes is reported differently from one that could not be evaluated. Only the chosen version earns the one-time test on the sealed 2012/13 to 2018/19 seasons, which needs its own registration and simulations. A pass clears this look back at these 13 divisions. It does not show how the version performs in the project's nine, says nothing about strength between leagues and releases no rankings. Once the results here have been scored, these seasons cannot confirm any version chosen or tuned with them.

#### July confirmation, published digests

| Step | SHA-256 |
| --- | --- |
| Freeze | `9dd6b08d7ab77d068b52b51fb7a15b92a7da1f98b5a5e5b7313732d442a46167` |
| Locked forecasts | `ad5829c3dde1a6e4ea7ae20002f405949efea92b09c3e829a9c9d4122ee31767` |
| Results | `1d515a4a0346c780458fe735742e02c1b7c384081736cc6f6ae5c97754fede61` |

#### July confirmation, result of 27 December 2026

**No version passed, so there is no candidate.** The test ran as published. All 20 fits succeeded and the forecasts were scored once. A separate script using only the sealed files gave the same losses, gains, standard errors and gaps.

`clue` had the lowest log loss, and its gain over `base` was 2.40 standard errors. It failed because its gain over `curve` was only 1.33 standard errors, and because its top and middle gaps were both further from zero than those of `base`.

| Version | Log loss | Gain over `base` | SE | Gain over `curve` | SE | Top gap | Middle gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `base` | 1.04633 | | | | | -0.101 | -0.267 |
| `C` | 1.04493 | 0.00140 | 0.00060 | | | +0.373 | -0.399 |
| `curve` | 1.04506 | 0.00127 | 0.00089 | | | +0.352 | -0.408 |
| `N` | 1.04395 | 0.00238 | 0.00104 | 0.00111 | 0.00094 | -0.348 | -0.273 |
| `clue` | **1.04383** | **0.00250** | 0.00104 | 0.00123 | 0.00092 | -0.421 | -0.270 |

Gaps are observed minus forecast points share, in percentage points, on the thirds from `base`.

| Check | `C`, reported only | `curve` | `N` | `clue` |
| --- | --- | --- | --- | --- |
| 1. Gain over `base` | Passed | Failed | Passed | Passed |
| 2. Equal-country gain | Passed | Passed | Passed | Passed |
| 3. Top gap | Failed | Failed | Failed | Failed |
| 3. Middle gap | Failed | Failed | Failed | Failed |
| 4. Gain over `curve` | | | Failed | Failed |
| 5. Every altered sample | Failed | Failed | Failed | Failed |

Condition 5 failed in every altered sample for all four, so no single match caused the result.

**How to read it.** `clue` gained 0.00344 in development and 0.00250 here, so part of the improvement carried over. It lowered log loss in each of the four seasons and in five of the eight countries. We cannot show that its extra parts beat the simpler `curve`.

The gap checks compared small numbers. `base` was already close to zero in these divisions, and every top and middle gap here is within about 1.4 standard errors of zero if matches are treated as independent. The middle check for `clue` missed by 0.003 points. We worked this out after scoring, and it does not change the result: the rule was fixed first, and the gain over `curve` fails without it.

**Reported only.**

| Group | Matches | `base` | `C` | `curve` | `N` | `clue` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Four divisions with consistent shot records | 7,490 | 1.05299 | 1.05210 | 1.05236 | 1.04907 | 1.04899 |
| Other nine | 9,898 | 1.04129 | 1.03950 | 1.03954 | 1.04008 | 1.03993 |
| 2008/09 | 4,424 | 1.03827 | 1.03860 | 1.03960 | 1.03755 | 1.03766 |
| 2009/10 | 4,248 | 1.04980 | 1.04761 | 1.04783 | 1.04776 | 1.04757 |
| 2010/11 | 4,358 | 1.04721 | 1.04507 | 1.04479 | 1.04233 | 1.04213 |
| 2011/12 | 4,358 | 1.05025 | 1.04861 | 1.04818 | 1.04835 | 1.04817 |

`N` and `clue` gain most where shots are recorded. In the other nine divisions, `C` had the lowest loss. Forecast minus observed draw rate was -0.29 points for `base` and -0.62 for `clue`, so `clue` still predicts too few draws. Leaving out one season at a time, the gain of `clue` over `base` ranged from 0.00163 to 0.00314.

**What follows.** The sealed 2012/13 to 2018/19 seasons stay closed, and rankings stay withheld. These four seasons are now development data and cannot confirm a later version. Weekly forecasting was not tested here and still needs its own published rule.

### A stronger Elo, plan of 27 December 2026

Written after tuning and before scoring. Weekly `clue` beat an Elo whose constants we had fixed by hand. [`research/elo.py`](research/elo.py) is a harder opponent: every constant is tuned, and it can also learn from shots, move faster early in the season, and treat summer carry-over, new clubs and promoted or relegated clubs separately. It updates after every match day, so it sees results sooner than the weekly model.

**Tuning.** We minimised log loss on 2002/03 to 2007/08 in all 18 divisions, with 2000/01 and 2001/02 as warm-up. No later season was used. The check in the last column tunes without one season, scores that season, and repeats for all four. Its other tuning seasons include later ones, so it guards against overfitting and is not a forecast record.

| 16,040 matches, 2004/05 to 2007/08, 13 divisions | Log loss | Tuned without the scored season |
| --- | ---: | ---: |
| Starting constants | 1.02337 | |
| Tuned, goals only | 1.02132 | 1.02177 |
| Tuned, goals and shots | 1.02060 | 1.02112 |
| Weekly `clue`, for reference | 1.01687 | |

The starting constants use a slightly different goal margin rule from the updated Elo in the [weekly benchmark](#weekly-updates-27-december-2026), which scored 1.02221 here.

**Locked settings.** Ratings are in logits. Multiply by 174 for Elo points.

| Setting | Goals only | Goals and shots |
| --- | ---: | ---: |
| `step` | 0.08481738861619564 | 0.07996048582266602 |
| `home` | 0.5725800367454654 | 0.5907452886126163 |
| `slope` | 0.7494369792006833 | 0.742571821938329 |
| `threshold` | 0.6281977827616321 | 0.6301264434621568 |
| `margin` | 0.7923849580095486 | 0.7520951315047867 |
| `early` | 0.7421376112405282 | 0.9828317608354719 |
| `carry` | 1.0492911260863862 | 1.0850514520751242 |
| `entrant` | -0.4587891803860291 | -0.47063648891748155 |
| `mover` | 0.0056202573633536874 | -0.019540078507611247 |
| `shot_step` | 0 | 0.033496845586803194 |
| `shot_home` | not used | -0.32770837428246774 |
| `shot_slope` | not used | 0.35509951014650454 |

`shot_home` is negative because it trades off against `home`, so neither should be read alone. SHA-256 of the settings file is `cc775e9f6be2381bd6c1b09398fafc6d11984f3b14d64aff5a570df4edb653e9`, and of the scoring script `64d97a3e21d7902c5e93ba3ae3027cc2f5757e1712841c1279e2a1205a206b88`.

**Main comparison.** Goals and shots Elo against weekly `clue` on the 17,388 matches of 2008/09 to 2011/12 in the 13 divisions. We have scored July forecasts there but never a weekly one. The weekly model uses the settings frozen for the July confirmation. Goals-only Elo, the starting constants, weekly `base` and July `clue` are reported beside them.

**Second comparison.** The same on the 10,206 recent matches. `clue` was partly chosen on these, so they favour it.

**How we will read it.** The SE is the largest of the season, division-season and country-season estimates.

- `clue` is clearly ahead if its gain in the main comparison is above two SE, its equal-country gain is positive, and it leads in at least three of the four seasons.
- Elo is clearly ahead if the same holds in reverse. It then replaces `clue` as the leading model.
- Anything else is unclear. We say so and prefer whichever has the lower loss only as a working choice.

Goals and shots Elo becomes the Elo opponent in the weekly test rule whatever happens here. All these seasons have been opened before, so the result is exploratory. It cannot confirm a model or release a ranking.

#### A stronger Elo, result of 27 December 2026

**Weekly `clue` is clearly ahead in the main comparison, by the rule above.** Its gain over the goals and shots Elo is 0.00397, or 4.37 SE. The equal-country gain is positive and it leads in all four seasons. On the recent matches it has the lower loss in all three seasons, but the gain is only 1.52 SE.

| Log loss | 2008/09 to 2011/12, 13 divisions | 2022/23 to 2024/25, nine divisions |
| --- | ---: | ---: |
| Matches | 17,388 | 10,206 |
| `clue`, July | 1.04383 | 1.00235 |
| Elo, starting constants | 1.03407 | 0.99398 |
| Elo, tuned on goals | 1.03378 | 0.99402 |
| `base`, weekly | 1.03259 | 0.99213 |
| Elo, tuned on goals and shots | 1.03224 | 0.98943 |
| **`clue`, weekly** | **1.02827** | **0.98654** |

| Gain of weekly `clue` (SE) | Older | Divisions better | Recent | Divisions better |
| --- | ---: | ---: | ---: | ---: |
| Over Elo, goals and shots | 0.00397 (0.00091) | 12 of 13 | 0.00289 (0.00190) | 8 of 9 |
| Over Elo, goals | 0.00551 (0.00114) | 11 of 13 | 0.00748 (0.00228) | 9 of 9 |
| Over `base`, weekly | 0.00432 (0.00127) | 11 of 13 | 0.00560 (0.00143) | 9 of 9 |

Equal-country gains over the goals and shots Elo are 0.00314 and 0.00269. By season the gain is 0.00278, 0.00388, 0.00625 and 0.00299 in the older set, and 0.00026, 0.00659 and 0.00189 in the recent one. Elo does better in Turkey and in the Bundesliga.

A separate calculation from the saved forecasts gave the same gains and errors. Removing any one match or changing its result leaves the older gain at 0.00389 or more. Repeating that for the 40 matches with the largest effect leaves it at least 4.28 SE. The recent gain falls to 0.00278 and 1.40 SE. These checks hold the forecasts fixed.

Shots explain most of what the tougher Elo gained. It beats weekly `base`, which has no shots, in both sets. The recent lead of `clue` is small enough that Elo stays a serious opponent. Nothing here confirms the weekly model or compares leagues.

### Provisional ranking, 27 December 2026

**We changed our minds about showing a ranking.** The [release rule](#release-scope-addition-25-december-2026) said that one failed release-wide check meant no rankings, and the [result](#result-the-release-check-failed-26-december-2026) said the strength estimates would stay unpublished. After seeing that result, the project owner decided to publish them as provisional, because they are the best comparison we have. The check still counts as failed and its limit has not moved. This is not a release and confirms nothing.

[`research/provisional.py`](research/provisional.py) reads the 2,000 joint draws saved by the registered run at `2fa737e`. It uses the registered estimate, rank range and 95.5% pair rule, and refits nothing. It places all nine divisions, including the six that the registered rules would have withheld. The figures are in [`site/provisional.json`](https://github.com/AaravJuneja/whole-table/blob/0096ab8a18f054d2f70c6c5dbbf4258dcc46e329/site/provisional.json).

| Division | Expected points share | 90% range | Rank range | Own checks |
| --- | ---: | --- | --- | --- |
| Premier League | 69.9% | 66.2% to 73.7% | 1 | Link removal unresolved |
| La Liga | 57.7% | 53.4% to 62.2% | 2 to 5 | Link removal unresolved |
| Serie A | 57.6% | 52.7% to 62.0% | 2 to 5 | Passed |
| Bundesliga | 56.9% | 51.9% to 61.8% | 2 to 5 | Link removal unresolved |
| Ligue 1 | 55.7% | 50.6% to 60.7% | 2 to 5 | Passed |
| Eredivisie | 41.7% | 36.4% to 47.4% | 6 to 8 | Link removal unresolved |
| Primeira Liga | 39.5% | 34.0% to 45.2% | 6 to 9 | Link removal unresolved |
| Championship | 36.8% | 30.9% to 42.6% | 6 to 9 | Passed |
| Segunda | 34.3% | 28.7% to 39.9% | 7 to 9 | Link removal unresolved |

The pair rule separates 24 of the 36 pairs, and they form three groups: the Premier League, then La Liga, Serie A, the Bundesliga and Ligue 1, then the other four. No pair inside a group is separated. Every separated pair has one side ahead in at least 99.7% of draws, and no other pair goes above 91.9%. Those shares describe the model's own uncertainty and leave out the failed check.

Weekly `clue` cannot replace this yet, because it only forecasts matches within a division. A new ranking model still needs its own registration, simulations and checks. Whatever it finds will replace this table.

### Improving the weekly model, plan of 27 December 2026

Written before fitting any of these. We want to test the best weekly model we can build, so development comes first and the test after it.

**What prompted it.** On forecasts already scored, raising weekly `clue` probabilities to the power 0.95 lowers its loss by 0.00016 on 2008/09 to 2011/12 and 0.00031 on the recent matches. It is slightly overconfident. Mixing in 20% of the goals and shots Elo gains 0.00006 and 0.00046. One explanation is that a club's strength can change only on 1 January, so autumn results stay too influential.

**Ideas, and nothing else in this round:**

| Name | Change |
| --- | --- |
| `walk3` | Strength can shift on 1 November, 1 January and 1 March, not on 1 January alone |
| `walk8` | It can shift at the start of every month from October to May |
| `daily` | Clubs are refitted before every match day, not every seven days |
| `winter` | Settings are fitted again on 1 January with the season so far |
| `mix` | 20% goals and shots Elo, 80% model, combined as a normalised geometric mean |

The walks keep the same setting and prior for the total size of the shifts and split its variance equally over the dates, so they add no settings. Everything else in `clue` is unchanged. Ideas that work alone may be combined.

**Seasons.** All are open: 2004/05 to 2007/08 and 2008/09 to 2011/12 in the 13 divisions, and 2022/23 to 2024/25 in the nine. That is 43,634 matches over 11 seasons.

**Choosing.** An idea is kept if it gains at least 0.0002 over weekly `clue` on all matches together, by more than two SE, and gains something in each of the three sets. A combination must gain at least 0.0002 more than its best part. If two are within 0.0002, the simpler one wins. Elo was tuned on 2002/03 to 2007/08, so `mix` is judged without the first set. The result is a candidate, not a confirmed model.

**The test it leads to.** The 13 divisions from 2012/13 on have never been downloaded for this project. They will be used once, under a rule published before the download. The nine divisions from 2012/13 to 2018/19 stay sealed.

#### Correction: what we had already downloaded, 27 December 2026

The paragraph above says the 13 divisions had never been downloaded for this project. That is wrong. We have no Football-Data.co.uk file for them after 2011/12, but we keep local copies of other open datasets for reference. File names show that OpenFootball and footballcsv include League One, League Two, the German and Italian second tiers and others in these seasons. The FiveThirtyEight file we hold from 2020/21 on covers other leagues too. The same copies also include sealed seasons of the nine divisions.

We searched the project's scripts for anything that reads them. The data build uses only listed files from 2020/21 on. One English cross-check reads a table of all seasons, but keeps the top two tiers from 2020/21 on. The FiveThirtyEight comparison keeps only the nine divisions in 2022/23. Apart from the earlier Elo experiments already disclosed, we found no model fitted, tuned or scored on league results from the 13 divisions after 2011/12 or from the sealed seasons.

So "sealed" means unused by these models, not absent from our disk. The test rule will say the same.

### Result: no weekly idea passed, 27 December 2026

**Weekly `clue` stays as it is.** None of the ideas met the choosing rule. Gains are over weekly `clue`, whose log loss is 1.01432 on all 43,634 matches. Higher is better.

| Idea | Gain | SE | 2004/05 to 2007/08 | 2008/09 to 2011/12 | 2022/23 to 2024/25 | Seasons better |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `walk3` | 0.00000 | 0.00010 | -0.00001 | -0.00018 | +0.00031 | 5 of 11 |
| `walk8` | -0.00004 | 0.00011 | -0.00006 | -0.00024 | +0.00032 | 6 of 11 |
| `daily` | +0.00015 | 0.00007 | -0.00001 | +0.00020 | +0.00032 | 8 of 11 |
| `winter` | +0.00002 | 0.00002 | +0.00006 | 0.00000 | 0.00000 | 8 of 11 |
| `mix`, without the first set | +0.00021 | 0.00019 | not used | +0.00006 | +0.00046 | 5 of 7 |

`daily` came closest. It is more than two SE from zero, but it is below 0.0002 and does not help the first set. `mix` gains enough, but at 1.1 SE that could be chance.

**Combinations.** Only ideas that work alone may be combined, so none qualified. We had already fitted `walk3` with `daily`, and we scored every `mix` pairing while making the table. The best two, on the seven seasons without the first set, were `walk3` with `daily` and `mix` at 0.00043 (SE 0.00029), and `daily` with `mix` at 0.00039 (SE 0.00019). The second gains 0.00018 over `mix` alone, below the 0.0002 a combination needs. We are not adopting either.

**What it means.** The explanation we offered was that strength can only change on 1 January. Allowing more dates helped the recent seasons and hurt 2008/09 to 2011/12, so these results do not support it as a general fix. The next step is the test described above, with weekly `clue` unchanged.

### Commit IDs changed, 27 December 2026

We changed the project's licence and removed the old licence text from the Git history. That gave ten commits from 27 December new IDs. Their dates, messages and every other file are the same. Earlier commits did not change.

| Old ID | New ID | Commit |
| --- | --- | --- |
| `a612518` | `91fc4e3` | record the last July feature |
| `4d5ed50` | `5cb8961` | correct the confirmation count |
| `2e9f00d` | `8a767b0` | register the July confirmation rule |
| `e298728` | `2a0f03a` | publish the freeze |
| `98da7e6` | `8e47e26` | publish the locked July forecasts |
| `2ee36ee` | `4b85c39` | publish the failed July confirmation |
| `f3fb441` | `17f751f` | explain how to run the site and model |
| `460b857` | `30097dc` | publish the stronger Elo plan |
| `d251dd6` | `02f4611` | publish the provisional ranking |
| `05942be` | `81f11dd` | plan the weekly model improvements |

The published SHA-256 digests cover file contents, so they are unaffected. We kept a private copy of the old history.

### Running the simulations

The numerical simulation and placement checks come first. The forecast runner and exact definitions of its uncertainty and calibration resampling must be recorded before opening the held-out outcomes. The formal S0 command is:

```sh
uv run --with-requirements requirements-nuts.txt --python 3.13 \
  python -m model.simulate S0 .pilot-local/europe-history/registered-hmc-20261226-network-v4/S0
```

If it stops, run the same command with `--resume` added.

Before creating output, a formal run checks for a clean source tree, the pinned Python and JAX packages, JAX float64, and three physical cores per worker. It needs `gcc` with OpenMP and glibc's `libmvec`, and compiles the kernel on first use. Formal runs use at most two worker processes with the `spawn` start method. Formal S2 and S3 require `--s0-run <directory>`. The runner then checks the S0 solver, software, seed, inputs and divisions, requires the same `model/` tree, records hashes of the S0 files, requires all 300 ordered world rows, checks each successful row against the registered diagnostics, permits at most three failures, and recomputes every S0 gate from the rows. Run them only if the complete S0 run passes:

```sh
python -m model.simulate S2 .pilot-local/europe-history/registered-hmc-20261226-network-v4/S2 --s0-run .pilot-local/europe-history/registered-hmc-20261226-network-v4/S0
python -m model.simulate S3 .pilot-local/europe-history/registered-hmc-20261226-network-v4/S3 --s0-run .pilot-local/europe-history/registered-hmc-20261226-network-v4/S0
```

Use the same `uv run` prefix as for S0. The output contains synthetic diagnostics only.

### Weekly confirmation, final rule of 28 December 2026

#### Question

Does weekly `clue` forecast matches within a division better than a simpler weekly model, its own July forecasts and a strong Elo, in division-seasons where, as far as our search shows, no model here has been scored?

A pass reads: "Weekly `clue` cleared the registered retrospective test against the three named opponents on these matches." It does not prove live accuracy, says nothing about strength between leagues and releases no ranking.

Anything else is a failure, including beating all three opponents but missing condition 6. We would report which conditions held, but would not call weekly `clue` confirmed. Once scored, these seasons are development data and cannot confirm any later version.

#### What we had already seen

No Football-Data.co.uk file for these 13 divisions after 2011/12 has been downloaded. Copies of other open datasets on our disk include results for some of them. We searched the project's scripts and found no model fitted, tuned or scored on those league results. 2022/23 to 2025/26 in nine other divisions were seen during development, so those seasons are not new to us even though these divisions are. See the [correction of 27 December](#correction-what-we-had-already-downloaded-27-december-2026).

#### Data

- E2, E3, EC, SC0, SC1, SC2, SC3, D2, I2, F2, B1, T1 and G1 from Football-Data.co.uk.
- **Scored:** 2012/13 to 2018/19 and 2022/23 to 2025/26, 11 seasons.
- **History only:** 2008/09 to 2011/12, already held, and 2019/20 to 2021/22, the pandemic and the reopening after it. This was settled before download. 2021/22 will not be added later to settle a close result.
- **No other division is used.** E0, E1, D1, I1 and F1 from 2012/13 to 2018/19 are sealed for the later test between leagues, and training on them would open them.
- Each of the 182 files (13 divisions, 14 seasons) is downloaded by its own address. Season zips are not used, because they contain sealed divisions.

#### Forecasts

| Name | What it is | Role |
| --- | --- | --- |
| Weekly `clue` | July settings, club strengths refitted every seven days from 1 July | The only candidate |
| Weekly `base` | The same with the `base` version | Opponent |
| July `clue` | The same settings and integration, with no result from the season | Opponent |
| Goals and shots Elo | Retuned for these 13 divisions, updated after every match day | Opponent |
| Earlier goals and shots Elo | The settings published before, tuned with 18 divisions | Reported, decides nothing |

- Weekly `base` and both `clue` forecasts learn from the four seasons before. Settings are fitted once per season, before its first match. Elo runs once from 2008/09 to the end and is the exception.
- `clue` remembers a club seen in the four seasons. `base` remembers only the previous season. Elo remembers every season since 2008/09.
- **Why Elo was retuned.** Without the five divisions above, the locked Elo treats clubs relegated into E2, D2, I2 and F2 as weak newcomers. That made it 0.0011 worse on 2008/09 to 2011/12 in development, over a quarter of the lead we had measured. The new version gives newcomers to those four divisions their own entry level. It was tuned on 2002/03 to 2007/08 only. This changes our published plan, which named the earlier settings as the opponent. We chose the separate entry level after seeing the earlier Elo's results on 2008/09 to 2011/12. The earlier version is still reported.
- Blends, daily refits and extra shift dates are not tested, because the last round did not support them.

#### Passing

Gain is the opponent's log loss minus that of weekly `clue`, match by match. All of these must hold.

Against **each** of the three opponents:

1. **Size:** the gain over all matches is at least 0.0005.
2. **Not luck:** the one-sided 95% lower bound from the 11 season means (t, 10 degrees of freedom, seasons weighted equally) is above zero.
3. **Not one country's weight:** the gain with the eight countries weighted equally is above zero.
4. **Not one season:** the gain is still at least 0.0005 after leaving out any one season.
5. **Not one match:** 1 and 3 still hold after removing any one match, and after changing any one result to either alternative, with the forecasts held fixed.

And for weekly `clue` itself:

6. **Accurate on average:** sort the locked forecasts into thirds by the home side's expected share of points. Observed minus forecast share must be within 2 percentage points in each third, and forecast minus observed draw rate within 1.5 points. The thirds are formed once, over all scored matches. Each error is worked out per season, and the 11 values are averaged equally. Its 90% interval uses the same t method as condition 2 and must lie wholly inside the limit. An interval across the limit means unclear, which does not pass.

The bound in 2 is approximate, because neighbouring seasons share history. Beating all three opponents needs no correction for multiple tests, but the individual intervals are not simultaneous.

**Chance of passing.** We drew 11 seasons like the rehearsal's four, letting gains vary between seasons with an SD of at least 0.0023, the figure from seven development seasons. If the rehearsal's averages were exactly right, conditions 1, 2 and 4 would pass together 99% of the time and condition 6 94%. With true gains a quarter smaller, the first figure is 90%, and at half the size it is 52%. Four seasons cannot fix those averages. Allowing for that, conditions 1, 2 and 4 pass about 87% of the time and condition 6 about 60% to 75%, using our development seasons. Overall we expect somewhere between an even chance and two in three. Condition 6 is the likeliest to fail, because weekly `clue` gives strong home sides too much. Condition 5 is not simulated.

**Also reported, deciding nothing:** the standard errors clustered by division-season, country-season and season, gains by season, country and division, 2012/13 to 2016/17 and 2017/18 onwards separately (Football-Data.co.uk has shots for all these divisions only from 2017/18), and calibration of every forecast.

#### Steps

1. **Rehearse** on 2008/09 to 2011/12 with the same code. It checks the procedure and tells us what leaving out five divisions costs. It cannot change the candidate, opponents or limits.
2. **Publish** this rule and the code.
3. **Download** once, each file by its own address. The code refuses to start until the hash of all the test's code is in this file on `main`, and stops at a file holding any other division.
4. **Audit.** A script prints counts, dates, shot coverage and club names, never scores. An empty file, a missing column, an unreadable value or two overlapping seasons in one country stops it. Fixes to reading the files and to club names are allowed only here, from names and public club records. If the code changed, we rehearse again and publish the reason and new hashes. We then publish the hashes of all 234 files, the list of joined names and the exact match counts. After that nothing changes.
5. **Prepare** and publish the digest.
6. **Lock.** Every `clue` and `base` update runs in its own process with no network. It receives the earlier seasons, results from before its update day, that week's fixtures without results, and the season's club list. Publish the digest of all forecasts.
7. **Score** everything once. Publish either way.

#### Rules for the data

- All 182 files are required. If one cannot be downloaded, the test does not start. A file with fewer matches than its format suggests is used as it stands, and the audit lists it. No division or season is dropped after download.
- Every league row in a file counts, including split rounds and play-offs.
- Rows missing a club or a full-time score are left out and counted.
- Matches of a club whose first match in that division-season is after 31 December are left out and counted.
- 2019/20 may finish by 31 August 2020. Every other season runs from 1 July to 30 June.
- Awarded matches cannot be told apart in this source, so they stay.
- A repeated fixture or a club in two divisions in one season stops the run until it is resolved in the audit.

#### Failures

- An interrupted step continues at the first unsealed forecast with the same code and inputs.
- Before scoring starts, an error in running the steps may be fixed if nobody has seen a result from these seasons. We publish the reason and the new code hash first. Files, club names, matches, models, settings, limits and scoring cannot change. Forecasts already sealed must be reproduced to within 0.000001, and sealed failures stay failures.
- A numerical failure is sealed and never retried. If any forecast needed for the decision fails, no result is read, and we publish that the test could not be evaluated. The seasons then remain unused.
- After scoring starts, only an identical rerun is allowed, and only if no result has been seen. Any other error ends the test without a decision.

#### Limits

Forecasts use the final club lists and the dates on which matches were really played. Updates fall on the weekday of 1 July, so in some seasons Sunday forecasts include Saturday's results. Elo always uses results up to the day before, which favours Elo.

#### Rehearsal

Run on 28 December 2026 with the code below, on seasons that were already open, so it is not evidence.

- **Same forecasts as before.** With all 18 divisions and the saved July settings, the new code reproduced every saved weekly forecast for 2008/09 to 2011/12 to within 2e-14.
- **Complete.** 17,388 matches, 368 forecast files plus eight settings files, no numerical failures. After the last reviews we added the download step and stricter checks, and ran it again with identical forecasts and results. We also ran every real step after the download on 2008/09 and 2009/10.

| Forecast | Log loss | Lead of weekly `clue` | Lower bound | Equal countries |
| --- | --- | --- | --- | --- |
| Weekly `clue` | 1.02901 | | | |
| Elo, retuned | 1.03200 | 0.00299 | 0.00152 | 0.00206 |
| Weekly `base` | 1.03331 | 0.00430 | 0.00122 | 0.00293 |
| Elo, earlier settings | 1.03333 | 0.00432 | 0.00263 | 0.00329 |
| July `clue` | 1.04626 | 0.01725 | 0.01273 | 0.01487 |

- **It would not have passed.** Weekly `clue` met conditions 1 to 5 against all three opponents and missed condition 6. In the top third its error was -1.02 points, with an interval of -2.11 to 0.07 against a limit of 2. Eleven seasons should give a narrower interval, but they will not remove a real bias, and earlier seasons lean the same way. The limits were committed before this rehearsal, and we are not changing them or the model because of it.
- **The lead over Elo is uneven.** It comes from Scotland, France, Italy and England. Elo was better in Belgium, Germany, Greece and Turkey, by 0.0006 to 0.0014, and in five of the 13 divisions. The lead was smaller where shots were recorded, 0.0022 against 0.0036, and Football-Data.co.uk has shots for every division from 2017/18.
- **Retuning helped Elo** by 0.0013, and leaves it slightly stronger on these matches than the version tuned and run with 18 divisions (1.03200 against 1.03224).
- **Cost of leaving out five divisions.** Loss rose by 0.00074 for weekly `clue`, 0.00072 for weekly `base` and 0.00109 for the earlier Elo. It rose by 0.00243 for July `clue`, part of which may come from the change of integration method.

#### Digests

The code is [`research/confirm.py`](https://github.com/AaravJuneja/whole-table/blob/ecaba460be9d2206cb3c8bb36b9a5011f188c623/research/confirm.py) at commit `ecaba460be9d2206cb3c8bb36b9a5011f188c623`. Each step runs as `OPENBLAS_NUM_THREADS=2 uv run --no-project --with-requirements requirements-nuts.txt --python 3.13 python -m research.confirm <step> [digest] --jobs 3`.

| What | SHA-256 |
| --- | --- |
| All the test's code, checked before any download | `3faaceaf733189015c78341cf0023e33ace69a62fc7ab2dc87588dd80daf942d` |
| `research/confirm.py` | `e12979127dac558b9e7533df8669ac6e5729caed249343f253db1c262b141d3c` |
| `research/elo.py` | `cc41626b8039d91d659b6374396efb978d74a8fc5531bc97737e4afa97f52034` |
| `research/elo.json` | `d8ddfac22ec91658a8c1f558a68fb31a37ca64910f77c1c34202ceb40f88396d` |
| Rehearsal, locked forecasts | `619fceae540774e90b0fff945a27cee685dd0c5cb6c25ab75f6e0d8165de9b2d` |
| Rehearsal, results | `08e9dbc5a06b8a951f94b25c565d558cef659e049001b1c8beb61878539296e5` |

#### Changes made while reading the files

**28 December 2026, during the download.** It stopped at Turkey 2013/14 (`T1-1314.csv`). The file has 306 rows for the division, and one more that holds a single betting value and no division, date, clubs or goals. We looked only at which cells were filled. Rows like that are now ignored. The downloader also keeps going after an odd file and lists them all at the end, instead of stopping at the first. It had saved 24 files by then.

We rehearsed again, with identical forecasts and results. The new code is at commit `6c1719d92f55fccf8c7b5e1cbd712ea706e5d57f`:

| What | SHA-256 |
| --- | --- |
| All the test's code | `691f68ff4f2671b9f88d25e82829d53fbcc39fcee9d8ca4a900968b2fc259772` |
| `research/confirm.py` | `53c3c43a77b433211c5c8faabdea93c4a1d4128c7a7907d85609fe22704dece9` |
| Rehearsal, locked forecasts | `5b936f71a0f5342fc9046b55f8f4792551f8e25093e5d5824d43341eb3db1c40` |

**28 December 2026, after the audit.** Five clubs appear under two names in the files. We joined them after checking each on Wikipedia, before reading any score:

| In the files | Joined to |
| --- | --- |
| Telford United | AFC Telford United |
| FC Edinburgh | Edinburgh City |
| Mouscron-Peruwelz | Mouscron |
| OFI Crete | OFI |
| Osmanlispor | Ankaraspor |

The Mouscron of 2008/09 was an older club that went bankrupt. The source gives both the same name, so they stay together. No forecast window covers both, except that Elo starts from 2008/09. Clubs that only look alike stay separate, such as Gaziantep and Gaziantepspor.

We rehearsed again, with identical forecasts and results. The code is at commit `7c4229320cb7e38cfa28c0c7fe7fd7093bfbfdcd`:

| What | SHA-256 |
| --- | --- |
| All the test's code | `0784eefcbb43c1b0feac94e38e3186cea9c5bc2edbe57aa886f4f3335bf27192` |
| `research/confirm.py` | `3330f26506f333535e065eaa00ec858ddffd2ab32d84bcc999630c962f20730d` |
| Rehearsal, locked forecasts | `bcc4f0f39877eab0cc3a83481c0e2b4e259f82a02098f54c71db6f086d91a485` |

**Correction about shots.** The rule says Football-Data.co.uk has shots for all these divisions from 2017/18. It has none for the English fifth tier (EC) from 2016/17 onwards. The other 12 have them from 2017/18, apart from a few matches. This changes no forecast rule: matches without shots are forecast from goals, as before.

#### Frozen files and match counts

All 182 files downloaded. Nothing below changes from here.

- **Freeze digest:** `b3ad77dff43a2e4ea67345cccb5d204d11028adc26b29b1dd16c2628f111274f`
- **Files:** the hashes of all 234 are in [`research/weekly-confirmation.sha256`](research/weekly-confirmation.sha256).
- **History only:** 29,581 matches.
- **Scored:** 47,886 matches.

| Division | Scored | Division | Scored |
| --- | --- | --- | --- |
| E2 | 6,072 | D2 | 3,366 |
| E3 | 6,072 | I2 | 4,634 |
| EC | 6,072 | F2 | 4,030 |
| SC0 | 2,508 | B1 | 2,921 |
| SC1 | 1,980 | T1 | 3,512 |
| SC2 | 1,980 | G1 | 2,759 |
| SC3 | 1,980 | | |

One row without a full-time score is left out in each of F2 2025/26, G1 2014/15 and G1 2018/19. No club was left out for joining after 31 December.

**Prepared, 28 December 2026.** Digest: `f04a0a143d3ef36ec7bae8797f51ce22fa9d38199e5c7c0cf60c9910ec8f1de2`

**Locked, 28 December 2026.** Digest of every forecast: `313373a31001b55f3ff2afc7f3da22b24e6f2c83d9ea068ba711b7ab4683ffd8`. The 1045 forecast and settings files were sealed before any result was read for scoring.

#### Result: passed, 28 December 2026

**Weekly `clue` met every condition against all three opponents, on 47,886 matches.** It cleared the registered retrospective test against the three named opponents on these matches. This doesn't prove live accuracy, says nothing about strength between leagues and releases no ranking.

Lower log loss is better. The lead is the opponent's loss minus that of weekly `clue`.

| Forecast | Log loss | Lead of weekly `clue` | Lower bound | Equal countries | Worst season left out |
| --- | --- | --- | --- | --- | --- |
| Weekly `clue` | 1.02910 | | | | |
| Elo, retuned | 1.03318 | 0.00408 | 0.00311 | 0.00293 | 0.00376 |
| Weekly `base` | 1.03519 | 0.00608 | 0.00437 | 0.00620 | 0.00548 |
| July `clue` | 1.04788 | 0.01878 | 0.01585 | 0.01785 | 0.01776 |
| Elo, earlier settings (decides nothing) | 1.03462 | 0.00551 | 0.00438 | 0.00394 | 0.00511 |

The leads had to be at least 0.0005. No single match, removed or changed, came close to altering the outcome. Weekly `clue` was ahead of all three opponents in each of the 11 seasons.

**Accuracy, condition 6.** Observed minus forecast home share, and forecast minus observed draw rate, in percentage points:

| Group | Error | 90% interval | Limit |
| --- | --- | --- | --- |
| Weakest home sides | 0.79 | 0.22 to 1.36 | 2 |
| Middle | -0.56 | -1.10 to -0.01 | 2 |
| Strongest home sides | -0.86 | -1.41 to -0.30 | 2 |
| Draws | -0.44 | -0.70 to -0.19 | 1.5 |

**What it still gets wrong**

- **Small biases are likely.** Every approximate interval above leaves out zero. It seems to give strong home sides slightly too much, weak ones slightly too little, and to forecast slightly too few draws. They are inside the limits, not absent.
- **Elo was better in two countries,** Belgium by 0.0017 and Turkey by 0.0023, and in the Scottish top division by 0.0011. The lead over Elo was largest in Scotland's third and fourth tiers.
- **Weekly `base` was better calibrated,** with smaller errors in the weakest and strongest thirds and on draws, although its log loss was worse.
- **The lead is modest.** Even the best forecast here is a small improvement in log loss over the retuned Elo.

**Before and after shots.** Over 2012/13 to 2016/17 the lead over Elo was 0.0042, and from 2017/18 it was 0.0040.

**Standard errors of the lead over Elo:** 0.00058 clustered by division-season, 0.00060 by country-season and 0.00054 by season.

**Check.** All 1,045 files sealed with no failure, and scoring ran once. A separate script then read the raw files again and reproduced the losses, leads, lower bounds, equal-country leads, seasons left out and accuracy figures. It didn't repeat the single-match condition.

SHA-256 of the full results: `17f482dcce13410ead082ebf5f4c060da0abc88ab6f8ca44e0ef80f249e31780`. These seasons are now development data and can't confirm a later version.

#### Clarifications after review, 28 December 2026

Two reviewers checked the result. No forecast, score or decision changed.

- **Single matches.** A second independent recalculation also covered condition 5, with all 143,658 removals and changed results per opponent. The smallest leads were 0.00404 over all matches and 0.00285 with countries weighted equally, both against Elo.
- **Wording.** The result above first said the small biases "are real" and called the opponent "a simple Elo". The intervals are approximate, and the opponent was the retuned Elo.
- **A club we treated as one.** Kerkyra merged with Kassiopi [in July 2013](https://en.wikipedia.org/wiki/PAE_Kerkyra). Our files use one name, so forecasts from 2014/15 carry over the older club's record. The name appears in 94 scored matches from then on, out of 47,886. We didn't measure the effect of splitting them.
- **What was published when.** The digest of all forecasts was public before scoring. The 1,045 files themselves stayed on our computer, so the record can't prove what anyone had seen.

### Forecasts before kickoff, rule of 28 December 2026

#### Question

Do weekly `clue` forecasts, published before kickoff, beat a strong Elo and weekly `base` on league matches nobody has played yet?

A pass reads: "Weekly `clue` beat both named opponents over the first 8,000 matches that counted, at least 90% of them forecast before kickoff." It says nothing about strength between leagues.

#### What we already know

- Weekly `clue` [passed a one-time test](#result-passed-28-december-2026) on past seasons of 13 of these divisions. It led Elo by 0.0041 and `base` by 0.0061.
- This is the same kind of model fitted to 22 divisions, so its settings differ from the version that passed.
- Files with 2026/27 results have been on our computer since 25 December 2026. We did not use them to choose this rule, the model or its opponents. When this rule is public, they become training data for the live forecasts.

#### Matches

- 22 divisions: E0, E1, E2, E3, EC, SC0, SC1, SC2, SC3, D1, D2, SP1, SP2, I1, I2, F1, F2, P1, N1, B1, T1 and G1. The site shows our nine leagues. All 22 count, because nine alone would need over two seasons to decide.
- A match counts if Football-Data.co.uk's results files list it in one of these divisions with a full-time score and a kickoff from 1 January 2027, 00:00 UTC. That includes split rounds, play-offs and awarded scores where the source lists them.
- Upcoming matches come from its fixture list. Its times are UK times.
- **A match we miss still counts, with a lead of zero.** That covers a late forecast, a match missing from the list and a computer that was switched off. We never fill one in afterwards.

#### Forecasts

| Name | What it is | Results it uses |
| --- | --- | --- |
| Weekly `clue` | The candidate | From before the match's week began. Weeks run from 1 July |
| Weekly `base` | Opponent, a simpler weekly model | The same |
| Elo | Opponent, goals and shots, `elo` settings in `elo.json` | From before the match day |

- Each uses only the results we hold when the forecast is made.
- Settings for both weekly models are fitted once a season, from the four seasons before. For 2026/27 that is 2022/23 to 2025/26. Elo starts in 2020/21 and keeps its settings. We compared three versions of Elo on 2022/23 to 2025/26, seasons we had already seen. This one had the lowest log loss: 1.01001, against 1.01004 with a separate entry level for relegated clubs and 1.01094 for `elo_18`.
- A forecast belongs to a division, home club, away club and listed date. The first one signed in time counts if the match is played within seven days of that date, by the date in the results file. If it moves further, it gets a new forecast when it is listed again. Only dates decide this, never results. One forecast counts for one result.
- Before a season's first forecast we publish every division's club list, the settings and the hashes of the files they came from. For 2026/27 the lists come from the clubs that have already played. Later ones come from the competitions. A club that changes its name keeps its history, and a new club starts as a newcomer. A name we don't recognise blocks only that club's matches until we match it from public club records.
- A correction in the source reaches later forecasts only.

#### Proof of time

Each batch holds all three forecasts for its matches. It is one file on the public [`forecasts`](https://github.com/AaravJuneja/whole-table/tree/forecasts) branch, with a number and the hash of the batch before it. When it is pushed, a GitHub workflow signs it and [Sigstore's](https://www.sigstore.dev) public log records the time.

A forecast counts only if that time is at least 10 minutes before both the listed kickoff and the kickoff in the results file, to the second. Our own clock and commit dates never count. A match with no kickoff time in the results file is a miss. A copy of the signature is saved beside the batch, and anyone can check it with `gh attestation verify`.

There is one record. The hash of its first batch will be added here as soon as it is signed. Forecasts published anywhere else don't count. On 27 December 2026 (UTC) we also signed invented fixtures on a test branch, to rehearse. They aren't part of the record.

Results come from Football-Data.co.uk, whose files we can't share. Each batch lists the hashes of the files it used. The scoring code is public, so anyone can check our verdict with results from another source.

#### Deciding

We decide once, on the first 8,000 matches that count, in order of kickoff, then division, home club and away club. We wait until the last of them is at least 30 days old. Then we publish the list of matches and the hashes of the results files, and score it. Later corrections don't reopen the decision. We expect that between January and April 2028.

All of these must hold:

1. **Size:** weekly `clue` leads each opponent by at least 0.0005 in average log loss per match, counting missed matches as zero.
2. **Not luck:** the one-sided 95% lower bound of each lead is above zero.
3. **Coverage:** at least 90% of the matches have a valid forecast.
4. **No clear bias:** sort the valid forecasts into thirds by the home side's expected points share, where a win is 1 and a draw is half. For each third, take the 90% interval for the average gap between forecast and result. The test fails if any lies wholly more than 2 percentage points from zero, or if the one for the draw rate lies wholly more than 1.5 points from zero.

Bounds and intervals treat each week, Wednesday to Tuesday in UTC, as one cluster. The variance is the larger of the weekly estimate and one that also allows for carry-over across four weeks. They use a t distribution with one degree of freedom fewer than the number of weeks, and are approximate.

**Condition 4 is weaker than in the past test,** which needed every interval to lie wholly inside its limit. With 8,000 matches the intervals are too wide for that. We tried both versions on ten overlapping blocks of 8,000 matches from the finished test. The version above passed in nine. The stricter one passed in none, even though the model met those limits over all 47,886 matches. So a pass here won't show that the forecasts are accurate on average, and we will publish all four intervals.

If the true lead over Elo is as large as in the past test, condition 2 has about a 90% chance against Elo alone. At half that lead it is about 43%. The ten blocks overlap and come from seasons we had already scored, so they don't tell us the chance of passing.

Anything short of all four conditions is a failure, and we publish it. The record may continue, but these matches can't be used for a second decision. Until then the site shows how many matches have been played, not who is ahead.

#### Changes and failures

- A failed run publishes nothing. Its matches are missed if they kick off first.
- The yearly refit and new club lists are part of this rule. Any other change to a model, setting or opponent starts a new record from zero, and the old one stays public.
- A fix to how files are read or how the job runs may continue the record if the inputs, forecasts and scoring stay as described here. We note it here and publish the new code hashes. If the source changes its format, we stop until we can read it.

#### The season so far

We won't score 2026/27 matches that kicked off before 1 January 2027 until the decision above is published. They can't change anything in this rule.

#### Code

The code is [`research/live.py`](https://github.com/AaravJuneja/whole-table/blob/2a813c9c15ca8c777a9924d80fda4b29d3c4f3f7/research/live.py) at commit `2a813c9c15ca8c777a9924d80fda4b29d3c4f3f7`. These files decide the forecasts and the score:

| File | SHA-256 |
| --- | --- |
| `model/inputs.py` | `eea49aa90cd3fea3b1de4ac2362eb3fddf1bb3096569ab90970a78c6b047053a` |
| `model/strength.py` | `955d6a2e13a859c3281d735350349fbd81267d3c74391a0cf4421bf06fc349b9` |
| `research/confirm.py` | `3330f26506f333535e065eaa00ec858ddffd2ab32d84bcc999630c962f20730d` |
| `research/domestic.py` | `af065ab5cf0b922943d1db4762267907657a5672d179feecc403dd6dfe07b3e0` |
| `research/elo.json` | `d8ddfac22ec91658a8c1f558a68fb31a37ca64910f77c1c34202ceb40f88396d` |
| `research/elo.py` | `42ffd6c1a54d4c5fbcc89f40754716fdcf2573e88275808b0b90504b5a509a0a` |
| `research/fresh.py` | `db4a47d9d384daad559b7486f6c757aacf8369a840854aa9c70ddca4eb51aba9` |
| `research/live.py` | `81a9c8ef41c40e618a9b52fdec176ccbb005a2bd994596ef34a8214c22e6718c` |
| `research/weekly.py` | `7eef118094a0c71ea993952fd83f44a2a52707494b8720b350f8e25f913b5cf0` |
| `requirements-nuts.txt` | `fd2659c6485a2bc274b8991bcf76322f98b9f1d0ba836defb4cf6b6e67a1960a` |

Before publishing this rule we ran every step on an invented season, last season's results moved forward a year. The weekly forecasts matched the code that passed the past test to within 0.00000001.

#### Change before the first forecast, 28 December 2026

The first season file treated two clubs as newcomers that had only changed their names in 2022. [Waasland-Beveren became SK Beveren](https://sporza.be/nl/2022/06/07/historisch-akkoord-waasland-beveren-wordt-weer-sk-beveren~1654585486738) and Büyükşehir Belediye Erzurumspor, "Erzurum BB" in the files, [became Erzurumspor](https://en.wikipedia.org/wiki/Erzurumspor_F.K.). The rule says a renamed club keeps its history, so we joined them. We found this from the club lists alone, before any forecast was made, and published the season file again.

Only Elo changes. Both clubs were last in these divisions in 2020/21, before the weekly models' four seasons begin.

The code is now at commit `fdfe6e42ed7ad5dbc6dcbfd909abdd710c149d04`, and `research/live.py` has the SHA-256 `d797b0ded8805135317335ed1f800fa0c4f1a8c04cf49ce73cf5e504927c2dd2`. The other files are unchanged.

#### First batch, 27 December 2026, 22:36 UTC

The record begins with [batch 1](https://github.com/AaravJuneja/whole-table/blob/forecasts/batches/0001.json), 15 matches in the National League and Portugal. Its SHA-256 is `c36d521c59c9f781051fd34d663ccdd6d5581d8a0d54363e9dd4a20c35f0b400`. These matches kick off before 1 January 2027, so they don't count towards the test.

#### Fixes before counting starts, 28 December 2026

An outside review found three places where `research/live.py` didn't do what this rule says. No match had counted yet. The forecasts, models, settings and pass conditions are unchanged.

- **A result with no kickoff time is now always a miss.** The code read a missing time as midnight, so a forecast could have counted. When we order the first 8,000 matches, such a match still counts as the start of its day in UK time. It settles 30 days after that day ends.
- **Only the public log's time proves when a forecast was signed.** The code would also have accepted another verified timestamp.
- **A failure can always be published.** With too little data for an interval, the code couldn't save the decision. It now leaves those bounds empty.

The code is now at commit `95c86fef9919430ecc91171a3b8756881d285e69`, and `research/live.py` has the SHA-256 `c209db4db8168ae97d34d845b04e60fa677d24ad19ffd95e8502c04f6480b4b1`. The other files are unchanged. The `forecasts` branch lists every hash in [`code/0003.json`](https://github.com/AaravJuneja/whole-table/blob/forecasts/code/0003.json).

### Provisional ranking for 2025/26, plan of 28 December 2026

Written before fitting. The site shows a [provisional ranking for 2024/25](#provisional-ranking-27-december-2026). We want the same table for 2025/26, the latest full season.

**The method is the same.** We keep the registered model, its priors, sampler settings and limits, and all matches from 2020/21. We add the 2025/26 matches and estimate every division's strength in 2025/26. [`research/season.py`](research/season.py) runs it and nothing in `model/` changes.

**This isn't a new test.** The model already failed its league thirds check, and we have seen the 2025/26 results in earlier experiments. The table is provisional for the same reason as the first one. We will publish it whatever order it gives, unless the full fit fails the sampler limits.

**Matches.** The 19,381 used for 2024/25, plus 3,948 from 2025/26:

| Matches | Count | Checked against |
| --- | ---: | --- |
| League matches in the nine divisions | 3,377 | Football-Data.co.uk: every result agrees |
| UEFA matches from the league phase on | 531 | Our earlier list for all 379 matches of our clubs, OpenFootball for all 189 Champions League matches, and the final league-phase tables. No differences |
| Domestic cup matches between tiers | 40 | The list already used in the [2025/26 forecast check](#result-the-release-check-failed-26-december-2026) |

Nantes versus Toulouse never finished, so it stays out. UEFA scores are after 90 minutes and come from Wikipedia. As before, matches between two outside clubs count and qualifying rounds don't. Outside clubs playing in another country because of war have no home advantage. The input manifest is `bfad7696d6ee9e5e4b0c370972faf49954dff0fda2cec425e2c2376924e13c46`.

**Checks.** Each division gets the same three checks on its own place as before: starting strength, direct links and link removal. We skip the comparison that added qualifying rounds, because it never affected a decision. We don't repeat the simulations or forecast checks, so the site keeps showing the ones from 2022/23 to 2024/25 with their dates.

#### Result, 28 December 2026

The full fit and all 44 check fits met the sampler limits, so we publish the table as planned.

| Division | Expected points share | 90% range | Possible rank | Checks on its own place | 2024/25 |
| --- | ---: | ---: | --- | --- | ---: |
| Premier League | 70.5% | 67.1% to 73.8% | 1st | All pass | 69.9% |
| Bundesliga | 57.1% | 52.6% to 61.5% | 2nd to 5th | Link removal open | 56.9% |
| La Liga | 56.4% | 52.2% to 60.1% | 2nd to 5th | All pass | 57.7% |
| Serie A | 55.7% | 51.0% to 60.2% | 2nd to 5th | All pass | 57.6% |
| Ligue 1 | 54.5% | 49.5% to 59.3% | 2nd to 5th | All pass | 55.7% |
| Championship | 41.6% | 36.5% to 46.9% | 6th to 9th | All pass | 36.8% |
| Primeira Liga | 40.0% | 35.0% to 45.2% | 6th to 9th | All pass | 39.5% |
| Eredivisie | 37.2% | 32.1% to 42.7% | 6th to 9th | All pass | 41.7% |
| Segunda | 36.7% | 31.7% to 42.1% | 6th to 9th | Link removal open | 34.3% |

- **24 of the 36 pairs are separated.** The three groups are the same as in 2024/25: the Premier League, the next four, and the last four. No order inside a group is clear.
- **Seven divisions clear all three checks,** against three in 2024/25. Link removal stays open for the Bundesliga and Segunda. Without its most linked clubs, the Bundesliga moves by 1.63 standard deviations, but simulation error means it could be more than the limit of 3. Without La Liga's most linked clubs, Segunda moves by 17 Elo points. That's over the 10 points we allow when a cut doesn't measurably lower precision.
- **We tested no change between seasons.** The two tables share 2020/21 to 2024/25, and each division's two 90% ranges overlap.

**One date is wrong in the input.** Rijeka v Sparta Prague started on 23 October 2025 and finished on 24 October. Our rule uses the day a match ends, but the list says 23 October. The 1-0 result is right. Changing the date only reorders the matches, so the model would see the same information. We kept these fits and will use the right date from the next season's list on.

The table is still provisional, because the model failed its league thirds check. The export is [`site/season-2025.json`](https://github.com/AaravJuneja/whole-table/blob/0096ab8a18f054d2f70c6c5dbbf4258dcc46e329/site/season-2025.json) as it was then, SHA-256 `df11c26b73b47e3ec74b4417d569bcc911d6fd1104cc1026ca50bcaa3b5b7282`. The full fit used the model at commit `08f5d64141efa70cc7fc20f1f3c13d3ef0281b63`.

### Provisional ranking for 2026/27 so far, plan of 28 December 2026

Written before fitting. The site shows [2025/26](#provisional-ranking-for-202526-plan-of-28-december-2026) as the latest full season. We also want a table for the season being played now.

**The method is the same.** We keep the registered model, its priors, sampler settings and limits, and all matches from 2020/21. We add the 2026/27 matches up to 22 December 2026 and estimate every division's strength in 2026/27, with this season's clubs. [`research/season.py`](research/season.py) runs it and nothing in `model/` changes.

**This isn't a new test, and it isn't a forecast of the final table.** The model already failed its league thirds check, and we have seen these results. The season is under halfway in every division, so the table can still move. We will publish it whatever order it gives, unless the full fit fails the sampler limits.

**It says nothing about the [live forecasts](#forecasts-before-kickoff-rule-of-28-december-2026).** Those come from another model. We don't score them here, and matches played before 1 January 2027 never count towards that test.

**Matches.** The 23,329 used for 2025/26, plus 1,839 from 2026/27:

| Matches | Count | Checked against |
| --- | ---: | --- |
| League matches in the nine divisions | 1,502 | Football-Data.co.uk's results against the results grids on Wikipedia. We checked every difference elsewhere, and Football-Data was right each time |
| UEFA matches from the league phase on | 324 | Wikipedia's results against its league tables for all 108 clubs, and OpenLigaDB |
| Domestic cup matches between tiers | 13 | Wikipedia: 11 in the EFL Cup and 2 in the Copa del Rey |

UEFA scores are after 90 minutes. As before, matches between two outside clubs count and qualifying rounds don't. A home match moved to another country has no home advantage. This list also has the right date for Rijeka v Sparta Prague in 2025. The input manifest is `a674bcf679c3147e80c6effb00bd4afacf29b2993a0bfbaacb2fe7c61e702ecc`.

**Checks.** Each division gets the same three checks on its own place as for 2025/26. We don't repeat the simulations or forecast checks.

#### Result, 28 December 2026

The full fit and all 44 check fits met the sampler limits, so we have a table to publish as planned.

| Division | Expected points share | 90% range | Possible rank | Checks on its own place | 2025/26 |
| --- | ---: | ---: | --- | --- | ---: |
| Premier League | 68.7% | 65.0% to 72.2% | 1st | All pass | 70.5% |
| Bundesliga | 57.7% | 52.9% to 62.3% | 2nd to 5th | Link removal open | 57.1% |
| Serie A | 56.2% | 51.3% to 61.0% | 2nd to 5th | All pass | 55.7% |
| La Liga | 55.9% | 51.6% to 60.1% | 2nd to 5th | Link removal open | 56.4% |
| Ligue 1 | 54.2% | 49.1% to 59.4% | 2nd to 5th | All pass | 54.5% |
| Championship | 43.0% | 37.8% to 48.6% | 6th to 8th | All pass | 41.6% |
| Primeira Liga | 40.7% | 35.3% to 46.3% | 6th to 9th | All pass | 40.0% |
| Eredivisie | 37.4% | 32.3% to 42.8% | 6th to 9th | All pass | 37.2% |
| Segunda | 36.0% | 31.1% to 41.3% | 7th to 9th | Link removal open | 36.7% |

- **24 of the 36 pairs are separated.** The three groups are the same as in 2025/26: the Premier League, the next four, and the last four. No order inside a group is clear.
- **Six divisions clear all three checks,** against seven in 2025/26. Link removal is open for three:
  - **Bundesliga,** without its own most linked clubs: it shifts by 0.79 standard deviations. With twice the simulation error that could be anything from 0.51 to 4.35, and the limit is 3.
  - **La Liga,** without its own most linked clubs: its strength relative to the other divisions falls by 16.5 Elo points. This cut doesn't measurably lower precision, so the limit is 10 points including twice the simulation error.
  - **Segunda,** under that same limit of 10 points: it falls by 16.2 points without La Liga's most linked clubs. Without the Conference League it rises by 10.2 points, but that could be anything from 9.5 to 10.9.
- **We tested no change between seasons.** The two tables share every match up to 2025/26, and each division's two 90% ranges overlap. The season is also under halfway.

The table is still provisional, because the model failed its league thirds check. The export is [`site/season-2026.json`](https://github.com/AaravJuneja/whole-table/blob/0096ab8a18f054d2f70c6c5dbbf4258dcc46e329/site/season-2026.json) as it was then, SHA-256 `232a3f5a38c97009a68f1e9d923e787f279aafebb792ed36180ca892b358d396`. The full fit used the model at commit `fd9abe7779d0e7d41925a9a1a7451cc9da1a6224`.

### League model against sealed seasons, rule of 29 December 2026

#### Question

Does a model that learns from every European league forecast UEFA matches better than a strong Elo, and better than a simpler model that sees the same matches?

A pass reads: "On these seasons it forecast UEFA matches better than this Elo and this simpler model, and it wasn't clearly worse on our own clubs' matches." **It says nothing about which league is stronger.** Leagues in different countries meet only in UEFA competitions, so a country that raises its game there would look stronger than it is. Whole leagues need the simulations and placement checks below as well.

#### What was already seen

- `clue` below is our weekly forecast model for matches within a league, tested earlier in this file. It uses results, shots where we have them and each club's Elo from the summer.
- We compared about ten versions of the model on 2004/05 to 2011/12, so the leads below are probably too high. It also led on 2022/23 to 2024/25, seasons we had seen before.
- We hold files with top-flight and UEFA scores from 2012/13 to 2018/19. This model has never read them. Some English and Spanish results from 2016/17 and results of the five largest leagues from 2017/18 were used in earlier Elo experiments. Thirteen other divisions were scored with weekly `clue` on 27 and 28 December 2026.
- We don't hold Football-Data.co.uk's files for our nine divisions in these seasons. We download them after this rule is public.

| 2004/05 to 2011/12, log loss averaged over matches, lower is better | Every match, 4,813 | Our clubs, 2,526 | Our leagues against each other, 862 |
| --- | ---: | ---: | ---: |
| Candidate | 0.9199 | 0.9267 | 0.9781 |
| `base` on the same matches | 0.9275 | 0.9360 | 0.9906 |
| Elo tuned for every match | 0.9345 | 0.9429 | 1.0007 |
| Elo tuned for our clubs | 0.9445 | 0.9370 | 0.9906 |

#### The model

`research/europe.py`: weekly `clue` on 54 European top flights, the Liechtenstein Cup, the lower divisions we hold, the Champions League and the Europa League.

- **Settings:** twelve, fitted each summer on our nine divisions and every UEFA match, from the four seasons before.
- **Spread of clubs in each division:** learned from the same four seasons. Both use only matches before 10 June.
- **UEFA effect of each country,** by the country in our data's club names: shared by its divisions, as large as the fitted UEFA deviation of single clubs, and never part of a league's strength.
- **Strengths:** refitted every seven days from 1 July, using only matches from earlier days. Weeks before 1 July follow the same grid.
- **Shots:** where the files have them. In Segunda, the Primeira Liga and the Eredivisie that is only from 2017/18.

#### Opponents, both of which decide

- **`base`:** the simpler weekly model on the same matches, with its own settings fitted on that same network.
- **Elo with a level for each country's leagues,** from 2000/01, updated daily: home advantage 65, goal-margin weight 1, summer carry-over 0.9. For every match: K 10, UEFA K 20, and all of a UEFA update moves that level. For our clubs and for our leagues against each other: K 15, UEFA K 10, and 85% moves the level. UEFA matches between two clubs of the same country use the league K and move no level. Here Serbia and Montenegro are two countries, so their few meetings use the UEFA K, though we don't score them. Before each season its chances are fitted on all UEFA matches from 2001/02 to the season before. We tuned both versions on the development seasons with hindsight, which favours them there. Elo works through whole seasons in turn, so for a qualifier in the last days of June it may already know league results up to 30 June, which the candidate doesn't.

#### Matches

- Every Champions League and Europa League match of 2012/13 to 2018/19, qualifying included, between clubs of different countries: 4,835, of which 2,694 (56%) involve none of our clubs. 680 are between two of our leagues. A UEFA season starts on 10 June. A club's country is that of the league it plays in. Serbia and Montenegro count as one, because our data still names clubs of both after their old shared league.
- The result after 90 minutes and stoppage time. A second leg that went to extra time was level over both legs after 90 minutes, so its 90-minute margin follows from the first leg. A single match that went to extra time counts as a draw.
- **The published match list is final.** It names every match, its date, sides, ground and group, and every match left out, and it was made without scores. Four awarded matches are left out, two of them played to the end. Three matches that were stopped and finished a day later count on the later day. If we later find a match that should have been left out, it stays in and still counts, and we name it next to the result.
- The frozen source file decides any disagreement about a UEFA score.
- A club that can't be joined to a league stays in, as an outside club of its country.
- Only matches with no home side are neutral. A home match moved to another country keeps its home side.
- Awarded league matches stay as the league files list them.

#### Passing

**Lead** is the opponent's loss minus the candidate's, averaged within each season and then over the seven seasons equally. **Bound** is the lead minus t s / √7, where s is the standard deviation of the seven season leads and t is the 95% point of Student's t with six degrees of freedom, about 1.943. Nothing is rounded before deciding.

| Matches | Lead over Elo | Lead over `base` | Bound, against both |
| --- | ---: | ---: | ---: |
| Every match | at least 0.005 | at least 0.0025 | above 0 |
| Our clubs | above 0 | above 0 | above -0.005 |
| Our leagues against each other | reported | reported | above -0.010 |

**No clear bias.** For each of our seven countries' top flights, add up points minus forecast (win 1, draw 0.5, loss 0) over its clubs' matches against other countries. Do the same for draws in our clubs' matches. Divide each sum by its standard deviation under the candidate's forecasts. The largest absolute value must be below the 95% point of the same maximum in 20,000 sets of results drawn from those forecasts, seed 2026122810. We publish that limit with the sealed forecasts. Errors shared within a season could raise a sound model's chance of failing from 5% to about 12%.

**League matches.** Before each season, rank the clubs of each division by the candidate's strength from matches before 10 June and split them into thirds, extra clubs in the middle. For each third take points minus forecast per match, pooled over the nine divisions, in weekly forecasts. Here a win is 100 points, a draw 50 and a loss 0. The mean of the seven season values, plus and minus t s / √7, must lie inside -2 to 2 points for all three.

All of these must hold. **Chance of passing the table's conditions together:** about 67% if the true lead is as large as in development, 45% at three quarters, 23% at half and 1% if there is none. The bias check lowers 67% to roughly 62%. Leads varied a lot between only eight development seasons, so these are rough.

**Limits of a pass.** The last row can't rule out league gaps that are wrong by less than about 47 Elo. Domestic cups and the Conference League will enter the ranking but aren't tested here.

**Reported, never decisive:** each season, leaving out each season, forecasts made before the season from matches before 10 June, the leads without the 15 matches moved to another country, `clue` on our divisions alone, and a bias check that treats whole seasons as units by changing their signs in all 128 ways.

#### Order, so that nobody can look first

Every step is a command of `research/sealed.py`, and each one after `list` refuses to run until this file on `main` holds the hash it needs.

1. **Publish** this rule and the code, which is merge commit `40ac45d19e1658cf32f0cdb64037d53d3593d5ba`. We publish any later change to the test's code before the step that uses it. Every command is `OPENBLAS_NUM_THREADS=1 uv run --no-project --with polars==2.2.0 --with-requirements requirements-nuts.txt --python 3.13 python -m research.sealed <step>`, here with Python 3.13.18, NumPy 2.5.5 and SciPy 1.18.1. The match list has the SHA-256 `f727862ac3c6aa4fef1f7412d0bdb0f0a8c254767882f426555d4de030fa6d10`, and the 93 source files we hold have the joint hash `fee88d22e0c617bc30151c0972f0698c902c14beb508054f84a1e7ba92d4dffa` (`list` prints both). The code has reproduced the development table.
2. **`download`** the nine divisions' files. **`names`** joins club names by fixture dates. It has to open the files, but it shows only names, dates and counts. We publish the full list of names, every match of our nine divisions that is absent, every match in any division's file without a result, and one hash of it all. Those league matches are left out. It stops if a club has no result before January, so that missing results can't change which clubs are in a division. It also stops if one of our nine divisions doesn't have its known number of clubs, so that a missing club can't go unnoticed. A file with no result at all isn't kept. No scored UEFA match may be absent. **Before `prepare`** we may correct how a club's name is spelled or joined, or how a file is read. We then publish the change and its reason, repeat the practice run on 2004/05 to 2011/12, and run `names` again. Settings, matches and limits stay the same. After `prepare`, a wrong join stays in and we name it next to the result.
3. **`prepare`** checks those published hashes before it reads a score, then checks every input and names a folder after their hash. We publish the hash it prints and the file behind it, `prepared.json`, which lists the hash of every code and input file and holds no scores.
4. **`forecast`** runs once for each of the seven seasons. It has to read a season's results to forecast its later weeks, but it shows no score, loss or strength. We ran the same steps on 2004/05 to 2011/12 first, and they gave the table above to within 0.0004. We also changed all 9,023 results from December 2011 on, and none of the 1,818 earlier forecasts moved.
5. **`seal`** checks that the forecasts cover every match exactly once and that every one holds valid chances and the right split into thirds, then adds both Elo versions and the bias limit. We publish one hash covering all forecasts, the limit, the code and the data, the limit itself, and the hash of `research/scoring.py`. We also publish the file behind the first hash, which holds the limit and the hash of every forecast file.
6. **`score`** runs once, and we publish the result either way.

**If something goes wrong.** A run that is only interrupted continues in the same folder with the same inputs. If a program error stops it after `prepare` and before every forecast is sealed, we may fix it once, publish the change and a new `prepare` hash, and run all seven seasons again in a new folder, keeping the old one. Settings, matches and limits can't change. If a fit still fails, the test ends without a decision and is never repeated on these seasons. Scoring is a separate file outside the seal, so an error there can be fixed and its new hash published, but only if no result was shown. The hashes of the sealed file and of every forecast must stay the same. Once a result file exists, that file is the result.

#### Known-answer simulations

They replace every result on the real 2020/21 to 2024/25 schedule with an invented one, then run the whole comparison. Home advantage, draws, the newcomer effect and the effect of past Elo are centred on fitted values. First-season league levels have a standard deviation of 100 Elo. Settings are as uncertain as in the real fit, and the comparison's ranges allow for that: it is run at eight settings drawn around the fitted ones and the draws are pooled. Each simulated fit starts its search from the real fitted settings, where a real fit starts from zero. The rule for stopping is the same. **Ranges and claims must hold both with the fitted UEFA effect and with it set to 50 Elo:** a range runs from the lower of the two lower ends to the higher of the two upper ends. The code is `research/worlds.py`. A pilot on other seeds comes first, and we publish its result and then one hash of the final code, the input, a new seed and the numbers of worlds. The program refuses to run a counted world before that.

**We widened the ranges after a poor pilot.** In the last twelve pilot worlds of scenarios 1 and 2, the 90% ranges covered only 85%. We then let the settings vary and made ranges hold with both UEFA effects. If the new pilot changes the method, we publish the change and run another pilot on a new seed. Once the first counted world starts, nothing changes, and the counted worlds are run once. The limits below never change.

1. **The method is right,** 200 worlds, apart from its own shortcut for matches without shots: the worlds add the shot noise exactly, and the fit approximates it.
2. **Several things wrong at once,** 200 worlds: stronger clubs enter Europe, club spreads are 0.7 to 1.4 times the usual, and one league's newcomers are 75 Elo better or worse than expected.
3. **English clubs play 50 Elo better in UEFA matches only,** 100 worlds, reported.

For 1 and 2, each judged separately:

- **Coverage:** average the nine divisions' coverage of the 90% ranges in each world. The mean over worlds minus 1.645 standard errors is at least 85%.
- **Floor:** every division and every pair is covered in at least 80% of worlds.
- **Wrong claims:** W is the number of "clearly stronger" claims that point the wrong way on pairs truly within 50 Elo, and N is the number of such pairs, claimed or not. W/N plus 1.645 standard errors, clustered by world, is at most 5%. If W is zero, also when there are no such pairs, 3 divided by the number of finished worlds takes the place of that sum.
- **Failures:** at most 1% of the planned worlds fail or are missing. They count as not covered and are never replaced. Their pairs can't enter W or N, because they hold no claims. We publish the reason for each. A finished world is one that ran without an error. Before showing any result, the program closes the run and records the hash of every finished world. After that no world can be added or changed. The files of single worlds can be opened before that, but the plan, the seed and the limits are already public by then. If every world fails, the scenario fails.

If 1 or 2 fails, the provisional tables stay and we publish the failure.

#### Before a league is placed

- **"Clearly stronger"** needs at least 95.5% of model runs, both with the fitted UEFA effect and with it set to 50 Elo.
- Starting-strength, evidence-removal, second-tier and full-sampling checks are needed too. **Their exact limits will be published before any new ranking is fitted. Until then the new model places no division.** The provisional tables on the site use the older model.

If everything passes, the new comparison replaces the provisional ones and stays "experimental". If the sealed test, the simulations or the placement checks fail, the provisional tables stay and we publish the failure.

#### Sealed test, names published 29 December 2026

`download` fetched all 63 files, nine divisions over seven seasons, each with its known number of clubs. `names` joined 1,710 club names from fixture dates. The full list and the matches without a result are in [`research/sealed-names.json`](research/sealed-names.json), and its hash is `1ed35a409dc78e0b5150aef06b4f1a2611de4f4d090d73a2b77cf2cb424c79d0`.

- **Absent matches of our nine divisions:** none.
- **Matches without a result:** two, both in Greece: Niki Volos v OFI in 2014/15 and Panathinaikos v Olympiakos in 2018/19.
- **Names checked by hand:** the 16 joins whose two names look least alike are all the same club or its successor. One club was joined to two names, Oftasspor and its later name Hacettepespor.
- **One name, two clubs:** Football-Data.co.uk calls both Excelsior Mouscron, dissolved in 2009, and the later Royal Excel Mouscron "Mouscron". We leave this as it is.

No spelling or code changed, and no score was shown.

#### Sealed test, inputs locked 29 December 2026

`prepare` gave `35b6460912b1184606cecfe1dc01a99cc0250acaf4c8b0d9dec3e5aafef9444c`, the SHA-256 of [`research/sealed-prepared.json`](research/sealed-prepared.json). That file lists the hash of the code and data and holds no scores. The code is the same as in the practice run. From here a wrong club name stays in, and only a program error can be fixed, once.

#### Sealed test, forecasts locked 29 December 2026

All seven seasons ran without an error or a restart. `seal` gave `7487286f0b7e78ba7a4655284522c2876aa9f4f8e4df22411039a412630144f3`, the SHA-256 of [`research/sealed-locked.json`](research/sealed-locked.json). That file holds the hash of every forecast file, both Elo versions and the bias limit.

- **Bias limit:** 2.7210046303605147 standard deviations, for the largest of the country and draw gaps.
- **Scoring code:** `research/scoring.py`, `e87a3668b43dff40e4d9bbe199a5e65ecd51fac91981380e4e82df2c1dd69177`.

No score has been shown. `score` runs next, once, and we publish the result either way.

#### Sealed test result, 29 December 2026

**The new league model passed every condition.** `score` ran once, on 4,835 UEFA matches from 2012/13 to 2018/19 that it had never been scored on. The full output is in [`research/sealed-result.json`](research/sealed-result.json), and its hash is `d75cf67f09bfd51c39b86dbf642e65c27e49cff8865397363d9e3e02b125f29c`. The code and forecasts match the hashes published before.

| Log loss averaged over matches, lower is better | Every match, 4,835 | Our clubs, 2,141 | Our leagues against each other, 680 |
| --- | ---: | ---: | ---: |
| New model | **0.9426** | **0.9416** | 0.9741 |
| Wide `base` | 0.9492 | 0.9451 | 0.9818 |
| Elo tuned for every match | 0.9571 | 0.9579 | 1.0023 |
| Elo tuned for our clubs | 0.9544 | 0.9492 | 0.9883 |

| Lead, averaged over the seven seasons | Opponent | Lead | Lower bound | Needed | Seasons ahead |
| --- | --- | ---: | ---: | --- | ---: |
| Every match | Elo | 0.01452 | 0.01164 | lead 0.005, bound above 0 | 7 of 7 |
| Every match | `base` | 0.00651 | 0.00389 | lead 0.0025, bound above 0 | 7 of 7 |
| Our clubs | Elo | 0.00758 | 0.00108 | lead above 0, bound above -0.005 | 6 of 7 |
| Our clubs | `base` | 0.00362 | 0.00017 | lead above 0, bound above -0.005 | 5 of 7 |
| Our leagues against each other | Elo | 0.01388 | -0.00074 | bound above -0.01 | 6 of 7 |
| Our leagues against each other | `base` | 0.00739 | -0.00098 | bound above -0.01 | 6 of 7 |

- **No sign of bias towards a country.** The largest of the country and draw gaps is 0.51 standard deviations, for Dutch clubs. The sealed limit was 2.72.
- **Strong, middle and weak clubs inside the leagues:** points minus forecast is -0.17, -0.21 and +0.43 percentage points per match. The widest bound is 0.83 and the limit was 2. The older July model failed this check on other seasons, and that result stands.
- **Matches moved to another country** don't explain the lead. Without them every lead stays within 0.0004.

**What it doesn't show.** The last group is the smallest and the closest to our question. There the model is ahead on average, but the lower bounds are just under zero, so these seasons alone don't settle that lead. The rule only asked that it isn't clearly worse. `narrow`, our earlier weekly model with fewer divisions and without the new changes, was reported and never part of the rule. It did slightly better on that group, 0.9735, and worse on the other two. The test is about match forecasts. It places no league.

**Next.** The known-answer simulations and the placement checks still have to pass. Until then the provisional tables stay. These seven seasons are now used and won't be scored again.

### Updating 2026/27 after matches, plan of 29 December 2026

The 2026/27 table is refitted by hand, which takes about 40 minutes for its 45 fits. We want to add results soon after they're played. The model stays the same, and so does its label: provisional.

- **Quick update:** [`research/quick.py`](https://github.com/AaravJuneja/whole-table/blob/e5418a67c2ff6323d691c076a78030e346b23cc0/research/quick.py) gives each of the 8,000 saved draws a weight, by how well it predicts the new results. It smooths the largest weights (Pareto smoothed importance sampling) and reads the table from 2,000 evenly spaced picks. Only the main fit is updated. The checks on starting strength and removed links keep the date they were last run.
- **Full fits:** all 45 run overnight after new matches. They also replace the quick update when it can't be trusted: the shape of the weights is above 0.5, the effective share of draws is below 12.5%, a club is new to the season's data or to UEFA matches, or a result already in the fit is corrected.

**Trial.** We fit the table as it stood at the end of each day in three weeks: 2 to 8 November, 23 to 29 November and 7 to 13 December 2026. Each has league and UEFA matches. Within a week, we update each day to every later day and compare with that day's full fit. That makes 63 trials from 21 fits.

**Passing.** Every trial that the two rules above let through must meet all of these, and at least 20 must be let through:

| Compared with the full fit | Limit |
| --- | --- |
| Any league's estimate | 0.75 percentage points |
| Either end of any league's 90% range | 1.5 percentage points |
| Either end of any league's range of places | One place |
| Any "clearly stronger" verdict | The same, unless the full fit is within 2 percentage points of the 95.5% line |

If any trial fails, there's no quick update, and the table changes only after full fits. We also report how far off the old table would have been if left alone, which decides nothing.

**What we'd already seen.** On the finished 2026/27 fit, we took out and added back the last 26, 60, 100 and 200 matches to see how the weights behave. Shapes were 0.05 to 0.28 with 26, 0.25 to 0.46 with 60, and 0.54 to 0.78 with 100. A full refit moved estimates by at most 0.25 points for 26 matches. The two rules come from that. We haven't run any of the 21 fits. This tests a calculation, not the model's forecasts.

### Quick update result, 29 December 2026

**It didn't pass, so we won't use it.** The two rules let through only 19 of the 63 trials, and we had asked for at least 20. The rule stands, although the 19 that got through all met the limits.

| | Largest difference in the 19 | Limit |
| --- | ---: | ---: |
| Any league's estimate | 0.56 points | 0.75 |
| Either end of any 90% range | 0.91 points | 1.5 |
| Either end of any range of places | 1 place | 1 place |
| Changed "clearly stronger" verdicts outside the allowed margin | 0 | 0 |

- **It often made things worse.** After league matches only, the old table was closer to the full fit in 9 of 10 trials. Those matches say little about how the leagues compare, so the update mostly added random error. When UEFA matches were included, the update was closer in 8 of 9.
- **It stopped where it mattered.** Every trial that added a Thursday of UEFA matches was refused, because too few draws still counted.
- **Leaving the table alone isn't good enough either.** Over a week with UEFA matches, an estimate moved by up to 1.18 points.

**What we'll do instead.** Refit the main ranking in full. The 21 fits took 15 minutes 28 seconds, about 44 seconds each, so there's little reason to approximate. After new scores are accepted, the main fit runs again on every match and must meet the same convergence rules as before, or the old table stays. The other 44 fits, which check starting strength and removed links, run overnight. Until they have, each check keeps the date it was last run. This is the registered calculation on more matches, so it needs no accuracy trial. The ranking stays provisional.

## Clubs inside their own division

*Plan, 29 December 2026. Written before the counted run.*

New club pages will show how strong each club is inside its own division, and which of two clubs is stronger. They use the weekly model and settings behind our live forecasts, with every result so far. They never compare clubs from different divisions. The weekly model has passed a test of its match chances, but nobody has checked its ranges for club strength, so we do that first.

**The check.** We invent 40 sets of results for the real schedule of 2022/23 to 2026/27 so far, where we know the true strength of all 178 clubs. Then the method estimates them from the invented results.

- **20 with the right settings:** the seasons come from the same settings as the method uses.
- **20 with other settings:** each setting first moves by a random amount, one third of its prior's standard deviation on average. The method isn't told.

**Limits, for each group of 20.**

| | Limit |
| --- | ---: |
| True strengths inside our 90% ranges | At least 85% |
| True places inside our 90% ranges of places | At least 85% |
| Wrong "stronger" claims, made when a club leads in at least 95.5% of model runs | At most 5% of claims |

If a group misses a limit on ranges, the pages won't show those ranges. If it misses the limit on claims, they won't say which club is stronger. We run it once, and publish the result either way.

**What we'd already seen.** Two trial seasons with another random seed, to check that the code runs. They put 89% and 91% of strengths inside the ranges, with 2.1% and 0.5% of the claims wrong.

**What it can't show.** Both groups assume the model describes football correctly. Real matches can differ in ways the invented ones don't.

Code: [`research/club_check.py`](https://github.com/AaravJuneja/whole-table/blob/71108e64b5e428711c0da9d55c8e52312fb0a02d/research/club_check.py) at commit `71108e6`, with its random seed in the file.

### Club check result, 29 December 2026

**It passed every limit, in both groups.** The run used the code and seed published in the plan.

| | Limit | 20 with the right settings | 20 with other settings |
| --- | ---: | ---: | ---: |
| True strengths inside our 90% ranges | At least 85% | 89.7% | 87.5% |
| True places inside our 90% ranges of places | At least 85% | 95.7% | 94.9% |
| Wrong "stronger" claims | At most 5% | 0.5% | 0.6% |
| Claims per season, out of 1,689 pairs | | 1,069 | 1,099 |

- **The ranges are slightly too narrow when the settings are off,** because the method treats its settings as exact. At 87.5% instead of 90%, we accept that and say so on the site's method page.
- **The claims are careful.** We only make one when a club leads in 95.5% of model runs, and most claims are about clubs much further apart than that.
- **It doesn't show that the model describes real football correctly.** The [live test of its match chances](#forecasts-before-kickoff-rule-of-28-december-2026) starts on 1 January 2027.

So the club pages can show ranges, places and which of two clubs is stronger. Every season's counts are in [`research/club-check.json`](https://github.com/AaravJuneja/whole-table/blob/7894eb5fc2d15c480be5b3b9749e6b22a3298b59/research/club-check.json).

### Second club check, plan of 29 December 2026

*Written before the counted run.* Two reviewers found gaps in the first check, so we run a fuller one. The first result stands, with these corrections:

- **One bad season was hidden by the average.** With other settings, the worst of the 20 seasons had only 65% of true strengths inside our ranges, and three of 20 were below 85%.
- **We said the ranges are "slightly too narrow" when the settings are off.** The average was 87.5%, with a standard error of about 1.4 points, so 20 seasons can't show that.
- **One third of a prior's standard deviation** was the standard deviation of each move, not its average size.

**What changes**

- **Exact points shares.** The first version averaged over a match's own luck in shots with an approximation. It now does so exactly. No club's share moved by more than 0.02 percentage points.
- **Three dates instead of one.** Early in the season (1 September), 29 December, and 2 January. At the new year the model lets every club drift, with no result yet to show it.
- **More realistic settings.** Moving every setting by the same arbitrary amount gave some values that the data rule out. Now the true settings differ from ours by as much as the league model's fit is unsure about the same twelve settings. This is easier for the settings the data know well and harder for the others.

**Limits.** The same three as before, for each of six groups of 15 seasons: three dates, with the right and with other settings. We also report the worst single season. If a group misses a limit, that date's pages lose the ranges or the "stronger" claims, as the first plan says. If the January group misses, that covers January until every club has played three league matches in the new year.

**What we'd already seen.** Ten trial seasons with other random seeds, while writing the code. Eight used versions with the old way of moving the settings. In those, two of the four seasons with moved settings had 83% and 85% of strengths inside the ranges. The last two used this exact method, for 1 September, and both had 88%.

Code: [`research/club_check.py`](https://github.com/AaravJuneja/whole-table/blob/f6ad641b88a63fdce6ac611bb42faa5ab08cb439/research/club_check.py) at commit `f6ad641`.

### Second club check result, 29 December 2026

**It passed every limit in all six groups.** It ran once, with the code and seed from the plan, on the match list of our newest forecast batch at the time. The club pages use the same method on newer results.

| Seasons compared on | True settings | Strengths inside our 90% ranges | Worst season | Places inside our ranges | Wrong "stronger" claims |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 September | Ours | 90.9% | 86.0% | 95.7% | 0.7% |
| 1 September | Others | 89.6% | 84.8% | 94.8% | 0.7% |
| 29 December | Ours | 89.9% | 85.4% | 95.9% | 0.4% |
| 29 December | Others | 90.6% | 87.1% | 95.6% | 0.5% |
| 2 January | Ours | 90.2% | 86.0% | 95.2% | 0.8% |
| 2 January | Others | 90.2% | 87.1% | 94.7% | 0.9% |
| **Limit** | | **At least 85%** | Reported | **At least 85%** | **At most 5%** |

So the club pages show ranges, places and which of two clubs is stronger. This replaces the first result as the evidence for them. Two limits remain. Everything here assumes that the model describes football correctly, which only real matches can test. The uncertainty of the settings is borrowed from the league model, which has the same twelve settings but was fitted on more leagues.

One sentence in the first result went too far: the saved counts don't show how far apart the clubs in our claims were.

Every season's counts are in [`research/club-check-2.json`](https://github.com/AaravJuneja/whole-table/blob/4758fa15ca57057006d9cff6c58fac7bfac2a8df/research/club-check-2.json).

#### Known-answer simulations, how they run, 29 December 2026

*Written before the fourth pilot.* The method, the worlds and the limits stay as published above. This adds how the program solves them.

- **Solver:** each world runs with CHOLMOD first, which gave the same answers as SciPy to about 10 decimal places in six paired pilot worlds, 11 times faster. If it stops with a numerical error, the whole world runs again with SciPy from the same random numbers, and that result counts. A world fails only if SciPy fails too. We publish how many worlds needed SciPy, and why. Any other error stops the program without saving that world.
- **What the hash covers:** the commit, the input, the seed, the numbers of worlds, and the versions of Python, NumPy, SciPy, scikit-sparse, SuiteSparse, the C compiler and every linear algebra library, each with one thread. `run` needs all of them unchanged. A stopped run can only continue once the original versions are back. `judge` needs the same commit, but works after a system update.
- **Stronger clubs in Europe:** scenario 2 picks them by how many UEFA matches each club plays over the whole schedule, with some randomness. That can include seasons before or after the one in question.

**Fourth pilot.** 20, 20 and 4 worlds with seed 2026122804, from commit `f647743`. Its plan has the hash `41df71f60ed4c2920275f61df3f4d503a524cfc351d7d62691add2cd09000b62`. Pilot worlds never count. Seven of its worlds have already run while we built and reviewed the program, two or three for each scenario, and nobody changed the method after seeing them.

**Result of the fourth pilot.** All 44 worlds finished, and none needed SciPy.

| | Leagues as they are (20) | Several things wrong (20) | English clubs 50 Elo better in UEFA (4) |
| --- | ---: | ---: | ---: |
| True share inside the 90% range | 95.6% | 94.4% | 100% |
| Lower bound (at least 85%) | 93.5% | 92.0% | 100% |
| Lowest pair of leagues (at least 80%) | 80% | **75%** | 75% |
| Wrong claims among pairs within 50 Elo | 1 of 214 | 1 of 186 | 0 of 44 |
| Failed worlds | 0 | 0 | 0 |

One pair in the second column held the true gap in 15 of 20 worlds, below the floor of 80%. Four pilot worlds in the third are too few to judge. With 20 worlds and 36 pairs, a dip like that turns up in about one pilot in seven even if every pair is really covered 94% of the time. We change nothing because of it. The same limit applies to the counted run, where each pair has 200 worlds.

**Counted run.** 200, 200 and 100 worlds with seed 2026122905, from the same commit `f647743`. Its plan has the hash `2db81b354a108f46500a310402902670ae42f6f5019100c89c400ca57ebb6321`. None of its worlds has been run yet. We run it once and publish the result either way.

### Placing leagues with the new model, rule of 29 December 2026

*Written before the new model has been fitted to rank any league. It fills in the limits promised in [Before a league is placed](#before-a-league-is-placed).*

**What it decides.** Whether the new model's comparison replaces the provisional one, separately for 2024/25, 2025/26 and 2026/27 so far. A season's table is replaced only if the counted simulations passed, the extra invented seasons below passed for its schedule (2025/26 and 2026/27), and all nine divisions pass every check. Otherwise that season keeps its provisional table, and we publish which check failed.

**One try.** We publish one plan hash, after the counted simulations have passed, and fit nothing real before that. Each season runs once. Whatever the three seasons show, there's no second hash. If a fit stops with a numerical error, that counts as its one run, and the season keeps its provisional table.

**Matches.** Five seasons, ending with the one being ranked: every league match of the nine divisions and of the other leagues we have, UEFA matches, and cup matches between the top two divisions in England and in Spain. The first window is the simulations' own schedule with its real results. Matches go up to 28 December 2026.

- **Other leagues are thinner later on.** We have 52 of 54 top flights in 2025/26, 31 of them only until September 2025, and 21 so far in 2026/27.
- **A club in UEFA whose league has no results in 2026/27 still belongs to that league.** That keeps its strength from earlier seasons. It covers 26 clubs, each checked. Torreense, in Portugal's second tier, is the only UEFA club without a league in 2026/27.
- **UEFA qualifiers** are missing for 2023/24, 2025/26 and 2026/27.

**Fits.** The comparison is the simulations' own, with the fitted UEFA effect and with 50 Elo. The settings are fitted for each season, starting from zero. Their uncertainty is the one the simulations use, from the 2024/25 schedule. We publish the average with the fitted effect, the widest range across both effects, and the lower of the two chances for "clearly stronger".

**One change since the simulations started.** They average over eight settings around the fitted ones. While they ran, an invented season showed that eight leave too much to chance: one of four repeats moved the end of a range by 2 points. The real fits use 64 settings and about 20,000 draws instead of 2,000. No real result was involved, and the counted simulations keep eight.

**Extra invented seasons.** The simulations cover the 2024/25 schedule. The two later schedules have fewer leagues, so the final method, exactly as it will run on the real results, also has to pass on 60 invented seasons for each of them. They use the simulations' first scenario. Each schedule needs a lower bound of coverage of at least 85%, an upper bound of wrong claims within 50 Elo of at most 5%, and no failed fit. The lowest pair is only reported, because 60 seasons say little about 36 pairs. Sixty is the fewest that can keep the upper bound at 5% when none turns up. We publish every full set of these seasons, including any that failed. If the method changes after one, we say what changed and run both schedules again.

| Check, for each division | Limit |
| --- | --- |
| Starting strength: move its first-season level by 200 Elo up, then down, and fit again | Its final estimate moves by at most 25 Elo |
| Direct matches against the other eight divisions in the five seasons | At least one left without its most-linked club |
| Removing evidence: take out the most-linked club of each division, the main rounds of each UEFA competition, and all domestic cups, one at a time | No shift that is both above 15 Elo and above 3.25 times its expected size |
| Second tiers only: cup matches against its top flight, forecast one match week at a time | Points minus forecast within 2.24 standard deviations |

- **Estimate** here means the average strength of a division's clubs minus the average of the other eight divisions, in Elo points. The settings and spreads stay at the fitted ones.
- **Most-linked club** is the one with the most direct matches. Clubs that tie are removed together, which can take out many matches: nine Segunda clubs tie in 2026/27, with 27 of its 46. Only matches against other divisions or against UEFA opponents from elsewhere are taken out. Qualifiers always stay in, and don't count as direct matches.
- **Expected size of a shift** is the square root of the variance with the evidence removed minus the variance with it. If that isn't positive, only the 15 Elo limit counts.
- **How we chose the removal limit:** on 100 invented seasons on the 2024/25 schedule, whose true settings differed a little from ours. A limit of 3 without a minimum shift would have stopped 79 of them, because it checks 13 removals for nine divisions at once. The limit above stops 2 of the same 100. No real result was involved.
- **2.24** would give about 5% false alarms across the two second tiers if the forecasts were made with settings and spreads known at the time. They use the season's own, which have seen every match. Only the clubs' strengths come from earlier matches alone. So we take it as a rule of thumb: with the 2024/25 settings and equal club spreads, it would have stopped none of 40 invented seasons on the 2024/25 schedule. The standard deviation holds both match luck and what the model didn't know before that week.

**The approximation.** The new model describes the clubs' strengths with a normal distribution at each setting. For each season and both UEFA effects we also sample the exact distribution with Hamiltonian Monte Carlo, at 400 settings drawn from the same uncertainty, and compare what each would publish. The differences include the luck of both simulations, which can push them either way, so we publish the size of that luck too. The sampler has to accept at least 80% of its moves on average, and fewer than 3 in 10 at no more than 1% of the settings.

| Largest difference allowed | Limit |
| --- | ---: |
| Any division's estimated share | 0.75 percentage points |
| Either end of any division's 90% range | 1.5 percentage points |
| Either end of any range of places | One place |
| Any "clearly stronger" verdict | The same, unless the exact samples are within 2 percentage points of the 95.5% line |

Differences in the ranges of gaps between two divisions are published, but decide nothing.

**After a pass.** The comparison stays "experimental", because only future matches can test it. The after-match updates of 2026/27 move to the new model, with the same rules for new scores. The four checks in the first table run again with new matches. If one later fails, the site says so next to that league. These repeats use a new input and hash. They can only add that warning, never place a season that failed.

The program is `research/placing.py` at commit `080b7d1`. The hash of its plan follows after the counted simulations.

### Known-answer simulations, counted result, 29 December 2026

**Passed.** The new model met every limit in all three scenarios. All 500 invented seasons finished, none failed, and none needed the slower SciPy solver. They were judged once, with seed 2026122905 and plan `2db81b354a108f46500a310402902670ae42f6f5019100c89c400ca57ebb6321`.

| Invented seasons | Count | 90% ranges that held the true value | Lower bound (limit 85%) | Lowest pair (limit 80%) | Wrong claims within 50 Elo | Upper bound (limit 5%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Our assumptions are right | 200 | 93.7% | 92.6% | 91.0% | 1.6% | 2.2% |
| Several of them are wrong at once | 200 | 92.2% | 91.0% | 88.5% | 1.4% | 1.8% |
| English clubs play 50 Elo better in UEFA matches (reported, decides nothing) | 100 | 99.1% | 98.5% | 89.0% | 0.1% | 0.3% |

- **The ranges are a little too wide.** A 90% range should hold the true value 90% of the time, and these did so more often. That was expected, because we publish the widest range across two UEFA effects.
- **Close leagues are rarely separated.** Among pairs within 50 Elo of each other, the model called one side clearly stronger in 156 of 2,073 cases in the first scenario, and 34 of those named the wrong league. In the second it was 170 of 1,987, with 27 wrong.
- **What this doesn't show.** These seasons were invented from a model like ours, on the 2024/25 schedule. They show that the method recovers answers it could know, not that real leagues behave this way.

**Next.** The provisional tables stay for now. The 120 extra invented seasons on the 2025/26 and 2026/27 schedules are still running, and no real season has been fitted. We publish the plan hash for the real seasons once those have been judged.

### Extra invented seasons, first result, 29 December 2026

**Failed on both schedules.** Three of the 120 fits stopped with a numerical error, and the rule allows none. The other two limits were met. The seasons were judged once, with seed 2026122908 and plan `10a2fbfc75835e4694fb892f191a1261f938501661bce7881463f31156e48e48`.

| Schedule | Seasons | Failed fits (limit 0) | 90% ranges that held the true value | Lower bound (limit 85%) | Lowest pair (reported) | Wrong claims within 50 Elo | Upper bound (limit 5%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025/26 | 60 | 2 | 91.9% | 87.5% | 91.4% | 1.0% | 1.8% |
| 2026/27 | 60 | 1 | 92.2% | 88.9% | 88.1% | 1.3% | 2.2% |

A failed season counts as nine misses in the ranges. The lowest pair and the wrong claims cover only the seasons that finished.

- **What went wrong:** all three stopped with "Fit failed the gradient check". The search for the best settings gave up before it met its own stopping rule, so those seasons have no answer at all.
- **Why the 500 counted seasons didn't show it:** their search started from the true settings, which only an invented season has. These 120 started from zero, as a real season must.
- **What it means for the tables:** all three seasons keep their provisional tables. 2024/25 didn't need extra seasons of its own, but all three share one plan, so it waits too. No real season has been fitted with the newer model, and this plan will never be used for one.

**Next.** The search has to become more reliable without loosening its stopping rule. That changes the method, so we'll say what changed and run both schedules again before publishing a plan for the real seasons.

### Change before the second set of extra invented seasons, 29 December 2026

We replayed the three failed searches. Each had practically found its settings, but one of the 12 is so much more sensitive than the others that the search stalled just short of its stopping rule, with a slope of 0.55 to 0.86 where at most 0.5 is allowed. Starting it again stalled in the same place.

**What changed:** if the four existing attempts all fail, up to four Newton steps now finish the search. The stopping rule is the same, and a point that isn't at a minimum still fails. All three searches now finish, after moving no setting by more than 0.02 prior standard deviations. A search that finished before gives exactly the same settings, so the counted simulations, where none failed, aren't affected. Nothing else in the method changed, and neither did any limit.

**Next:** both schedules run again in full, 60 new invented seasons each, with seed 2026122909, commit `7653580` and plan `08714d5d7791b0f6f072245c45c5caccd92695e2a52d1d31b4c15cebb82b78af`. They're judged once, and only when all 120 are done. If both pass, the three real seasons run under this same plan.

### Extra invented seasons, second result, 29 December 2026

**Passed on both schedules.** None of the 120 fits failed, and the other two limits were met. The seasons were judged once, with seed 2026122909 and plan `08714d5d7791b0f6f072245c45c5caccd92695e2a52d1d31b4c15cebb82b78af`.

| Schedule | Seasons | Failed fits (limit 0) | 90% ranges that held the true value | Lower bound (limit 85%) | Lowest pair (reported) | Wrong claims within 50 Elo | Upper bound (limit 5%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025/26 | 60 | 0 | 95.0% | 93.2% | 88.3% | 0.0% | 5.0% |
| 2026/27 | 60 | 0 | 93.1% | 90.8% | 88.3% | 1.1% | 2.5% |

- **This is the second set.** The [first](#extra-invented-seasons-first-result-29-december-2026) failed, and the [change since then](#change-before-the-second-set-of-extra-invented-seasons-29-december-2026) only affects searches that would have stopped without an answer.
- **The 5.0% for 2025/26** comes from having no wrong claim at all. The rule then sets the upper bound at 3 in 60.

**The plan for the real seasons is `08714d5d7791b0f6f072245c45c5caccd92695e2a52d1d31b4c15cebb82b78af`.** 2024/25, 2025/26 and 2026/27 so far now run once each, and we publish what comes out, whether or not they pass.

### The three real seasons, result of 29 December 2026

**Passed in all three.** Every one of the nine divisions met every limit in 2024/25, 2025/26 and 2026/27 so far. Each season ran once, with seed 2026122909, commit `7653580` and plan `08714d5d7791b0f6f072245c45c5caccd92695e2a52d1d31b4c15cebb82b78af`, and none of the fits failed. Under the [rule](#placing-leagues-with-the-new-model-rule-of-29-december-2026), these tables replace the provisional ones. The site showed the provisional tables until its pages were updated.

The share is the expected share of points against the same opponents, with every club in a division counting equally. The last column lists the divisions each one is clearly stronger than, which takes at least 95.5% of model runs at both UEFA effects.

**2024/25**

| Division | Share | 90% range | Places | Clearly stronger than |
| --- | ---: | ---: | ---: | --- |
| Premier League | 68.3% | 61.2% to 74.8% | 1 to 2 | Bundesliga, Ligue 1, Primeira Liga, Eredivisie, Segunda División, Championship |
| La Liga | 59.5% | 51.3% to 66.8% | 1 to 5 | Primeira Liga, Eredivisie, Segunda División, Championship |
| Serie A | 57.2% | 48.0% to 65.7% | 2 to 5 | Eredivisie, Segunda División, Championship |
| Bundesliga | 55.6% | 46.4% to 64.4% | 2 to 6 | Eredivisie, Segunda División, Championship |
| Ligue 1 | 53.4% | 44.3% to 62.3% | 2 to 6 | Segunda División, Championship |
| Primeira Liga | 43.9% | 35.1% to 53.4% | 4 to 8 | None |
| Eredivisie | 39.5% | 30.9% to 49.0% | 5 to 9 | None |
| Segunda División | 38.2% | 29.8% to 46.6% | 6 to 9 | None |
| Championship | 34.6% | 27.1% to 42.7% | 6 to 9 | None |

**2025/26**

| Division | Share | 90% range | Places | Clearly stronger than |
| --- | ---: | ---: | ---: | --- |
| Premier League | 70.0% | 62.9% to 76.2% | 1 to 2 | La Liga, Bundesliga, Serie A, Ligue 1, Primeira Liga, Segunda División, Championship, Eredivisie |
| La Liga | 57.3% | 49.3% to 64.9% | 2 to 5 | Segunda División, Championship, Eredivisie |
| Bundesliga | 56.6% | 47.3% to 65.2% | 2 to 6 | Segunda División, Championship, Eredivisie |
| Serie A | 55.9% | 46.8% to 64.6% | 2 to 6 | Segunda División, Championship, Eredivisie |
| Ligue 1 | 53.8% | 44.8% to 62.7% | 2 to 6 | Segunda División, Championship, Eredivisie |
| Primeira Liga | 44.1% | 35.2% to 53.9% | 4 to 9 | None |
| Segunda División | 38.3% | 30.1% to 46.7% | 6 to 9 | None |
| Championship | 37.6% | 29.6% to 45.8% | 6 to 9 | None |
| Eredivisie | 36.5% | 28.3% to 46.2% | 6 to 9 | None |

**2026/27, up to 28 December 2026**

| Division | Share | 90% range | Places | Clearly stronger than |
| --- | ---: | ---: | ---: | --- |
| Premier League | 68.6% | 61.5% to 74.9% | 1 to 2 | Ligue 1, Primeira Liga, Championship, Segunda División, Eredivisie |
| La Liga | 58.1% | 50.2% to 65.6% | 1 to 5 | Championship, Segunda División, Eredivisie |
| Serie A | 57.0% | 47.8% to 65.5% | 2 to 6 | Championship, Segunda División, Eredivisie |
| Bundesliga | 56.9% | 47.3% to 65.6% | 2 to 6 | Championship, Segunda División, Eredivisie |
| Ligue 1 | 52.3% | 42.9% to 61.6% | 2 to 7 | Eredivisie |
| Primeira Liga | 45.0% | 35.8% to 54.8% | 4 to 8 | None |
| Championship | 38.6% | 30.8% to 47.0% | 6 to 9 | None |
| Segunda División | 38.0% | 29.9% to 46.7% | 6 to 9 | None |
| Eredivisie | 35.5% | 27.5% to 44.8% | 6 to 9 | None |

**The checks.** Each figure is the worst of the nine divisions, or of the two second tiers for the cups.

| Check | Limit | 2024/25 | 2025/26 | 2026/27 |
| --- | ---: | ---: | ---: | ---: |
| Shift from another starting strength | 25 Elo | 7.4 | 6.3 | 6.8 |
| Direct matches left without the most-linked club | at least 1 | 49 | 52 | 19 |
| Largest shift from removing evidence, among those above 15 Elo | 3.25 times expected | 1.98 | 2.64 | 3.00 |
| Second tiers in cups | 2.24 SD | 1.67 | 0.91 | 0.38 |
| Average share of moves the exact sampler accepted, lower of the two effects | at least 80% | 94% | 93% | 94% |
| Difference from the exact samples: share | 0.75 points | 0.29 | 0.12 | 0.16 |
| Difference: ends of the 90% range | 1.5 points | 0.46 | 0.56 | 0.42 |
| Difference: ends of the places | 1 place | 0 | 1 | 1 |
| Difference: verdicts, where the exact samples are more than 2 points from the line | none | 0 | 0 | 0 |
| Difference: gaps between divisions (reported) | none | 0.72 | 1.00 | 0.95 |
| Luck in the range ends, standard error, ours and exact (reported) | none | 0.09 and 0.23 | 0.12 and 0.23 | 0.12 and 0.24 |

- **The Premier League comes first in all three, but only 2025/26 puts it clearly ahead of every other division.** In 2024/25 it isn't clearly ahead of La Liga or Serie A, and in 2026/27 it isn't clearly ahead of La Liga, Serie A or the Bundesliga.
- **La Liga, Serie A, the Bundesliga and Ligue 1 can't be separated** in any of the three seasons, so their order in the tables means little.
- **The ranges are wider than in the provisional tables.** In 2025/26 the Premier League's runs from 62.9% to 76.2%, where the provisional one ran from 67.1% to 73.8%. One difference between the models is that the newer one allows for clubs from one country doing better or worse in UEFA matches than their league results suggest. We haven't measured how much of the widening comes from that. It leaves 20 clear verdicts of 36 instead of 24.
- **One verdict differs close to the line,** which the rule allows. In 2026/27 the exact samples put Ligue 1 clearly ahead of Segunda (95.7%), and ours fall just short (95.1%). We publish ours.
- **Luck in the shares** is smaller than in the range ends: a standard error of at most 0.08 points in ours and 0.10 in the exact samples. No setting of the exact sampler accepted fewer than half of its moves. The limit was 1% of them below 30%.
- **Closest to a limit,** apart from the places, which sit on theirs in two seasons: in 2026/27, without Ligue 1's most-linked club, Ligue 1 falls by 29 Elo, 3.00 times the expected size.
- **What a pass doesn't show.** These checks test how steady the comparison is, and the simulations test whether it recovers answers it could know. Neither proves the order right. It stays "experimental" until live forecasts have been tested.

### Review of the settings search, 30 December 2026

The [first search fix](#change-before-the-second-set-of-extra-invented-seasons-29-december-2026) checks the slope when a Newton step lands but only checks curvature where the step starts. The first revision to address this (`1166fec`) replayed the settings search for the 120 invented seasons in the second set. Of those, 118 finished with the unchanged BFGS search, one finished with the revised backup search and one was refused. The rejected search, number 7 on the 2025/26 schedule (numbered from zero), moved just 0.0036 prior standard deviations in its most changed setting. The slope measured with a step of 0.05 dropped from 0.94 to less than 0.001, but the cost rose by about 0.00021. A smaller step measured a different slope there, and repeating the cost calculation at the stalled point varied by about 0.00006 with different warm starts.

The [final change](https://github.com/AaravJuneja/whole-table/commit/ec5ae73d5a12dd6041fdc8d754b95631f033f2f3) keeps the slope limit of 0.5 and requires positive estimated curvature at the landing point. It rejects non-finite values and caps both the rise in cost (0.01) and the total move from the stalled point (0.25 prior standard deviations in any setting). Positive curvature here is a numerical check at the chosen step size.

We repeated the comparison for the only two invented seasons that used the backup search, numbers 7 and 30, with their original seeds. Both finished. The largest move from the stalled point was 0.013 prior standard deviations. Against a replay of the `7653580` settings search, the new settings differed by at most 0.000014. Compared with the published results, the largest change in a range end was 0.00003 percentage points, and no share ahead moved by more than one run out of 19,968. Every pair verdict and every division and pair coverage decision stayed the same, so the checks that passed on the second set still pass in this comparison.

The rule called for a fresh set before judging the real seasons. This later review uses the existing schedules to check compatibility and leaves the original judged results at `7653580` on record. None of the three real seasons was refitted. We evaluated the slope and estimated curvature at their saved settings: the largest slopes were 0.137, 0.372 and 0.110 respectively, all below 0.5, and the estimated curvature was positive in every direction. The revised search is for later updates.

### Historical placement: 2023/24, rule of 30 December 2026

**Decision.** All nine divisions get a 2023/24 comparison only if the schedule, invented seasons and real placement checks below all pass. The comparison uses expected points share against the same opponents, with equal weights for clubs within a division and for the nine divisions. The fitted UEFA effect gives the headline share. We take the widest ranges and the lower shares ahead across that effect and 50 Elo. A firm verdict still takes 95.5% at both effects. This retrospective table cannot establish whether a division became stronger or weaker between seasons.

**Input.** The five seasons start in 2019/20 and finish in 2023/24, with results through 2 June 2024 for the nine divisions and their cups. Matches have their competition's season even when the 2019/20 competitions finished in summer 2020. Each completed match contributes its 90-minute score. The input has 83,245 matches: 17,007 in the nine divisions, with both shot counts available for each; 202 cross-tier FA Cup, EFL Cup and Copa del Rey matches; and other European leagues and the UEFA main rounds and qualifiers. The other leagues provide context, with uneven coverage, and are outside the common opponent pool. The 2023/24 UEFA input includes 407 main-round matches and 399 qualifiers. The historical file also includes six June preliminary matches from 2021/22 and 2022/23, and both legs of the 2019/20 Copa del Rey semi-final between Real Sociedad and Mirandés.

The 2019/20 UEFA main rounds have 119 Champions League and 197 Europa League matches after restoring 24 August finishes to their season and correcting venues. Three unplayed 2020/21 qualifiers that UEFA awarded are excluded. The previously judged 2024/25 input inherited those 27 entries in its 2020/21 block. Additional venue and coverage corrections affect other earlier seasons in the new input only. The previous inputs and verdicts are kept as recorded; none of the three prior judged seasons, the sealed holdout or weekly confirmation is run again. Venue checks focused on known relocations and exceptions. Elsewhere a nominal home label follows the fixture listing. The existing closed-doors adjustment applies to 2020/21; it does not cover the late 2019/20 matches.

**Schedule.** Count direct main-round links among the nine without using scores; qualifiers inform the fit but do not count as direct links. All nine divisions must be connected in the full network and after each cut of a division's most-linked club or tied clubs, with at least one link left for the cut division. Both second tiers must have at least one 2023/24 cup match against their top flight. A schedule failure stops the attempt before fitting.

**Invented seasons and the real fit.** Run the first scenario of the [placement rule](#placing-leagues-with-the-new-model-rule-of-29-december-2026) 60 times on this exact schedule and shot availability, using the registered starting settings and covariance for the generator and starting every fit from zero. Judge all 60 once. Require the same lower coverage bound of 85%, upper wrong-claim bound of 5% within 50 Elo, and zero failed fits. If that passes, fit the real results once with the same 64 settings and 19,968 draws per UEFA effect, and run all the placement checks, including the exact sampler, from that rule. The real fit uses the revised search documented immediately above. Publish the outcome of the attempt either way; a failure withholds the entire season's comparison. A numerical failure counts. An interrupted job with no written result may resume under its original plan. These rules cover only 2023/24.

**Registration.** Seed `2026123010`, code `b76fbe894478c38988254f611b6c81ee1a891747`, input SHA-256 `0caf16d9656a59d8a61c0e501c8dd5f7c9ef4add471e1fad8541eba9cbd1f8d3`, plan `b2a1fa5dcf6db83a0c9b8786f2d70835debf54674c3b3777f0e19b6b05653c9d`. The plan also binds the solver and compiler versions and one BLAS thread per process. Run `python -m research.historical_placement audit <folder>` and `plan <folder>` at the registered code commit. After publication, `try <folder> <world>` saves each invented season with its number from 0 to 59; `judge <folder>` checks all 60 numbers and saves one decision. `run <folder>` requires a passing decision under the same plan and saves one real result. Non-finite output counts as a numerical failure. The mixed data and raw source files stay private.

### Historical placement: 2023/24, result of 30 December 2026

**Schedule: passed.** All nine divisions stayed connected after every most-linked-club cut. At least 52 direct matches remained for the division whose clubs were removed. The 2023/24 cups provided 31 Championship versus Premier League matches and 10 Segunda versus La Liga matches.

**Invented seasons: passed.** All 60 fits finished. The nominal 90% share ranges contained the true share 95.9% of the time. The lower bound was 94.4%, above the required 85%. There was one wrong firm claim between divisions less than 50 Elo apart, with an upper bound of 0.40% against the 5% limit. The least-covered pair's gap range contained the true gap in 90% of the simulations.

**Real checks: passed in all nine divisions.** We fitted the season once after judging the invented seasons. The 2023/24 part of the input has 3,378 league matches, 806 UEFA matches including qualifiers, and 41 cup matches between tiers. All 3,378 domestic match dates, club pairs and capped goal differences agree with the independently checked scores. The final league tables use the checked domestic records, including points deductions.

| Check | Limit | Result |
| --- | ---: | ---: |
| Largest shift after changing the starting strength | 25 Elo | 7.95 Elo |
| Direct matches left after removing the most-linked club or tied clubs | At least 1 | 52 |
| Largest relative shift from removing evidence, among shifts above 15 Elo | 3.25 times expected | 2.42 times expected |
| Cup calibration for the Championship and Segunda | 2.24 standard deviations | 0.80 and 1.03 |
| Exact sampler average acceptance, lower of the two effects | At least 80% | 93.45% |
| Settings at which exact sampler acceptance falls below 30% | At most 1% | None |
| Largest difference from the exact samples: expected points share | 0.75 points | 0.19 points |
| Largest difference: ends of the 90% share range | 1.5 points | 0.43 points |
| Largest difference: ends of the rank range | 1 place | 1 place |
| Different firm verdicts, where the exact samples are more than two points from the line | None | None |

The biggest removal shift was 36.59 Elo for the Bundesliga after removing Bayern München and Borussia Dortmund, tied as its most-linked clubs. That was 2.42 times the expected size. The cup checks use all five seasons: 144 English and 58 Spanish cross-tier matches. The exact samples agreed with every pair verdict, including those close to the line. The largest difference in a gap-range endpoint was 0.63 points. The largest standard error in a share-range endpoint was 0.09 points in the published samples and 0.24 in the exact ones.

**What we can say about 2023/24.** Sixteen of 36 pairs clear the 95.5% rule. The Premier League has the highest estimated share at 63.8% (90% range: 56.4% to 70.8%). La Liga is next at 61.1% (53.0% to 68.7%). The Premier League is ahead of La Liga in 64.2% of runs under the less favourable UEFA assumption, so the two aren't separated. These results don't test whether a league strengthened or weakened between seasons.

### Historical placement: 2022/23, rule of 30 December 2026

**Decision.** Publish a comparison for all nine divisions only if the schedule, invented seasons and real checks pass. Use expected points share against the same opponents with equal club weights within divisions and equal weights for the nine divisions. The fitted UEFA effect supplies the headline estimate. Publish the wider 90% ranges and lower shares ahead across the fitted effect and the 50 Elo assumption. A firm verdict needs at least 95.5% ahead under both. The comparison does not measure whether divisions strengthened or weakened from another season.

**Input.** The private file contains 82,509 fixtures from 2018/19 to 2022/23. All 17,061 league matches in the nine divisions have shots for both clubs. The 2018/19 addition includes 330 UEFA main-round matches, 405 qualifying matches, and 47 cup matches between the English or Spanish tiers. Its 12,545 outside league matches give context, with shots for 3,684. Outside divisions do not enter the common opponent pool. We inherit the checked 2019/20 to 2022/23 rows, including summer 2020 games in their proper season. In this window the completed Verona versus Roma and Alcorcón versus Zaragoza matches supply their on-field 0-0 results. The abandoned Belenenses SAD versus Benfica match counts only in the final table. The inherited closed-doors adjustment applies to 2020/21. See the [source checks](DATA.md#historical-placement-inputs-for-202223).

Before registration, we linked 12 clubs that carried different IDs in the ranked divisions and the leagues below them: Amiens, Bolton, Brescia, Caen, Charlton, Chievo, Fortuna Düsseldorf, Guingamp, Hannover, Nürnberg, Paderborn and SPAL. Five other links reconnect North Macedonian clubs' UEFA records to their existing IDs. Sileks had no covered league matches in 2021/22, so its UEFA fixtures that season still have no league membership. The published 2023/24 input shares six of the tier splits as well as the UEFA naming issue. Its export remains the published result of that input; the effect of these changes on that season is unknown.

**Schedule.** Count direct main-round links among the nine without using scores. Qualifiers inform the fit but do not count as direct links. The full schedule and each cut of a division's most-linked club or tied clubs must leave all nine connected, with a direct link left for the cut division. Both second tiers must have a target-season cup match against the top flight. The checked input passes: at least 47 direct links survive each cut, and the 2022/23 cups supply 22 English and eight Spanish matches between tiers.

**Invented seasons.** For this window, run 60 worlds from the first scenario of the [placement rule](#placing-leagues-with-the-new-model-rule-of-29-december-2026) on the exact fixture and shot-availability mask. Use the registered starting settings and covariance to generate results and start each fit from zero. Judge all 60 once. Require a lower coverage bound of at least 85%, an upper wrong-claim bound of at most 5% for pairs within 50 Elo, and zero failed fits. Count numerical failures, including non-finite output. An interrupted job with no result may resume under its original plan.

**Real fit.** Only after the invented checks pass, fit 2022/23 once with the revised settings search, 64 settings and 19,968 draws per UEFA assumption. Apply all real checks in the placement rule, including the exact sampler comparison. Record the outcome either way. A failure withholds the whole season. This rule applies only to 2022/23. Earlier judged results and sealed tests are not rerun.

**Registration.** Seed `2026123011`, code `06918f0824a2c48197b7b221d883b8d4e2cd4f55`, input SHA-256 `48b5e6515d09bcfe8d39d62aa2b7ef1e998dead4a9d96e20daf9b43a6cec0cec`, plan `5898ebf79d1295554e33ade5e47a19f3aaaaeacf345a71ec8ea97411947ee566`. The plan also binds the solver and compiler versions and one BLAS thread per process. Use `python -m research.historical_placement audit <folder> --year 2022` at the registered revision. For `plan`, `try`, `judge` and `run`, pass `--year 2022 --seed 2026123011`. `try` also takes a world number from 0 to 59. The runner requires publication of this plan before simulating.

### Historical placement: 2022/23, result of 30 December 2026

**Schedule: passed.** All nine divisions stayed connected after each most-linked-club cut. At least 47 direct matches remained for the division whose clubs were removed. The 2022/23 cups provided 22 Championship versus Premier League matches and eight Segunda versus La Liga matches.

**Invented seasons: passed.** All 60 fits finished. The 90% share ranges contained the true share 93.3% of the time. The lower bound was 90.8%, above the required 85%. There were seven wrong firm calls in 638 comparisons between divisions within 50 Elo (1.1%). The upper bound was 1.91%, below the 5% limit. The least-covered pair's gap range held the true gap in 85% of the simulations.

**Real checks: passed in all nine divisions.** We fitted the real results once after judging the 60 invented seasons. The 2022/23 portion contains 3,452 league matches, 804 UEFA matches including qualifiers, and 30 cross-tier cup matches. All 3,452 domestic dates, club pairs and capped margins agree with the independently checked scores. The final tables cover 180 clubs and include the points deductions.

| Check | Limit | Result |
| --- | ---: | ---: |
| Largest shift after changing the starting strength | 25 Elo | 8.81 Elo |
| Direct matches left after removing the most-linked club or tied clubs | At least 1 | 47 |
| Largest relative shift from removing evidence, among shifts above 15 Elo | 3.25 times expected | 2.92 times expected |
| Cup calibration for the Championship and Segunda | 2.24 standard deviations | 0.29 and 0.96 |
| Exact sampler average acceptance, lower of the two effects | At least 80% | 93.60% |
| Settings at which exact sampler acceptance falls below 30% | At most 1% | None |
| Largest difference from the exact samples: expected points share | 0.75 points | 0.15 points |
| Largest difference: ends of the 90% share range | 1.5 points | 0.22 points |
| Largest difference: ends of the rank range | 1 place | 1 place |
| Different firm verdicts, where the exact samples are more than two points from the line | None | None |

The biggest removal shift was 27.09 Elo for the Bundesliga when we removed Bayern München's UEFA matches. The cup checks use all five seasons: 146 English and 62 Spanish cross-tier matches. Two verdicts near the line flip in the exact samples: Serie A over Segunda (95.39% to 95.58%) and La Liga over Primeira Liga (95.46% to 95.83%). Both remain too close to call in the published comparison. The largest difference in a gap-range end was 0.53 points.

**What we can say about 2022/23.** Thirteen of 36 pairs clear the 95.5% rule. The Premier League has the highest estimated share at 65.6% (90% range: 58.1% to 72.6%). La Liga is next at 59.5% (51.3% to 67.4%). The Premier League is ahead of La Liga in 79.2% of runs under the less favourable UEFA assumption, so they are too close to call. These comparisons cannot tell us how a division changed from one season to another.

### Historical placement: 2021/22, rule of 31 December 2026

**Decision.** Publish the comparison for all nine divisions only if the schedule, invented seasons and real checks pass. The fitted UEFA effect supplies the headline expected points share against the same opponents, with equal weights for clubs within each division and equal weights for the nine divisions. Publish the wider 90% ranges and the lower share ahead across the fitted UEFA effect and the 50 Elo assumption. A firm verdict needs at least 95.5% ahead under both. The comparison does not test changes in strength between seasons.

**Input.** The corrected private input contains 81,845 matches from 2017/18 through 2021/22. All 17,061 eligible league matches in the nine divisions have shots for both clubs. The 2017/18 addition supplies 330 UEFA main-round matches, 362 qualifiers, 53 cup matches across the English or Spanish tiers and 12,612 outside league matches for context, 3,804 with shots. Outside divisions do not enter the comparison pool. The carried rows retain the completed 0-0 draws in Verona versus Roma and Alcorcón versus Zaragoza, and the continued play or replays of interrupted matches. The abandoned Bochum versus Borussia Mönchengladbach and Belenenses SAD versus Benfica matches appear only in the official 2021/22 tables. The home adjustment for 2020/21 carries over; it does not cover the late 2019/20 matches played behind closed doors. See the [source checks](DATA.md#historical-placement-inputs-for-202122).

We linked six clubs whose names differed between the ranked divisions and other tiers: Brescia, Burton Albion, Charlton Athletic, Fortuna Düsseldorf, Hamburger SV and Nürnberg. Pelister's UEFA and league IDs also match after correcting a country-name difference. KF Tirana's qualifying matches have no league membership in 2017/18 because the covered Albanian results are for the top flight and Tirana played in the second tier. For the fit, the 2017/18 Belenenses team is continuous with Belenenses SAD in 2018/19 because the SAD retained the professional squad and the top-flight place after the split. This uses the ordinary season-to-season transition. The distinct club identities in the standings stay as recorded. These input changes apply only to this window.

**Schedule.** Count direct main-round links among the nine without using results. Qualifiers may inform the fit but do not count as direct links. Require the full schedule and each cut removing a division's most-linked club or tied clubs to leave all nine connected and at least one direct link for the cut division. Also require target-season cup matches linking each second tier to its top flight. Every cut passes, with at least 43 direct links left. The 2021/22 cups give 31 English and 13 Spanish cross-tier matches.

**Invented seasons.** Run 60 worlds from the first scenario of the [placement rule](#placing-leagues-with-the-new-model-rule-of-29-december-2026) on this exact schedule and shot-availability mask. Use the registered starting settings and covariance to generate results and start each fit from zero. Judge all 60 once. Require at least 85% for the lower coverage bound and at most 5% for the upper bound on wrong firm calls among all pairs within 50 Elo, including pairs left unsettled. Require zero failed fits, counting non-finite results as failures. An interrupted attempt with no saved result can resume under the same plan.

**Real fit.** After the schedule and invented seasons pass, fit 2021/22 once with the revised settings search, 64 settings and 19,968 draws per UEFA assumption. Apply every real check in the placement rule, including the exact sampler comparison. Record the result either way. Withhold the whole season on a failure. This rule does not reopen any other judged season or the sealed or weekly confirmation tests.

**Correction before judging.** While checking the next historical window, we found that the outside-league import had treated the Liechtenstein Cup as a league. We stopped the [first registered attempt](https://github.com/AaravJuneja/whole-table/blob/8412fb35c47c612de92422017ec30465e078ae30/EXPERIMENTS.md#historical-placement-202122-rule-of-31-december-2026) before any complete world was saved or judged and before fitting the real results. The corrected input drops the 63 cup matches and removes the resulting false league affiliation from 16 of Vaduz's UEFA qualifiers. The qualifiers themselves still count. Vaduz's Swiss top-flight results remain where covered. The schedule audit and the nine ranked divisions' scores and shot coverage are unchanged. The same context issue affects previously judged inputs; the effect on those rankings is unknown. Those inputs and results remain frozen.

**Outside playoff and venue correction.** Independent review of the next window found that some supporting leagues supplied terminal playoff scores and some nominal home labels did not correspond to a home venue. We stopped the [second registered attempt](https://github.com/AaravJuneja/whole-table/blob/b2c7f14c416a05e004e8dd026214ae7c3851c2d2/EXPERIMENTS.md#historical-placement-202122-rule-of-31-december-2026) after it saved twelve invented seasons. We kept those files without judging them or fitting the real season. The [source audit](DATA.md#historical-placement-inputs-for-202122) sets twelve outside playoff margins to their regulation value, treats San Marino's 784 league games on shared grounds as neutral, and treats the 2018/19 Maltese title decider as neutral. The replacement changes 794 distinct fixtures. The schedule audit is identical, as are all ranked scores, rosters and shots. The replacement uses a fresh seed. No simulation from either earlier attempt counts toward the new judgment.

**Registration.** Seed `2026123104`, runner `a76c2f73d2661c9e50cadaf0e6b5f606a6ad513d`, input SHA-256 `27b495b2cf448201ce75ebf3f02633f091d5167ba1faa4b9660377bb4a71cc6c`, plan `84c474d240f1dc1b6ef0d57205d4a18f2a6ed5c55c3343c28b3328ae47cb0d4f`. The plan also binds the solver and compiler, with one BLAS thread per process. At the registered revision, use `python -m research.historical_placement audit <folder> --year 2021`. For `plan`, `try`, `judge` and `run`, pass `--year 2021 --seed 2026123104`; `try` also takes a world number from 0 to 59. The runner requires publication of this plan before simulating.

### Historical placement: 2021/22, result of 31 December 2026

**Schedule: passed.** All nine divisions stayed connected after each most-linked-club cut, with at least 43 direct matches remaining for the division whose clubs were removed. There were 31 English and 13 Spanish cross-tier cup matches in 2021/22.

**Invented seasons: passed.** All 60 fits completed on the corrected input. The 90% share ranges contained the true share in 500 of 540 cases (92.6%). The lower bound was 90.62%, above the 85% minimum. There were eight wrong firm calls in 596 comparisons between divisions within 50 Elo (1.34%), with an upper bound of 2.17% against the 5% limit. The least-covered pair's gap range contained the true gap in 52 of 60 simulations (86.7%).

**Real checks: all 81 passed.** The one fit used 3,450 target league matches, 815 UEFA matches including qualifiers, and 44 cross-tier cup matches. The 3,450 dates, club pairs and capped margins matched the independently checked scores. The 180 final-table rows reconcile, including both table-only results and all points deductions. The Data page dates the fit in UTC: it finished at 22:58 UTC on 30 December, which was 04:28 in India on 31 December.

| Check | Limit | Result |
| --- | ---: | ---: |
| Largest shift after changing the starting strength | 25 Elo | 8.85 Elo |
| Direct matches left after removing the most-linked club or tied clubs | At least 1 | 43 |
| Largest relative shift from removing evidence, among shifts above 15 Elo | 3.25 times expected | 2.63 times expected |
| Cup calibration for the Championship and Segunda | 2.24 standard deviations | 0.55 and 0.88 |
| Exact sampler average acceptance, lower of the two effects | At least 80% | 94.65% |
| Settings at which exact sampler acceptance falls below 30% | At most 1% | None |
| Largest difference from the exact samples: expected points share | 0.75 points | 0.14 points |
| Largest difference: ends of the 90% share range | 1.5 points | 0.46 points |
| Largest difference: ends of the rank range | 1 place | 1 place |
| Different firm verdicts, where the exact samples are more than two points from the line | None | None |

The largest shift after removing evidence was 30.20 Elo for the Eredivisie when we removed the Conference League. The cup checks use 163 English and 68 Spanish cross-tier matches over five seasons. The largest difference in a gap-range end was 0.76 points. One pair crosses the 95.5% line between the registered comparison and the exact samples: the Bundesliga is ahead of Segunda in 95.54% of runs in the registered comparison, versus 95.08% in the exact samples. The published verdict follows the registered comparison.

**What we can say about 2021/22.** Thirteen of 36 pairs clear the firm threshold. The Premier League has the highest estimate at 64.1% (90% range: 56.5% to 71.3%), followed by La Liga at 60.2% (51.9% to 68.0%). The Premier League is ahead of La Liga in 69.5% of runs under the less favourable UEFA assumption, so their comparison is unsettled. These results do not measure changes in league strength between seasons. The effects of the [outside-context corrections](DATA.md#corrections-to-outside-league-context) on earlier, frozen rankings are unknown.

### Historical placement: 2020/21, rule of 31 December 2026

**Decision.** Publish a comparison of all nine divisions only if the schedule, invented seasons and real checks pass. The fitted UEFA effect supplies the expected points share against the same opponents, with equal club weights within divisions and equal weights for the nine divisions. Publish the wider 90% ranges and lower shares ahead across the fitted UEFA effect and the 50 Elo assumption. A firm verdict needs at least 95.5% ahead under both. This comparison cannot show whether a division strengthened between seasons.

**Input.** The private file contains 81,687 fixtures from 2016/17 to 2020/21. Of the 17,062 eligible league matches in the nine divisions, 15,988 have paired shots, including all 3,452 league matches in 2020/21. There are 1,074 matches without shots in the 2016/17 warm-up: all 306 in the Eredivisie, 306 in the Primeira Liga and 462 in Segunda. The fit uses their observed scores and leaves the shot fields blank. The 2016/17 addition has 330 UEFA main-round matches, 355 qualifying matches, 46 cross-tier cups and 12,676 outside league matches, of which 1,332 have shots. Outside divisions do not enter the comparison pool. The home adjustment for 2020/21 remains in place and does not cover the late 2019/20 matches played behind closed doors. The [source checks](DATA.md#historical-placement-inputs-for-202021) also correct twelve outside playoff margins and the treatment of shared grounds in San Marino and two title deciders.

The club audit links Amiens, Bolton, Brescia, Charlton Athletic, Fortuna Düsseldorf, Hannover, Ingolstadt, Nancy, Nürnberg, Palermo, Pescara and SPAL where their names differed across tiers. The fit also preserves the continuity of the Belenenses professional side across its 2018 split. Zürich's 2016/17 European fixtures have no domestic division in the model because its Swiss second-tier games are outside the covered data. The corrected context carries over from the 2021/22 input, including the exclusion of the Liechtenstein Cup.

**Schedule.** Count direct main-round links without using scores, with qualifiers excluded from that count. Require all nine divisions to stay connected on the full schedule and after each cut of the most-linked club or tied clubs, with a direct link remaining for each cut division. Both second tiers must have cup fixtures against their top flights in 2020/21. The schedule passes with at least 34 direct links left after every cut. The 2020/21 cups supply 31 English and 14 Spanish cross-tier matches.

**Invented seasons.** Run 60 worlds from the first scenario of the [placement rule](#placing-leagues-with-the-new-model-rule-of-29-december-2026) using the exact schedule and the actual shot-availability mask, including the three gaps that span entire divisions in 2016/17. Use the registered starting settings and covariance to generate results and start each fit from zero. Judge the 60 results once. Require at least 85% for the lower coverage bound, at most 5% for the upper wrong-claim bound across all pairs within 50 Elo, and zero failed fits. A non-finite result counts as a failure. An interrupted attempt with no saved result may resume under the same plan. Report the coverage by division, including the Eredivisie, Primeira Liga and Segunda separately, alongside the pooled decision. This evaluates the actual pattern of missing shots under the simulation assumptions.

**Real fit.** After the schedule and invented seasons pass, fit 2020/21 once with the revised settings search, 64 settings and 19,968 draws per UEFA assumption. Apply all real checks in the placement rule, including the exact sampler comparison. In both real and invented fits, the model learns club spreads from matches before 10 June 2020. The 672 ranked league matches played on or after that date in 2019/20 still inform the main fit. Record the result either way and withhold the season if it fails. Other judged seasons and the sealed and weekly confirmation tests stay frozen.

**Registration.** Seed `2026123103`, runner `a76c2f73d2661c9e50cadaf0e6b5f606a6ad513d`, input SHA-256 `217b9aca399be25266d7ee0292f0dbecd440a6bca0c2d29dbfe0533dc921d1fe`, plan `3ada398ae5f5870cb9f3bee3de17d0ec64d9235cf20e09a1dce015ed198760a7`. The plan binds the solver and compiler, with one BLAS thread per process. Use `python -m research.historical_placement audit <folder> --year 2020` at the pinned revision. For `plan`, `try`, `judge` and `run`, pass `--year 2020 --seed 2026123103`; `try` also takes a world number from 0 to 59. Publish the plan first and run it after the 2021/22 attempt is resolved. The earlier draft was never run.

### Historical placement: 2020/21, result of 31 December 2026

**Schedule: passed.** The nine divisions stayed connected after each most-linked-club cut. At least 34 direct matches remained for the division whose most-linked club or tied clubs were removed. The season had 31 English and 14 Spanish cross-tier cup matches.

**Invented seasons: passed.** All 60 fits finished. The 90% share ranges contained the true share in 519 of 540 cases (96.1%). The lower bound was 94.38%, above the 85% minimum. There were eight wrong firm calls in 574 comparisons between divisions within 50 Elo (1.39%). The upper bound was 2.57%, below the 5% limit. The least-covered pair's gap range held the true gap in 55 of 60 worlds (91.7%).

| Division | Share ranges that held the answer |
| --- | ---: |
| Premier League | 56/60 |
| Championship | 58/60 |
| Bundesliga | 56/60 |
| Serie A | 58/60 |
| Ligue 1 | 59/60 |
| Eredivisie | 59/60 |
| Primeira Liga | 56/60 |
| La Liga | 59/60 |
| Segunda | 58/60 |

**Real checks: all 81 passed.** The one fit used 3,452 target league matches, 536 UEFA matches including qualifiers, and 45 cross-tier cup matches. All target league dates, club pairs and capped margins match the independently checked scores, and all 180 final-table rows reconcile. The fit finished at 00:39 UTC on 31 December. The [input notes](DATA.md#historical-placement-inputs-for-202021) explain the awards and deduction and the treatment of the interrupted previous season.

| Check | Limit | Result |
| --- | ---: | ---: |
| Largest shift after changing the starting strength | 25 Elo | 10.02 Elo |
| Direct matches left after removing the most-linked club or tied clubs | At least 1 | 34 |
| Largest relative shift from removing evidence, among shifts above 15 Elo | 3.25 times expected | 2.48 times expected |
| Cup calibration for the Championship and Segunda | 2.24 standard deviations | 0.06 and 0.03 |
| Exact sampler average acceptance, lower of the two effects | At least 80% | 94.38% |
| Settings at which exact sampler acceptance falls below 30% | At most 1% | None |
| Largest difference from the exact samples: expected points share | 0.75 points | 0.09 points |
| Largest difference: ends of the 90% share range | 1.5 points | 0.38 points |
| Largest difference: ends of the rank range | 1 place | None |
| Different firm verdicts, where the exact samples are more than two points from the line | None | None |

The largest shift after removing evidence was 29.90 Elo for Ligue 1 when we removed its most-linked club. The cup checks use 164 English and 69 Spanish cross-tier matches over five seasons. The largest difference in a gap-range end was 0.93 points. The exact samples agreed with all 36 registered verdicts. The largest simulation standard error at a share-range endpoint was 0.22 percentage points for the registered samples and 0.25 for the exact samples.

**Input limitation.** The fit includes 437 [supporting matches from the delayed 2019/20 season assigned to 2020/21](DATA.md#corrections-to-outside-league-context). It also includes 13 unplayed rows across the two season labels. All are outside the nine ranked divisions. Their effect on the ranking is unknown.

**What we can say about 2020/21.** Fourteen of 36 pairs clear the firm threshold. The Premier League has the highest estimate at 65.7% (90% range: 58.1% to 72.8%), followed by La Liga at 61.8% (53.6% to 69.4%). The Premier League is ahead of La Liga in 68.8% of runs under the less favourable UEFA assumption, so their comparison is unsettled. These results do not measure changes in league strength between seasons.

### Historical placement: 2019/20, rule of 1 January 2027

**Decision.** Publish all nine divisions only if the schedule, invented seasons and real checks pass. Compare expected points share against the same opponents, giving equal weight to the nine divisions and to the clubs within each division. Use the fitted UEFA effect for the headline estimates. Publish the wider 90% ranges and the lower shares ahead under the fitted UEFA effect and the 50 Elo assumption. A firm verdict needs at least 95.5% ahead under both. These comparisons cannot show changes in strength between seasons.

**Input.** The private window from 2015/16 to 2019/20 contains 81,698 fixtures, including 17,062 matches in the ranked leagues. Of these, 14,914 have paired shots, including all 3,277 played 2019/20 league matches. The held Eredivisie, Primeira Liga and Segunda files for 2015/16 and 2016/17 supply scores alone. The 175 cancelled Ligue 1 and Eredivisie matches enter neither the fit nor the count of fixtures still to come. Their final tables use the official order. The [input notes](DATA.md#historical-placement-inputs-for-201920) describe the source checks and corrections.

**Venue and attendance.** Use zero venue effect for scheduled shared grounds in Andorra, Gibraltar and San Marino throughout the window, with the verified Encamp exceptions. In Slovakia, apply it to five documented shared-ground fixtures in 2019/20. In Ukraine, audit the 2019/20 restart and European playoff. Give the home term to the club that hosted in the documented fixture exceptions, including hosts at temporary and reserve grounds. The five reversed hosts keep the recorded club order and score and enter on scores alone. Other venue designations, including UEFA and shared grounds in ranked leagues, retain their held treatment.

For verified COVID-era closures in 2019/20 starting on 27 February, add a shared closure shift with a mean-zero prior and standard deviation of 0.2. Staff, accreditation and sponsor invitations alone do not establish supporter admission. Apply half the shift to the two-part Rayo versus Albacete fixture. A neutral match has zero home and closure effects. The input has 1,798 full closures, including 44 neutral matches, one half closure and 1,092 venue-only annotations. The admission audit covers April through August plus selected pre-suspension cases. Unresolved admission keeps the recorded venue and adds no closure adjustment. The fitted shift describes the matches under the model and cannot establish a causal crowd effect. The independent July Elo prior still uses 65 Elo for the nominal home side. Learn club spreads from seasons before the target. Carry the venue and closure coefficients through result generation, settings, fits, evidence cuts, exact samples and the cup checks.

**Schedule.** Without using scores, require the nine divisions to stay connected on the full schedule and after removing each division's most-linked club or tied clubs. Count only main-round direct links. The audit finds at least 42 links after every cut and 29 English and 13 Spanish cross-tier cup matches in the target season.

**Invented seasons.** Run 60 worlds from the first scenario of the [placement rule](#placing-leagues-with-the-new-model-rule-of-29-december-2026) using the exact schedule and shot-availability mask. Generate results with the registered settings and covariance and start each fit from zero. Require a lower range-coverage bound of at least 85%, an upper wrong-firm-call bound of at most 5% for pairs within 50 Elo and zero failed fits. Non-finite results fail. Report pooled and per-division coverage over all 60 worlds, counting failed fits as misses. Use up to four workers with one BLAS thread each and the memory admission check. Judge once and resume only interrupted worlds that never saved a result.

**Real fit.** After the schedule and invented seasons pass, run the real fit once with 64 settings, 19,968 draws per UEFA assumption and all registered checks. Require at least 80% average exact-sampler acceptance and at most 1% of settings below 30% acceptance separately under each UEFA assumption. The five-season cup pools include 164 English and 71 Spanish ties. Save the real result either way and publish only if it passes. Recover lost artifacts from the original run after a stage completes. Other judged historical, sealed, weekly and live forecast results stay frozen.

**Registration.** Seed `2026123105`, runner `349dc2625b304609faa4b39d1c0603e52ca5b5dd`, input SHA-256 `b8a576f2681c0bb95da69972e0bea304c9fb7c74721792c28cc9e2bbd6af6659`, plan `e3ba71f0d8ba5325439f4cabf4c6c8af821fdb51cf9d4de747ae763565cd1e84`. The plan binds the solver and compiler and requires one BLAS thread per worker. Use `python -m research.historical_placement audit <folder> --year 2019` on the pinned runner. The launcher passes the year, seed and published plan to each stage and checks the 2020/21 result before starting. The schedule and source checks ran before registration; no invented seasons or real fit had started.

| Private artifact | SHA-256 |
| --- | --- |
| Reviewed rule draft | `99998804486256a21316e8f83c31042607dced5b8cecb49c7c4ace3a982803ed` |
| Launcher | `fecffdaf7d3a21530ccd835c5e563136c143042d045476db6646226aa27b9a85` |
| Venue and closure ledger | `d393d7fab14b04ce97d581f82f0215a4992f9490abe2c9e6995fc7c2384561af` |
| Restricted admission ledger | `ddd7c5d64ed45f05b3a9b2884856645eba7c304de3f444f6081e1a9d28f13b4c` |
| Unrestricted admission ledger | `bf18753fa3e0460b80c6384d58cec9872c8ef0ab7b24b643495b39cc381fa3ef` |
| Unresolved admission ledger | `53547b96fa028e38ea5e2c2adebe67a5723867403bdd4d9cdc08011d9e8cb48c` |
| Cancelled fixture ledger | `c23c681884eb28cadc328f9540107fc94d74ed90c131181a031ed1887245319f` |
| Verified table base | `5689868254c6e3cf4b3256ccd58738c0c0b90be7ddfce2a2e75d518eb6971468` |

### Historical placement: 2019/20, result of 1 January 2027

The [registered plan](#historical-placement-201920-rule-of-1-january-2027) passed. The 2019/20 export has JSON content digest `cc15063b5996924a274fe14bd99154d172f20f4c5b4928c8aaf55bf4085470b5`.

**Schedule: passed.** All nine divisions stayed connected after each most-linked-club cut, with at least 42 direct links left for the division cut. There were 29 English and 13 Spanish cross-tier cup matches in 2019/20.

**Invented seasons: passed.** The 90% ranges held the answer in 497 of 540 cases (92.0%); the lower bound was 89.73%. There were 19 wrong firm calls in 635 comparisons between divisions within 50 Elo (2.99%); the upper bound was 4.49%. No fit failed. The least-covered pair's gap range held the answer in 50 of 60 worlds (83.3%).

| Division | Share ranges that held the answer |
| --- | ---: |
| Premier League | 52/60 |
| Championship | 54/60 |
| Bundesliga | 55/60 |
| Serie A | 57/60 |
| Ligue 1 | 58/60 |
| Eredivisie | 56/60 |
| Primeira Liga | 56/60 |
| La Liga | 55/60 |
| Segunda | 54/60 |

**Real checks: all 81 passed.** The single fit used 3,277 target league matches, 721 UEFA matches including qualifiers and 42 cross-tier cup matches. The independently checked tables cover 180 clubs. Ligue 1's 101 cancellations and the Eredivisie's 74 appear in the archive's evidence without counting as games still to come.

| Check | Limit | Result |
| --- | ---: | ---: |
| Largest shift after changing the starting strength | 25 Elo | 8.36 Elo |
| Direct matches left after removing the most-linked club or tied clubs | At least 1 | 42 |
| Largest relative shift from removing evidence, among shifts above 15 Elo | 3.25 times expected | 2.30 times expected |
| Exact sampler average acceptance under each UEFA assumption | At least 80% | 94.48% and 94.70% |
| Settings with exact sampler acceptance below 30%, under either assumption | At most 1% | None |
| Largest difference from the exact samples: expected points share | 0.75 points | 0.28 points |
| Largest difference: ends of the 90% share range | 1.5 points | 0.25 points |
| Largest difference: ends of the rank range | 1 place | 1 place |
| Different firm verdicts where the exact samples are more than two points from the line | None | None |
| Cup calibration for the Championship and Segunda | 2.24 standard deviations | 0.29 and 0.07 |

The largest removal shift was 22.89 Elo for the Eredivisie when its most-linked club was removed. The cup checks use 164 English and 71 Spanish ties over five seasons. The exact samples agree with 34 of 36 verdicts. Ligue 1 ahead of the Eredivisie crosses from 95.58% to 95.48%, and La Liga ahead of Ligue 1 crosses from 95.36% to 95.80%. The archive follows the registered draws. The largest difference in a gap-range end was 0.52 points.

**What we can say about 2019/20.** Thirteen of 36 pairs clear the firm threshold. La Liga leads with an estimated 63.6% expected points share (90% range: 55.6% to 70.8%). The Premier League follows at 61.8% (54.1% to 69.1%). La Liga is ahead in 59.0% of paired draws under the less favourable UEFA assumption, so the pair is unsettled. These comparisons cannot show changes in strength between seasons.

### Historical placement: 2018/19, rule of 1 January 2027

**Decision.** Publish all nine divisions only if the schedule, invented seasons and real checks pass. Use expected points share against the same opponents, weighting divisions equally and clubs equally within each division. Use the fitted UEFA effect for the headline estimate and the wider 90% ranges across the fitted effect and the 50 Elo assumption. Report the lower share ahead. A firm verdict requires the same division to be ahead in at least 95.5% of paired draws under both assumptions. These comparisons cannot establish changes of strength between seasons.

**Input.** The 2014/15 to 2018/19 window contains 83,885 fixtures. Of 17,236 played matches in the ranked divisions, 14,014 have paired shots, including all 3,430 played target matches. The target also has 405 UEFA qualifiers, 330 UEFA main-round matches and 47 cross-tier cup matches. Count completed matches once on their completion date, using goals by the end of regulation. Awards for unplayed or unfinished matches stay with the standings. Exclude the completed Pembroke versus Mosta match formally annulled for interference with play. Follow the [source checks](DATA.md#historical-placement-inputs-for-201819) for identity joins and outside-league exclusions. Independent review caught administrative results in the first two draft inputs, neither of which was fitted or simulated.

**Venue.** Preserve the home effect for verified alternate hosts and keep the original home and away ordering in UEFA, including at neutral grounds. Use zero home effect at the two 2014/15 UEFA finals, the six UEFA ties moved to Cyprus, the Reading versus Arsenal FA Cup semifinal at Wembley, documented shared domestic grounds in Andorra, Gibraltar and San Marino, and the checked Ukrainian shared-ground case. Keep the carried Encamp exceptions and other checked venue designations. The window has no COVID closure shift. The separate July Elo prior keeps its 65 Elo nominal home term. Learn club spreads from the seasons before the target.

**Schedule.** Before fitting, require connectivity among all nine divisions on the full schedule and after each division's most-linked club cut, including tied clubs. Require positive direct evidence after each cut and both cross-tier cup pools in every season. Count only main-round direct links. The observed minimum across the cuts is 42. The English and Spanish pools contain 33 and 14 target ties and 167 and 70 over the full window.

**Invented seasons.** Use the first scenario of the [placement rule](#placing-leagues-with-the-new-model-rule-of-29-december-2026) for 60 worlds on the exact fixture and shot-availability schedule. Use the registered settings and covariance and start each fit from zero. Require a lower coverage bound of at least 85% for the 90% share ranges, an upper wrong-firm-call bound of at most 5% for divisions within 50 Elo, and zero failed fits. Non-finite output fails. Report pooled and per-division coverage over all 60 worlds, including failures as misses, and report the least-covered gap. Use one BLAS thread per worker, at most four workers and a 900 MB memory reserve. Resume interrupted worlds only if no result was saved and judgment has yet to start. Record the start of judgment and judge once.

**Real fit.** After the schedule and invented seasons pass, fit the fixed input once with 64 settings and 19,968 draws per UEFA assumption. Record the start before the fit, apply every real placement check, and require at least 80% average exact-sampler acceptance and at most 1% of settings below 30% acceptance separately under each assumption. Save and report the result either way. Recover lost judgments or real results from their original artifacts. Publish the archive only from a passing result and the independently checked tables. Previous judged seasons and the sealed, weekly and live tests stay frozen.

**Registration.** Seed `2027010102`, runner `5ac00ac6eb01ee5d5b18b2e1b98dcdd619bec1d0`, input SHA-256 `d9922fbc39909c46c31f955df061a1d562f79edbbb6ca3b650c2d4b12f53dc3b`, plan `a05c233704b5b8a75c66e350d906b384a6dc00860d8b10aa5ea4db67f92281de`. The plan binds the runner, input, seed and numerical environment. Run `python -m research.historical_placement audit <folder> --year 2018` in the pinned checkout to verify the schedule. The launcher requires the published plan and checks the 2019/20 result before running. We stopped the previous registration's simulation queue after finding the Wembley venue error. No world result was saved or inspected, no judgment or real fit began, and the seed stays fixed.

| Private artifact | SHA-256 |
| --- | --- |
| Held 2014/15 supporting-file digests | `6bb53caf605ee390c0c0e3b7d9b174eddbdf506641673707eb9183bc9d2a08f8` |
| Audited 2014/15 UEFA fixture ledger | `1fd1892fd909983c4f32bcf9ab33882511b151a2854178d7827e612bdead2688` |
| Audited 2014/15 cross-tier cup ledger | `123e277cf08a7b5f3a8f899dd23b3fc4ee6b7fcb8d6cb6b24eeff4fc4938a2dd` |
| Five-season cross-tier cup venue ledger | `8c651419e8c7e39693e18e0615f3e51116273d753c2ad530af60a1f3f03fec54` |
| Verified 2018/19 table base | `91c06bffb3353dde40b56888a047d8c5fbf21269cedea6744fb58677a122df59` |
| Follow-up source annotations | `e0336586092a91f275b0376ed4a535ac797396375c5aa4f1046b22619a116631` |
| Annotation dispositions | `0af5113b759c6f031efff387407ec59f0d384e0027a4c0ef343cf8923761e606` |
| Individual follow-up rulings with source links | `cf3a55604f04f8fafbcee7b7e79b6fde0b642c5a54f9965b87a73c6278693fac` |
| Follow-up reconciliation script | `9d2db70987278aa363908eaee34aa9760379652bac80ad1a8c78ae542300a4d8` |
| Launcher | `d4399dc6dbff8ab84b1b4be6add9f49787e5ceadff2f018507d0b38f9e741f10` |
| Python launcher | `e3d25003eccbdaae24a9394fa5a0908d4c79ccd4fc90211cbdfbd1b0a44a70d6` |

### Historical placement: 2018/19, result of 1 January 2027

The [registered plan](#historical-placement-201819-rule-of-1-january-2027) passed. The 2018/19 export has JSON content digest `79766060f246a6f158a51090712a0dbd2053cf6ed9860c3a8cddd329a67d97c4`.

Review of the 2017/18 input later found at least 16 broken season-to-season links in the judged 2018/19 window. The affected clubs include Milton Keynes Dons, Burton Albion, Ingolstadt, Nürnberg, Paderborn, Fortuna Düsseldorf, Nancy, Évian, Gazélec Ajaccio, Carpi, Cesena, Brescia and Pescara. Each break gave a continuing club the wider entrant prior. The effect on the published comparison is unknown; the fit stays frozen.

**Schedule: passed.** All nine divisions stayed connected after each most-linked-club cut, with at least 42 direct matches left. Each of the five seasons contains cross-tier matches from both cup pools, including 33 English and 14 Spanish ties in 2018/19.

**Invented seasons: passed.** The 90% share ranges held the answer in 513 of 540 cases (95.0%); the lower bound was 93.24%. There were six wrong firm calls in 630 comparisons between divisions within 50 Elo (0.95%); the upper bound was 1.54%. No fit failed. The least-covered pair's gap range held the answer in 54 of 60 worlds (90.0%).

| Division | Share ranges that held the answer |
| --- | ---: |
| Premier League | 59/60 |
| Championship | 59/60 |
| Bundesliga | 58/60 |
| Serie A | 54/60 |
| Ligue 1 | 58/60 |
| Eredivisie | 56/60 |
| Primeira Liga | 58/60 |
| La Liga | 55/60 |
| Segunda | 56/60 |

**Real checks: all 81 passed.** The single fit used 3,430 target league matches, 735 UEFA matches including qualifiers and 47 cross-tier cup matches. The independently checked tables cover 180 clubs. The Bolton versus Brentford award and Reus's 21 unplayed fixtures count only in the standings, which also reflect the points deductions for Birmingham City, Chievo and Reus.

| Check | Limit | Result |
| --- | ---: | ---: |
| Largest shift after changing the starting strength | 25 Elo | 6.77 Elo |
| Direct matches left after removing the most-linked club or tied clubs | At least 1 | 42 |
| Largest relative shift from removing evidence, among shifts above 15 Elo | 3.25 times expected | 2.22 times expected |
| Exact sampler average acceptance under each UEFA assumption | At least 80% | 93.43% and 94.00% |
| Settings with exact sampler acceptance below 30%, under either assumption | At most 1% | None |
| Largest difference from the exact samples: expected points share | 0.75 points | 0.13 points |
| Largest difference: ends of the 90% share range | 1.5 points | 0.52 points |
| Largest difference: ends of the rank range | 1 place | None |
| Different firm verdicts where the exact samples are more than two points from the line | None | None |
| Cup calibration for the Championship and Segunda | 2.24 standard deviations | 0.02 and 0.58 |

The largest removal shift was 27.12 Elo for the Eredivisie when its most-linked club was removed. The cup checks use 167 English and 70 Spanish ties over five seasons. The exact samples agree with all 36 verdicts. The largest difference in a gap-range end was 0.91 points.

**What we can say about 2018/19.** Sixteen of 36 pairs clear the firm threshold. La Liga has the highest estimate at 65.5% expected points share (90% range: 57.7% to 72.1%). The Premier League follows at 62.1% (55.0% to 69.0%). La Liga is ahead in 67.1% of paired draws under the less favourable UEFA assumption, leaving the pair unsettled. These comparisons cannot show changes in strength between seasons.

### Historical placement: 2017/18, rule of 2 January 2027

**Decision.** Release all nine divisions only if the schedule, invented seasons and real fit pass. Compare expected points share against common opponents, weighting divisions equally and clubs equally within each division. The headline uses the fitted UEFA effect. Show the wider 90% ranges and lower proportion ahead across the fitted effect and the 50 Elo assumption. A firm verdict needs the same side ahead in at least 95.5% of paired draws under both assumptions. These estimates cannot measure changes between seasons.

**Input and venues.** The 2013/14 to 2017/18 window contains 84,140 fixtures. Of 17,192 played matches in the nine divisions, 12,962 have paired shots. All 3,452 target league matches have shots for both clubs; the target also contains 362 UEFA qualifiers, 330 main-round UEFA matches and 53 cross-tier cups. Count completed matches once on the date of completion with regulation margins, including 15 games annulled for withdrawal or league eligibility in the added 2013/14 season. Supporting-league coverage in the four carried seasons still omits some played matches later annulled. Unplayed and unfinished awards stay with the standings. Exclude matches annulled for interference with play, including Bylis versus Laçi, and standalone promotion or relegation deciders outside the held league coverage. Keep each fixture's recorded home and away order. Ordinary and alternate hosts retain their home effect. The [source audit](DATA.md#historical-placement-inputs-for-201718) documents the neutral fixtures, including six short-notice Ukrainian relocations to third-party grounds, and two relocated fixtures for which visiting Dynamo Kyiv gets the home effect at its Olympic Stadium. There is no separate attendance effect in this window, including for Ukrainian games closed to supporters in May 2014. The July Elo prior retains its nominal-home 65 Elo term and club spreads are learned before the target.

**Schedule.** Require all nine divisions to stay connected after each division's most-linked-club cut, including tied clubs. Count only main-round direct links and require some to remain after every cut. Require both cross-tier cup pools in all five seasons. The fewest direct matches remaining in a cut is 38. There are 39 English and 14 Spanish cross-tier ties in the target, and 163 and 68 across the window.

**Invented seasons.** Apply the [registered placement rule](#placing-leagues-with-the-new-model-rule-of-29-december-2026) to 60 new worlds from its first scenario, using the exact schedule, shot mask, settings and covariance. Start each fit from zero. Count failed or non-finite fits as misses and require zero failed fits. Require at least an 85% lower bound for coverage of the 90% ranges and at most a 5% upper bound for wrong firm comparisons within 50 Elo. Report pooled and per-division coverage and the least-covered gap. Use one BLAS thread per worker and start up to four worlds at once, leaving 900 MB available after allowing for the incoming worker and further growth of active workers. An interrupted world can resume before judgment only if it saved no result. Seal the judgment's start and judge once.

**Real fit.** Only after the first two gates pass, seal the real fit's start and run once with 64 settings and 19,968 draws per UEFA assumption. Require every real placement check to pass, plus at least 80% mean exact-sampler acceptance and at most 1% of settings under 30% acceptance separately for each assumption. Report the outcome either way. Recover a lost result from its original artifacts. Only a pass can supply an archive export. The other judged seasons and the sealed, weekly and live confirmation tests stay frozen.

**Registration.** Seed `2027010201`, runner `2d7c47ec1208d93dbe856ffb8cf8b18f3f3bf175`, input SHA-256 `db259eddf7122ed71b62c13aea0d2cd34a4ac0ea7fbe16c0be0533469258c5cb`, plan `2e4204012417f2219b76ad945ff35d743f14fbe3b5714b012959973d202746e4`. The plan binds the runner, input, seed and numerical environment. Use `python -m research.historical_placement audit <folder> --year 2017` in the pinned checkout for the schedule check. The launcher requires the published plan and verifies the 2018/19 result before starting. Independent review of the draft found split club identities, missing played results and venue corrections. The earlier draft inputs were replaced before any simulation or fit. The source files and mixed data stay private.

| Private artifact | SHA-256 |
| --- | --- |
| 2013/14 held supporting-file digests | `908f0450e03a4e3ad1114573e6b3b42ac29b302c1b9352f81291f7def5a734cd` |
| 2013/14 UEFA score and venue ledger | `7cadb2f92ddec37e0e7f59b3eb6682f829554c91f809c695092d3a5cecab687f` |
| 2013/14 cross-tier cup ledger | `f27d95709e6ceae179654a340caab8a41a7467c96fb4680f542e12735420407b` |
| 2013/14 cup venue ledger | `727c1c9529dfb9be32e987de34658ea452c42e9db75f1cded54a621a27eb923e` |
| Supporting-league source annotations | `fee4ac4998924855f3a8d0c40bc989e7a74703e57c97898fe7b7ac5f6e70352a` |
| 2017/18 verified table base | `150672d5a2011bacaf111fa85f06f93976cbf848338b1d5574efb2699277bb70` |
| Assembly script | `6a3b17dfea0f1e10ffe6587a9f532d92a51568a3b6806b3cc282a028e69314e9` |
| Score-blind schedule audit | `ec239feec68d3c5b9f4d081803f81cd39a7d69674c40ee7600d02c92c82a291f` |
| Placement launcher | `50acd6ba96ed288aeae5396015fb14c2270cb5e5e93d4563d3cc8f0c6b5a30fe` |
| Python launcher | `e3d25003eccbdaae24a9394fa5a0908d4c79ccd4fc90211cbdfbd1b0a44a70d6` |

### Historical placement: 2017/18, result of 2 January 2027

The [registered plan](#historical-placement-201718-rule-of-2-january-2027) passed. The 2017/18 export has JSON content digest `1ee1e109a185f69ed9819a9ed7022b6896a943552e86b419b26538455d1ea09d`.

**Schedule: passed.** All nine divisions stayed connected after each most-linked-club cut, with at least 38 direct matches left. Both cross-tier cup pools are present in all five seasons, with 39 English and 14 Spanish ties in 2017/18.

**Invented seasons: passed.** The 90% share ranges held the answer in 504 of 540 cases (93.3%), with a 90.99% lower bound. There were nine wrong firm calls among 638 comparisons between divisions within 50 Elo (1.41%), with a 2.23% upper bound. No fit failed. The least-covered pair's gap range held the answer in 53 of 60 worlds (88.3%).

| Division | Share ranges that held the answer |
| --- | ---: |
| Premier League | 56/60 |
| Championship | 56/60 |
| Bundesliga | 60/60 |
| Serie A | 55/60 |
| Ligue 1 | 57/60 |
| Eredivisie | 54/60 |
| Primeira Liga | 56/60 |
| La Liga | 56/60 |
| Segunda | 54/60 |

After the first 22 worlds were saved, the queue resumed using a worker memory estimate based on observed peak usage. The resumed launcher's private SHA-256 is `cec1e87d1603cc0a4bf4580ca91af32cb2444434015ae0fc897cab36ea8e549c`. The runner, input, seed, result checks and 900 MB system reserve stayed the same. All 60 worlds were saved and judged together once.

**Real checks: all 81 passed.** The single fit used 3,452 target league matches, 692 UEFA matches including qualifiers and 53 cross-tier cup matches. The independently verified standings include all 180 clubs. They list Belenenses under its 2017/18 identity. The fit follows the professional squad across the later split.

| Check | Limit | Result |
| --- | ---: | ---: |
| Largest shift after changing the starting strength | 25 Elo | 5.39 Elo |
| Direct matches left after removing the most-linked club or tied clubs | At least 1 | 38 |
| Largest relative shift from removing evidence, among shifts above 15 Elo | 3.25 times expected | 2.25 times expected |
| Exact sampler average acceptance under each UEFA assumption | At least 80% | 94.85% and 94.83% |
| Settings with exact sampler acceptance below 30%, under either assumption | At most 1% | None |
| Largest difference from the exact samples: expected points share | 0.75 points | 0.18 points |
| Largest difference: ends of the 90% share range | 1.5 points | 0.38 points |
| Largest difference: ends of the rank range | 1 place | None |
| Different firm verdicts where the exact samples are more than two points from the line | None | None |
| Cup calibration for the Championship and Segunda | 2.24 standard deviations | 0.73 and 0.12 |

The largest removal shift was 27.68 Elo for the Premier League when the Champions League links were removed. The cup checks use 163 English and 68 Spanish ties over five seasons. The largest difference in a gap-range end was 0.77 points. Exact sampling differs on one pair: it puts Segunda ahead of the Eredivisie in 95.725% of paired draws under the less favourable UEFA assumption. The published fit puts it at 95.498%, so the archive leaves the pair unsettled.

**What we can say about 2017/18.** Sixteen of 36 pairs clear the firm threshold. La Liga has the highest estimate at 65.6% expected points share (90% range: 57.6% to 72.0%). The Premier League follows at 61.2% (53.8% to 68.2%). La Liga is ahead in 70.3% of paired draws under the less favourable UEFA assumption, leaving the pair unsettled. These comparisons cannot show changes in strength between seasons.

### Historical placement: 2016/17, rule of 2 January 2027

**Question.** Can the [placement method](#placing-leagues-with-the-new-model-rule-of-29-december-2026) compare all nine divisions in 2016/17? Give clubs equal weight within their division and divisions equal weight in the common opponent pool. A firm verdict requires the same division ahead in at least 95.5% of paired draws under both UEFA assumptions. Publish the lower support and wider 90% ranges. No result here measures a change in strength across seasons.

**Input.** The window spans 2012/13 to 2016/17: 84,001 fixtures, including 17,125 played league matches in the nine divisions and 11,887 paired shot records there. In 2016/17 the independently checked standings cover 180 clubs. The fit uses 3,451 played league matches with 2,377 shot pairs, 355 UEFA qualifiers, 330 UEFA main-round games and 46 cross-tier cup ties. The game counts once on its completion date and the margin stops when regulation ends. The standings use official awards; the fit uses the completed score when there is one. See the [source checks](DATA.md#historical-placement-inputs-for-201617).

**Schedule.** All nine most-linked-club cuts must leave the division graph connected and leave direct matches for the affected division. Both cross-tier cup pools must appear in all five seasons. The score-blind audit confirms at least 36 direct matches after each cut, with 32 English and 14 Spanish cross-tier ties in the final season.

**Invented seasons.** Use 60 new worlds from the first registered scenario on this schedule and shot-availability mask, with the existing simulation settings and covariance. Start each fit from zero. Require at least an 85% lower bound for coverage of the 90% share ranges, at most a 5% upper bound on wrong firm calls among comparisons within 50 Elo, and zero failed or non-finite fits. Failures count as misses. Report pooled and per-division coverage and the least-covered gap. Use one BLAS thread per worker and up to four workers while leaving 900 MB available after allowing for the incoming worker and active workers' remaining growth. Judge once and seal the start of judgment. A world that saved no result can resume before judgment starts.

**Real fit.** If both gates pass, seal the start and fit once with 64 settings and 19,968 draws under each UEFA assumption. Require every real placement check to pass, including an exact-sampler mean acceptance of at least 80% and no more than 1% of settings under 30% acceptance, separately under both UEFA assumptions. Recover a lost artifact from the original run. Record the outcome either way and publish an archive only on a pass. Earlier judgments and the sealed, weekly and live forecast tests stay frozen.

**Registration.** Seed `2027010202`, runner `a56e050fe6c7ff8bd223cbcc2431f9367b4f19bd`, input SHA-256 `6b4074b7bbc52526f987eb533190f1ea1e65314e759da4e65e93ed22f6bead1d`, plan `60e99deb7bc31cf0bdbc344311bf242595ff7802908ece0fdd3619d174d6f4bf`. The plan binds the runner, input, seed and numerical environment. Use `python -m research.historical_placement audit <folder> --year 2016` for the score-blind check. The launcher requires this published registration and the passing 2017/18 artifact. Review caught a split Arsenal Kyiv identity in the draft input. The join was made before any simulation or fit, and the score-blind audit stayed the same. The match file and source ledgers stay private.

| Private artifact | SHA-256 |
| --- | --- |
| 2012/13 held supporting-file digests | `0777e9bebd137bbb3ec3d2e681340b32f8e7a4b6640020cd957b75ca52d63a1e` |
| 2012/13 UEFA score and venue ledger | `22e8662314a67a1f007de634e551d65f0c1d989337a9a44e1de99fb334715af2` |
| 2012/13 cross-tier cup ledger | `f3ac0e43825c4484b83e57fe83b724a97177942a3fd58ae51089e33441528b3f` |
| 2012/13 cup venue ledger | `c3a659c2ece87d34480037a6552dc26987e28618bfece543634bc1914113434f` |
| Supporting-league source annotations | `ab47dfd4b17f450848067abe5d588e76c7a6d6cd78f644714dd572b36caf4894` |
| Supporting-league decisions | `96800025b2e008776354fb878b3b3d9d19ae0dde6e2eacd91c1fbc69532089a7` |
| 2016/17 verified table base | `1edb1f3eb4c64677390a03531bc368f79aca04b35f4a2cfba75c43e4c135c0be` |
| Assembly script | `32e61c4b0b375e87d49af1b819777982c48e46005b481b4eac9dce562d7fafcf` |
| Score-blind schedule audit | `652798a33dd1ddfdeee95944be64cc0c47152c59e319fc55eb552f4a4cddbe82` |
| Placement launcher | `881c69de7c098cb09c9078b5d5a209eb079bb7929f78f52981fc8eabb44c67eb` |
| Worker queue from 2017/18 | `cec1e87d1603cc0a4bf4580ca91af32cb2444434015ae0fc897cab36ea8e549c` |
| Python launcher | `e3d25003eccbdaae24a9394fa5a0908d4c79ccd4fc90211cbdfbd1b0a44a70d6` |

### Historical placement: 2016/17, result of 2 January 2027

**Schedule: passed.** The graph stayed connected after all nine most-linked-club cuts, with at least 36 direct matches left after each. Both cross-tier cup pools appear in all five seasons.

**Invented seasons: passed.** The 90% share ranges held the answer in 510 of 540 cases (94.4%), with a 92.38% lower bound. There were nine wrong firm calls among 636 comparisons within 50 Elo (1.42%), with a 2.18% upper bound. No fit failed. The least-covered gap held the answer in 53 of 60 worlds (88.3%).

| Division | Share ranges that held the answer |
| --- | ---: |
| Premier League | 55/60 |
| Championship | 58/60 |
| Bundesliga | 58/60 |
| Serie A | 55/60 |
| Ligue 1 | 58/60 |
| Eredivisie | 58/60 |
| Primeira Liga | 57/60 |
| La Liga | 55/60 |
| Segunda | 56/60 |

The launcher checked the 900 MB reserve when admitting each worker. Available memory fell below that reserve while other workloads were running, with a lowest sample of 106,276 KiB. All 60 worlds saved results and were judged together once. The private judgment's SHA-256 is `cb9a3617eadd288a7f0d1ed5dfe04e734001504779cb176c8186623b5f7be0db`.

**Real checks: all 81 passed.** The single fit used 3,451 target league matches, 685 UEFA matches including qualifiers, and 46 cross-tier cup matches. The verified standings cover all 180 clubs and show Belenenses under its historical identity.

| Check | Limit | Result |
| --- | ---: | ---: |
| Largest shift after changing the starting strength | 25 Elo | 5.87 Elo |
| Direct matches left after removing the most-linked club or tied clubs | At least 1 | 36 |
| Largest relative shift from removing evidence, among shifts above 15 Elo | 3.25 times expected | 2.09 times expected |
| Exact sampler average acceptance under each UEFA assumption | At least 80% | 94.27% and 95.23% |
| Settings with exact sampler acceptance below 30%, under either assumption | At most 1% | None |
| Largest difference from the exact samples: expected points share | 0.75 points | 0.15 points |
| Largest difference: ends of the 90% share range | 1.5 points | 0.51 points |
| Largest difference: ends of the rank range | 1 place | None |
| Different firm verdicts where the exact samples are more than two points from the line | None | None |
| Cup calibration for the Championship and Segunda | 2.24 standard deviations | 0.37 and 0.15 |

The largest evidence removal shift was 21.74 Elo for Ligue 1 without Paris Saint-Germain's links. The cup checks use 155 English and 68 Spanish ties across five seasons. The largest difference in a gap-range end was 0.84 percentage points. The exact sample and published fit agreed on all 36 verdicts. The saved private fit's SHA-256 is `a70214df2601a0af0b2603905148dce47b95265806972f7d0e841e49af212905`.

**What we can say about 2016/17.** Fifteen of 36 pairs clear the firm threshold. La Liga has the highest estimate at 63.5% expected points share (90% range: 55.8% to 70.2%), followed by the Bundesliga at 63.3% (54.1% to 71.1%). La Liga is ahead in 50.9% of paired draws under the less favourable UEFA assumption, leaving the pair unsettled. These comparisons cannot show changes in strength between seasons. The build binds the archive to its parsed JSON SHA-256, `3f1d2fed549327dd58fc73609abd0d3cf0f161489c277614b17f309ad0ea98ed`.

### Eleven-division comparison: 2025/26 rule of 1 January 2027

**Question.** Does the [placement method](#placing-leagues-with-the-new-model-rule-of-29-december-2026) pass its checks when Belgium's Pro League and Türkiye's Süper Lig join the comparison pool? The reference comparison still covers nine divisions. A pass permits a separately labelled 2025/26 comparison among these eleven, using the same method for every division: expected points share against the same opponents, with equal weight per club within each division and equal weight per division.

**Input.** The private window covers 2021/22 to 2025/26 and contains 81,609 fixtures. In the eleven divisions it includes 20,342 played results, of which 20,291 have paired shots. The final season has 212 clubs and 3,995 league results, with paired shots in 3,994. The Belgian standings have regular, championship, European and relegation groups. Their played games enter the fit. Standalone qualification and promotion deciders are outside the league groups and outside this fit. Each game completed over two dates counts once, on its completion date. An unplayed or unfinished award counts only in the standings. The season-long temporary ground at Mersin counts as Hatayspor's home. The [source checks](DATA.md#sources-for-the-202526-eleven-division-comparison) describe the exceptions and the limits of outside coverage.

The window includes both UEFA qualifying and main rounds, the covered domestic context and the English and Spanish cross-tier cups. UEFA margins stop at the end of regulation. The 2025/26 schedule includes 430 qualifying matches and 531 main-round matches. The full five-season graph stays connected after each of the eleven most-linked-club cuts, counting the same direct matches as the nine-division rule. Belgium has 67 direct matches after its own cut; Türkiye has 49. Both second tiers have cross-tier cup matches in every season. This is a check on the schedule before fitting.

**Invented seasons.** Run 60 worlds from the first scenario of the placement rule on this exact schedule and shot-availability mask, with the registered starting settings and covariance. Start the search from the prior centre in every world. Judge once: require an 85% lower bound for the coverage of the 90% share ranges, at most a 5% upper bound on wrong firm calls among pairs within 50 Elo, and zero failed fits. Report coverage by division, counting failures as misses. Report the least-covered pair among all 55 pairs without using it as a limit. Resume only an interrupted world with no saved result, and only before judgment starts. Record the start of judgment; recover the saved judgment if it goes missing. Use one BLAS thread per worker, at most four workers and a 900 MB memory reserve.

**Real results.** If the worlds pass, fit the real season once. Record the start before fitting. An interruption without a recoverable real result withholds the comparison. Use 64 settings and 19,968 draws under each UEFA assumption. A firm comparison requires the same division to be ahead in at least 95.5% of paired draws under both assumptions. Report the lower support and the widest 90% ranges. Apply all the placement checks to the eleven divisions, including both second-tier cup checks and the exact sampler check separately for each UEFA assumption. A failed real check or a failed world withholds the comparison. Publish the outcome either way. This experiment does not authorise another fit of any judged results.

**Registration.** Seed `2027010101`. Runner `31280dbb391ccc5191dbd9770fad0c4ed27f7433` with `research.historical_placement --year 2025 --expansion`. Input SHA-256 `b834d7457e7371bd88d6d4d894342b575190a7d1959ed3f6eed4e4660d4f6262`. Fixture and shot-availability SHA-256 `fc16143e9304a8ce663737eefeef681fca607696a82bb557e4ba627db699036c`. The plan binds the eleven division codes, seed, input, runner and numerical environment: `74ad448fad072f362c0e343af5b2c119a68cc333275895e193c21d349eccc313`.

### Eleven-division comparison: 2025/26 result of 1 January 2027

**Invented seasons: passed.** The 90% share ranges held the answer in 623 of 660 cases (94.4%), with a lower bound of 92.48%. Seven of 918 close pairs had a wrong firm call (0.76%), with an upper bound of 1.22%. No fit failed. The least-covered gap ranges held the answer in 52 of 60 seasons for Primeira Liga versus Segunda and Segunda versus Pro League.

| Division | Share ranges that held the answer |
| --- | ---: |
| Premier League | 60/60 |
| Championship | 59/60 |
| Bundesliga | 55/60 |
| Serie A | 58/60 |
| Ligue 1 | 58/60 |
| Eredivisie | 60/60 |
| Primeira Liga | 55/60 |
| La Liga | 55/60 |
| Segunda | 52/60 |
| Pro League | 53/60 |
| Süper Lig | 58/60 |

**Real checks: all passed.** The single fit used 3,995 target league matches, 961 UEFA matches including qualifiers, and 40 cross-tier cup matches. Changing the starting strength moved the largest estimate by 6.19 Elo against a limit of 25. The smallest direct count after removing the most-linked clubs was 49. Among evidence cuts moving a division more than 15 Elo, the largest shift relative to its expected size was 2.74 against a limit of 3.25. The Championship's cup check was 0.91 standard deviations from the forecast over 135 matches, and Segunda's was 0.58 over 57 (limit: 2.24). The exact sampler accepted 94.58% and 94.28% of moves under the two UEFA assumptions. Neither set had a starting setting below 30% acceptance. The largest differences against exact sampling were 0.15 percentage points in share and 0.38 in a share range endpoint. The rank ranges and all 55 pair verdicts agreed.

**What this comparison says.** Twenty-nine of 55 pairs clear the firm threshold. The Premier League has the highest estimate, at 71.9% (90% range: 65.1% to 77.9%). Belgium's Pro League is at 41.5% (32.4% to 51.6%), and Türkiye's Süper Lig is at 37.8% (29.2% to 47.6%). The Pro League is ahead in 66.6% of draws under the less favourable UEFA assumption, so its comparison with the Süper Lig remains unsettled. The estimates refer to this opponent pool. They cannot establish changes from the nine-division ranking. The build binds the saved comparison export to its parsed JSON SHA-256, `094599648b579757278f277061ab67d22300c686b55bbd62ce1f9f9b72ca6c18`.
