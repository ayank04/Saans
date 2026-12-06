import type { PollutantMeasurement } from '../types/dashboard';

export type FreshnessTier = 'fresh' | 'delayed' | 'stale' | 'outdated' | 'unavailable';

export interface FreshnessStyle {
  tier: FreshnessTier;
  label: string;
  shortLabel: string;
  rangeNote: string;
  bg: string;
  color: string;
  border: string;
  dot: string;
}

const FRESHNESS_STYLES: Record<FreshnessTier, FreshnessStyle> = {
  fresh: {
    tier: 'fresh',
    label: 'Fresh (0–3h)',
    shortLabel: 'FRESH',
    rangeNote: '0–3h',
    bg: '#DCFCE7',
    color: '#15803D',
    border: '#BBF7D0',
    dot: '#16A34A',
  },
  delayed: {
    tier: 'delayed',
    label: 'Delayed (>3–24h)',
    shortLabel: 'DELAYED',
    rangeNote: '>3–24h',
    bg: '#FEF3C7',
    color: '#92400E',
    border: '#FDE68A',
    dot: '#D97706',
  },
  stale: {
    tier: 'stale',
    label: 'Stale (>24–72h)',
    shortLabel: 'STALE',
    rangeNote: '>24–72h',
    bg: '#FFEDD5',
    color: '#9A3412',
    border: '#FDBA74',
    dot: '#EA580C',
  },
  outdated: {
    tier: 'outdated',
    label: 'Outdated (>72h)',
    shortLabel: 'OUTDATED',
    rangeNote: '>72h',
    bg: '#FEE2E2',
    color: '#991B1B',
    border: '#FECACA',
    dot: '#DC2626',
  },
  unavailable: {
    tier: 'unavailable',
    label: 'Unavailable',
    shortLabel: 'NO DATA',
    rangeNote: 'N/A',
    bg: '#F3F4F6',
    color: '#374151',
    border: '#D1D5DB',
    dot: '#6B7280',
  },
};

export function resolveFreshnessTier(
  status?: string | null,
  ageHours?: number | null
): FreshnessTier {
  if (typeof ageHours === 'number' && Number.isFinite(ageHours)) {
    if (ageHours <= 3.0) return 'fresh';
    if (ageHours <= 24.0) return 'delayed';
    if (ageHours <= 72.0) return 'stale';
    return 'outdated';
  }
  const s = (status || '').toLowerCase();
  if (s === 'fresh' || s === 'delayed' || s === 'stale' || s === 'outdated' || s === 'unavailable') {
    return s;
  }
  return 'unavailable';
}

export function getFreshnessStyle(
  status?: string | null,
  ageHours?: number | null
): FreshnessStyle {
  return FRESHNESS_STYLES[resolveFreshnessTier(status, ageHours)];
}

export function isUnknownUnit(unit?: string | null): boolean {
  const u = (unit || '').trim().toLowerCase();
  return !u || u === 'unknown' || u === 'n/a' || u === 'na' || u === 'null' || u === 'none' || u === '-';
}

export function isSuspiciousCoReading(p?: PollutantMeasurement | null): boolean {
  if (!p) return false;
  return p.code === 'CO' && Boolean(p.unitWarning);
}

export function isOutdatedReading(p?: PollutantMeasurement | null): boolean {
  if (!p) return false;
  return resolveFreshnessTier(p.dataFreshnessStatus, p.observationAgeHours) === 'outdated';
}

export function getHiddenReadingReason(p?: PollutantMeasurement | null): string | null {
  if (!p) return 'No recent reading';
  if (isUnknownUnit(p.unit)) return 'Unit unknown — reading hidden until verified';
  if (isSuspiciousCoReading(p)) return 'CO unit discrepancy flagged — numeric value hidden pending upstream validation';
  if (isOutdatedReading(p)) return `Outdated sensor (>72h${p.observationAgeHours != null ? `, ${p.observationAgeHours}h old` : ''}) — not shown as current`;
  return null;
}
