import React, { useState, useEffect, useCallback } from 'react';
import {
  fetchHealthAdvisories,
  formatTimestamp,
  type HealthAdvisoryData,
} from '../services/api';
import { getAqiCategoryColor, getAqiCategoryBg } from '../data/demoData';
import { FreshnessBadge } from '../components/common/FreshnessBadge';
import { HeartPulse, Activity, Smile, ShieldAlert, CheckCircle2, Clock, ShieldCheck, AlertTriangle, RefreshCw } from 'lucide-react';

function getGroupIcon(group: string) {
  const g = group.toLowerCase();
  if (g.includes('respiratory')) return HeartPulse;
  if (g.includes('children')) return ShieldAlert;
  if (g.includes('commuter')) return Activity;
  return Smile;
}

export const HealthAlertsPage: React.FC = () => {
  const [advisory, setAdvisory] = useState<HealthAdvisoryData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadAdvisories = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchHealthAdvisories();
      if (!res) {
        setErrorMsg('Unable to load dynamic health advisories from backend.');
      }
      setAdvisory(res);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load health advisories.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAdvisories();
  }, [loadAdvisories]);

  const catColor = advisory?.aqi_category ? getAqiCategoryColor(advisory.aqi_category) : '#64748b';
  const catBg = advisory?.aqi_category ? getAqiCategoryBg(advisory.aqi_category) : 'rgba(100, 116, 139, 0.12)';
  const isAdvisorySuppressed =
    !advisory ||
    advisory.citywide_aqi === null ||
    advisory.data_freshness_status === 'outdated' ||
    advisory.data_freshness_status === 'unavailable';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', paddingBottom: '2.5rem' }}>
      {/* Header Bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
            Public Health Intelligence & Exposure Advisories
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            Dynamic guidance calibrated against current CPCB NAQI categories and measured pollutant concentrations
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          {advisory && (
            <FreshnessBadge
              status={advisory.data_freshness_status}
              ageHours={advisory.observation_age_hours}
              showThresholdNote
              compact
            />
          )}
          {!isAdvisorySuppressed && advisory?.aqi_category && (
            <span className="badge-naqi" style={{ background: catBg, color: catColor, border: `1px solid ${catColor}30` }}>
              NAQI {advisory.citywide_aqi ?? '--'} • {advisory.aqi_category} ({advisory.overall_risk_level} Risk)
            </span>
          )}
          <button onClick={loadAdvisories} className="btn-secondary" style={{ fontSize: '0.72rem', padding: '4px 10px' }}>
            <RefreshCw size={12} className={isLoading ? 'animate-spin' : ''} /> Refresh
          </button>
        </div>
      </div>

      {/* Prominent Stale/Outdated Warning */}
      {advisory?.stale_warning && (
        <div
          style={{
            background: '#FEF3C7',
            border: '1px solid #FCD34D',
            borderRadius: 'var(--radius-md)',
            padding: '0.9rem 1.15rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.65rem',
            color: '#92400E',
            fontSize: '0.82rem',
          }}
        >
          <AlertTriangle size={18} style={{ flexShrink: 0 }} />
          <div>
            <strong>Data Freshness Notice:</strong> {advisory.stale_warning}
          </div>
        </div>
      )}

      {errorMsg && (
        <div style={{ background: '#FEF2F2', border: '1px solid #FECACA', borderRadius: 'var(--radius-md)', padding: '0.9rem 1rem', color: '#991B1B', fontSize: '0.82rem' }}>
          {errorMsg}
        </div>
      )}

      {isLoading ? (
        <div className="card-base" style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
          Loading dynamic health advisories...
        </div>
      ) : isAdvisorySuppressed ? (
        <div
          className="card-base"
          style={{
            padding: '1.5rem',
            background: '#FEF2F2',
            border: '1px solid #FECACA',
            color: '#991B1B',
            display: 'flex',
            flexDirection: 'column',
            gap: '0.5rem',
          }}
        >
          <strong style={{ fontSize: '0.95rem' }}>
            Current Health Risk Advisories Unavailable
          </strong>
          <p style={{ margin: 0, fontSize: '0.82rem', lineHeight: 1.5 }}>
            {advisory?.citywide_aqi === null
              ? 'Current ground station pollutant criteria are incomplete, so SAANS hides active risk claims rather than issuing unsupported advisories.'
              : `Underlying CPCB observations are ${advisory?.data_freshness_status || 'outdated'} (${advisory?.observation_age_hours != null ? `${advisory.observation_age_hours}h old` : 'missing timestamp'}). Current health risk claims are hidden to avoid misleading recommendations based on outdated readings.`}
          </p>
        </div>
      ) : advisory ? (
        <>
          {/* General Advisory & Dynamic Activity Windows */}
          <div className="card-base" style={{ padding: '1.25rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem', flexWrap: 'wrap', gap: '0.5rem' }}>
              <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <Clock size={16} style={{ color: 'var(--primary-green)' }} />
                General Advisory & Diurnal Activity Windows
              </h3>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
                Based on observation: <strong>{advisory.observation_timestamp ? formatTimestamp(advisory.observation_timestamp) : 'Unavailable'}</strong>
              </span>
            </div>

            <p style={{ fontSize: '0.84rem', color: 'var(--text-primary)', marginBottom: '1rem', lineHeight: 1.5 }}>
              {advisory.general_advisory}
            </p>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem', fontSize: '0.8rem' }}>
              {advisory.activity_windows.map((w, idx) => {
                const style =
                  w.tone === 'good'
                    ? { bg: '#DCFCE7', border: '#BBF7D0', title: '#15803D', text: '#166534' }
                    : w.tone === 'avoid'
                      ? { bg: '#FEE2E2', border: '#FECACA', title: '#B91C1C', text: '#7F1D1D' }
                      : { bg: '#FEF3C7', border: '#FDE68A', title: '#92400E', text: '#78350F' };

                return (
                  <div key={idx} style={{ background: style.bg, border: `1px solid ${style.border}`, borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
                    <span style={{ fontWeight: 700, color: style.title, display: 'block', marginBottom: '0.2rem' }}>
                      {w.window} — {w.recommendation}
                    </span>
                    <p style={{ color: style.text, lineHeight: 1.4, margin: 0, fontSize: '0.75rem' }}>
                      {w.rationale}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Pollutant-Specific CPCB Sub-Index Status */}
          {advisory.pollutant_warnings.length > 0 && (
            <div className="card-base" style={{ padding: '1.25rem' }}>
              <h3 style={{ fontSize: '0.96rem', fontWeight: 700, marginBottom: '0.75rem', color: 'var(--text-primary)' }}>
                Pollutant-Specific CPCB Sub-Index Status (0–500 Scale)
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '0.85rem' }}>
                {advisory.pollutant_warnings.map((pw) => {
                  const isElevated = pw.elevated ?? (pw.exceeds_standard ?? pw.observed_value > 100);
                  const tierLabel = pw.sub_index_category || (isElevated ? 'Moderate+' : 'Good / Satisfactory');
                  const unitDisplay = pw.unit === 'aqi_subindex' ? 'Sub-Index' : pw.unit;
                  return (
                    <div
                      key={pw.pollutant}
                      style={{
                        background: isElevated ? '#FEF2F2' : 'var(--bg-card-subtle)',
                        border: `1px solid ${isElevated ? '#FECACA' : 'var(--border-color)'}`,
                        borderRadius: 'var(--radius-sm)',
                        padding: '0.85rem',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.3rem' }}>
                        <strong style={{ fontSize: '0.88rem', color: 'var(--text-primary)' }}>{pw.pollutant}</strong>
                        <span
                          className="tabular-nums"
                          style={{
                            fontSize: '0.72rem',
                            fontFamily: 'var(--font-mono)',
                            fontWeight: 700,
                            color: isElevated ? '#B91C1C' : '#15803D',
                          }}
                        >
                          {pw.observed_value} {unitDisplay} ({tierLabel})
                        </span>
                      </div>
                      <p style={{ fontSize: '0.74rem', color: 'var(--text-secondary)', margin: 0, lineHeight: 1.4 }}>
                        {pw.health_note}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Target Population Group Advisories */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>
            {advisory.group_advisories.map((item, idx) => {
              const Icon = getGroupIcon(item.group);
              const isHigh = item.risk_level === 'High' || item.risk_level === 'Severe';

              return (
                <div
                  key={idx}
                  className="card-base"
                  style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', padding: '1.25rem' }}
                >
                  <div>
                    <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                        <div
                          style={{
                            width: '36px',
                            height: '36px',
                            borderRadius: '8px',
                            background: isHigh ? '#FEE2E2' : 'var(--pale-green)',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            color: isHigh ? '#B91C1C' : 'var(--primary-green)',
                          }}
                        >
                          <Icon size={20} />
                        </div>
                        <div>
                          <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
                            {item.group}
                          </h3>
                          <span style={{ fontSize: '0.7rem', color: isHigh ? '#B91C1C' : 'var(--primary-green)', fontWeight: 600 }}>
                            Risk Tier: {item.risk_level}
                          </span>
                        </div>
                      </div>
                    </div>

                    <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.45, marginBottom: '1rem' }}>
                      {item.summary}
                    </p>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                      {item.actions.map((action, aIdx) => (
                        <div key={aIdx} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', fontSize: '0.78rem', color: 'var(--text-primary)' }}>
                          <CheckCircle2 size={14} style={{ color: isHigh ? '#dc2626' : 'var(--primary-green)', flexShrink: 0, marginTop: '2px' }} />
                          <span style={{ lineHeight: 1.4 }}>{action}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div
                    style={{
                      borderTop: '1px solid var(--border-subtle)',
                      paddingTop: '0.65rem',
                      fontSize: '0.7rem',
                      color: 'var(--text-secondary)',
                      marginTop: '0.75rem',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                    }}
                  >
                    <span>Calibrated to CPCB NAQI ({advisory.aqi_category || 'N/A'})</span>
                    <ShieldCheck size={14} style={{ color: 'var(--primary-green)' }} />
                  </div>
                </div>
              );
            })}
          </div>

          <div className="card-base" style={{ padding: '0.85rem 1.15rem', fontSize: '0.74rem', color: 'var(--text-secondary)' }}>
            <strong>Medical Disclaimer:</strong> {advisory.disclaimer}
          </div>
        </>
      ) : null}
    </div>
  );
};
