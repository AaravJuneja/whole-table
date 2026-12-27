import type { Export, Provisional } from './export';

declare const __WHOLE_TABLE__: Export;
declare const __PROVISIONAL__: Provisional | null;
export const data = __WHOLE_TABLE__;
export const provisional = __PROVISIONAL__;
export const isExample = data.kind === 'example';
export const isFindings = data.kind === 'findings';

// Weekly replay on the three seasons already seen, as recorded in EXPERIMENTS.md.
export const weekly = {matches: 10206, drawGapPoints: .91};
