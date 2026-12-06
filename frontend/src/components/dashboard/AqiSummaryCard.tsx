import React from 'react';
import type { AqiSummaryMetric } from '../../types/dashboard';
import { getAqiCategoryColor, getAqiCategoryBg } from '../../data/demoData';
import { ArrowUpRight, ArrowDownRight, Minus } from 'lucide-react';

interface AqiSummaryCardProps {
  metric: AqiSummaryMetric;
}

export const AqiSummaryCard: React.FC<AqiSummaryCardProps> = ({ metric }) => {
  const categoryColor = metric.category ? getAqiCategoryColor(metric.category) : '#238636';
  const categoryBg = metric.category ? getAqiCategoryBg(metric.category) : 'rgba(35, 134, 54, 0.12)';

  const sparkline = metric.historySparkline || [];
  const hasSparkline = sparkline.length >= 2;
  const minVal = hasSparkline ? Math.min(...sparkline) : 0;
  const maxVal = hasSparkline ? Math.max(...sparkline) : 1;
  const range = maxVal - minVal || 1;
  const width = 84;
  const height = 28;

  const points = hasSparkline
    ? sparkline
        .map((val, idx) => {
          const x = (idx / (sparkline.length - 1)) * width;
          const y = height - ((val - minVal) / range) * (height - 6) - 3;
          return `${x},${y}`;
        })
        .join(' ')
    : '';

  const badgeLabel = metric.badgeLabel || (metric.isSimulated ? 'Simulated' : 'Measured');
  const isSimulated = metric.isSimulated === true;

  return (
    <div
      className="card-base"
      style={{
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        minHeight: '148px',
        padding: '1.15rem',
      }}
    >
      {/* Top Header */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '0.5rem' }}>
        <div>
          <span
            style={{
              fontSize: '0.76rem',
              color: 'var(--text-secondary)',
              fontWeight: 600,
              textTransform: 'uppercase',
              letterSpacing: '0.04em',
            }}
          >
            {metric.title}
          </span>
          {metric.category && (
            <div style={{ marginTop: '0.25rem' }}>
              <span
                className="badge-naqi"
                style={{
                  background: categoryBg,
                  color: categoryColor,
                  border: `1px solid ${categoryColor}30`,
                }}
              >
                {metric.category}
              </span>
            </div>
          )}
        </div>

        <span
          className={isSimulated ? 'badge-simulated' : ''}
          style={
            isSimulated
              ? undefined
              : {
                  fontSize: '0.66rem',
                  fontFamily: 'var(--font-mono)',
                  fontWeight: 700,
                  padding: '0.18rem 0.5rem',
                  borderRadius: 'var(--radius-sm)',
                  background: '#F0FDF4',
                  color: '#15803D',
                  border: '1px solid #BBF7D0',
                  textTransform: 'uppercase',
                }
          }
        >
          {badgeLabel}
        </span>
      </div>

      {/* Middle Value & Optional Sparkline */}
      <div
        style={{
          display: 'flex',
          alignItems: 'baseline',
          justifyContent: 'space-between',
          marginTop: '0.75rem',
          marginBottom: '0.35rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.35rem', minWidth: 0 }}>
          <span
            className="tabular-nums"
            style={{
              fontFamily: 'var(--font-display)',
              fontSize: typeof metric.value === 'string' && metric.value.length > 8 ? '1.45rem' : '2.05rem',
              fontWeight: 800,
              color: metric.category ? categoryColor : 'var(--text-primary)',
              lineHeight: 1.05,
              wordBreak: 'break-word',
            }}
          >
            {metric.value}
          </span>
          {metric.unit && (
            <span
              style={{
                fontSize: '0.76rem',
                color: 'var(--text-secondary)',
                fontFamily: 'var(--font-mono)',
                fontWeight: 500,
                flexShrink: 0,
              }}
            >
              {metric.unit}
            </span>
          )}
        </div>

        {hasSparkline && (
          <div style={{ width: `${width}px`, height: `${height}px`, flexShrink: 0 }}>
            <svg width={width} height={height} style={{ overflow: 'visible' }}>
              <polyline
                fill="none"
                stroke={categoryColor}
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
                points={points}
              />
              <circle
                cx={width}
                cy={
                  height -
                  ((sparkline[sparkline.length - 1] - minVal) / range) * (height - 6) -
                  3
                }
                r="3"
                fill={categoryColor}
              />
            </svg>
          </div>
        )}
      </div>

      {/* Bottom Subtext & Optional Trend */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          borderTop: '1px solid var(--border-subtle)',
          paddingTop: '0.5rem',
          fontSize: '0.72rem',
          gap: '0.5rem',
        }}
      >
        <span style={{ color: 'var(--text-secondary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {metric.subtext}
        </span>

        {metric.trendPct !== undefined && metric.trendPct > 0 && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.15rem',
              color: metric.trendIsGood ? 'var(--naqi-good)' : '#dc2626',
              fontWeight: 600,
              fontFamily: 'var(--font-mono)',
              flexShrink: 0,
            }}
          >
            {metric.trendDirection === 'up' ? (
              <ArrowUpRight size={13} />
            ) : metric.trendDirection === 'down' ? (
              <ArrowDownRight size={13} />
            ) : (
              <Minus size={13} />
            )}
            <span>{metric.trendPct}%</span>
          </div>
        )}
      </div>
    </div>
  );
};
