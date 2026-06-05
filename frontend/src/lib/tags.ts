// Shared tag metadata + small helpers used across the live-run UI.

export interface TagMeta {
  /** Short human label for the stage badge. */
  label: string;
  /** CSS class suffix → .tag-<key> in styles.css. */
  cls: string;
  /** Which CoD agent group, if any (for visual grouping). */
  cod?: 'finder' | 'challenger' | 'reviser';
}

export const TAG_META: Record<string, TagMeta> = {
  INIT: { label: 'INIT', cls: 'INIT' },
  INPUT_PARSER: { label: 'PARSE', cls: 'INPUT_PARSER' },
  REPO_FETCHER: { label: 'REPO', cls: 'REPO_FETCHER' },
  XTRACE_SEARCH: { label: 'XTRACE', cls: 'XTRACE' },
  XTRACE_RECONCILE: { label: 'RECONCILE', cls: 'XTRACE' },
  BANDIT: { label: 'BANDIT', cls: 'BANDIT' },
  ROCKETRIDE: { label: 'ROCKETRIDE', cls: 'ROCKETRIDE' },
  COD_FINDER: { label: 'FINDER', cls: 'COD', cod: 'finder' },
  COD_CHALLENGER: { label: 'CHALLENGER', cls: 'COD', cod: 'challenger' },
  COD_REVISER: { label: 'REVISER', cls: 'COD', cod: 'reviser' },
  GATE: { label: 'GATE', cls: 'GATE_UPDATE' },
  GATE_UPDATE: { label: 'GATE', cls: 'GATE_UPDATE' },
  FIX_GENERATOR: { label: 'FIX', cls: 'FIX' },
  DAYTONA: { label: 'DAYTONA', cls: 'DAYTONA' },
  XTRACE_WRITE: { label: 'XTRACE', cls: 'XTRACE' },
  REPORT: { label: 'REPORT', cls: 'REPORT' },
  DONE: { label: 'DONE', cls: 'DONE' },
};

export function tagMeta(tag: string): TagMeta {
  return TAG_META[tag] ?? { label: tag, cls: 'INIT' };
}

/** Map a backend tag to the sponsor chip(s) it should light up. */
export const SPONSOR_FOR_TAG: Record<string, string> = {
  ROCKETRIDE: 'rocketride',
  COD_FINDER: 'rocketride',
  COD_CHALLENGER: 'rocketride',
  COD_REVISER: 'rocketride',
  INPUT_PARSER: 'butterbase',
  REPORT: 'butterbase',
  XTRACE_SEARCH: 'xtrace',
  XTRACE_RECONCILE: 'xtrace',
  XTRACE_WRITE: 'xtrace',
};

export function relativeDate(ts: string | number | null | undefined): string {
  if (ts == null) return '';
  const d = typeof ts === 'number' ? new Date(ts < 1e12 ? ts * 1000 : ts) : new Date(ts);
  if (isNaN(d.getTime())) return String(ts);
  const diffDays = Math.floor((Date.now() - d.getTime()) / 86_400_000);
  if (diffDays <= 0) return 'today';
  if (diffDays === 1) return 'yesterday';
  if (diffDays < 30) return `${diffDays} days ago`;
  return d.toLocaleDateString();
}
