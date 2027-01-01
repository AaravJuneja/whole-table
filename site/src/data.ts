// SPDX-License-Identifier: AGPL-3.0-only
// Additional term: see NOTICE
import type { ClubRatings, Export, Predictions, Season } from './export';

declare const __WHOLE_TABLE__: Export;
declare const __SEASONS__: Season[];
declare const __EXPANSION__: Season | null;
declare const __PREDICTIONS__: Predictions | null;
declare const __CLUBS__: ClubRatings | null;
export const ratings = __CLUBS__;
export const data = __WHOLE_TABLE__;
// Newest first. All but the latest full season keep the same pages under their own address, such as /2024-25/.
export const seasons = __SEASONS__;
export const latest = seasons.find(s => !s.base)!;
export const expansion = __EXPANSION__;
export const comparisons = expansion ? [...seasons, expansion] : seasons;
export const seasonPaths = () => comparisons.map(season => ({params: {season: season.base.slice(1) || undefined}, props: {season}}));
export const predictions = __PREDICTIONS__;
export const isExample = data.kind === 'example';
export const isFindings = data.kind === 'findings';

// Weekly replay on the three seasons already seen, as recorded in EXPERIMENTS.md.
export const weekly = {matches: 10206, drawGapPoints: .91};
