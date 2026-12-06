import React from 'react';
import type { EnvironmentalAnalysisData } from '../../services/api';
import { Car, Wind, Activity, Clock, AlertCircle } from 'lucide-react';

interface IntelligencePanelProps {
  analysis?: EnvironmentalAnalysisData | null;
  isLoading?: boolean;
}

const BASIS_STYLES: Record<string, { bg: string; text: string; border: string; label: string }> = {
  measured: { bg: '#DCFCE7', text: '#15803D', border: '#BBF7D0', label: 'MEASURED' },
  modelled: { bg: '#F3F4F6', text: '#374151', border: '#D1D5DB', label: 'MODELLED' },
  derived: { bg: '#EFF6FF', text: '#1D4ED8', border: '#BFDBFE', label: 'DERIVED' },
  'rule-based': { bg: '#FEF3C7', text: '#92400E', border: '#FDE68A', label: 'RULE-BASED' },
};

function getCategoryIcon(category: string) {
  if (category.toLowerCase().includes('meteorology')) return Wind;
  if (category.toLowerCase().includes('diurnal')) return Clock;
  if (category.toLowerCase().includes('particulate')) return Car;
  return Activity;
}

export const IntelligencePanel: React.FC<IntelligencePanelProps> = ({
  analysis,
  isLoading = false,
}) => {
  const factors = analysis?.factors || [];

  return (
    <div className="card-base" style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div className="card-header-row" style={{ marginBottom: 0, flexWrap: 'wrap', gap: '0.5rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <h3 className="card-title">Environmental Intelligence & Atmospheric Context</h3>
            <span
              style={{
                fontSize: '0.66rem',
                fontFamily: 'var(--font-mono)',
                fontWeight: 700,
                padding: '2px 8px',
                borderRadius: 'var(--radius-full)',
                background: '#EFF6FF',
                color: '#1D4ED8',
                border: '1px solid #BFDBFE',
              }}
            >
              RULE-BASED ENGINE
            </span>
          </div>
          <span className="card-subtitle">
            Physical interpretation combining measured CPCB observations with modelled Open-Meteo meteorology
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
          <AlertCircle size={14} style={{ color: 'var(--primary-green)' }} />
          <span>No fabricated source percentages</span>
        </div>
      </div>

      {isLoading ? (
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
          Evaluating measured telemetry and atmospheric dispersion...
        </div>
      ) : factors.length === 0 ? (
        <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--text-secondary)', fontSize: '0.82rem' }}>
          Environmental analysis unavailable. Ensure backend API is reachable.
        </div>
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
            gap: '1rem',
          }}
        >
          {factors.map((factor) => {
            const Icon = getCategoryIcon(factor.category);
            const isHigh = factor.severity === 'high';
            const basisStyle = BASIS_STYLES[factor.basis] || BASIS_STYLES['rule-based'];

            return (
              <div
                key={factor.id}
                style={{
                  background: 'var(--bg-card-subtle)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-md)',
                  padding: '1rem',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                }}
              >
                <div>
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: '0.5rem',
                      marginBottom: '0.5rem',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.4rem',
                        color: isHigh ? '#d97706' : 'var(--primary-green)',
                        fontSize: '0.75rem',
                        fontWeight: 600,
                      }}
                    >
                      <Icon size={15} />
                      <span>{factor.category}</span>
                    </div>

                    <span
                      style={{
                        fontSize: '0.64rem',
                        fontFamily: 'var(--font-mono)',
                        padding: '0.12rem 0.48rem',
                        borderRadius: 'var(--radius-full)',
                        background: basisStyle.bg,
                        color: basisStyle.text,
                        border: `1px solid ${basisStyle.border}`,
                        fontWeight: 700,
                      }}
                    >
                      {basisStyle.label}
                    </span>
                  </div>

                  <h4 style={{ fontSize: '0.92rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.4rem', lineHeight: 1.3 }}>
                    {factor.title}
                  </h4>

                  <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', lineHeight: 1.45, marginBottom: '0.75rem' }}>
                    {factor.summary}
                  </p>
                </div>

                <div
                  style={{
                    borderTop: '1px solid var(--border-subtle)',
                    paddingTop: '0.5rem',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    fontSize: '0.72rem',
                    gap: '0.5rem',
                  }}
                >
                  <span style={{ color: 'var(--text-muted)', fontSize: '0.7rem' }}>{factor.details}</span>
                  <span
                    className="tabular-nums"
                    style={{
                      fontFamily: 'var(--font-mono)',
                      color: isHigh ? '#d97706' : 'var(--primary-green)',
                      fontWeight: 700,
                      flexShrink: 0,
                    }}
                  >
                    {factor.key_metric}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {analysis?.methodology_note && (
        <div
          style={{
            background: '#FFFFFF',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-sm)',
            padding: '0.65rem 0.85rem',
            fontSize: '0.72rem',
            color: 'var(--text-secondary)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '0.5rem',
          }}
        >
          <span>
            <strong>Methodology:</strong> {analysis.methodology_note}
          </span>
          <span className="badge-simulated">Physical Rule Engine</span>
        </div>
      )}
    </div>
  );
};
