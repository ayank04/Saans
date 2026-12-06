import React from 'react';
import { Clock } from 'lucide-react';
import { getFreshnessStyle } from '../../utils/freshness';

interface FreshnessBadgeProps {
  status?: string | null;
  ageHours?: number | null;
  sourceLabel?: string;
  observationTime?: string | null;
  ingestionTime?: string | null;
  showThresholdNote?: boolean;
  compact?: boolean;
}

export const FreshnessBadge: React.FC<FreshnessBadgeProps> = ({
  status,
  ageHours,
  sourceLabel,
  observationTime,
  ingestionTime,
  showThresholdNote = false,
  compact = false,
}) => {
  const style = getFreshnessStyle(status, ageHours);

  return (
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: compact ? '0.35rem' : '0.5rem',
      }}
      title="SAANS display freshness thresholds: Fresh (0–3h), Delayed (>3–24h), Stale (>24–72h), Outdated (>72h)"
    >
      <span
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '0.35rem',
          fontFamily: 'var(--font-mono)',
          fontSize: compact ? '0.62rem' : '0.68rem',
          fontWeight: 700,
          letterSpacing: '0.02em',
          padding: compact ? '2px 6px' : '3px 9px',
          borderRadius: 'var(--radius-full)',
          background: style.bg,
          color: style.color,
          border: `1px solid ${style.border}`,
          whiteSpace: 'nowrap',
        }}
      >
        <span
          style={{
            width: '6px',
            height: '6px',
            borderRadius: '50%',
            background: style.dot,
            flexShrink: 0,
          }}
        />
        <span>{compact ? style.shortLabel : style.label}</span>
        {ageHours != null && <span>• {ageHours}h</span>}
      </span>

      {(sourceLabel || observationTime || ingestionTime) && (
        <span
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.3rem',
            fontSize: compact ? '0.68rem' : '0.73rem',
            color: style.tier === 'fresh' ? 'var(--text-secondary)' : style.color,
          }}
        >
          <Clock size={12} style={{ flexShrink: 0 }} />
          <span>
            {sourceLabel && <strong>{sourceLabel}: </strong>}
            {observationTime ? `Obs ${observationTime}` : 'Obs unavailable'}
            {ingestionTime ? ` • Synced ${ingestionTime}` : ''}
            {showThresholdNote ? ' (SAANS display thresholds)' : ''}
          </span>
        </span>
      )}
    </div>
  );
};
