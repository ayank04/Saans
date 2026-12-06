import React from 'react';
import type { MonitoringStation } from '../../types/dashboard';
import type { CurrentWeatherData } from '../../services/api';
import { getAqiCategoryColor, getAqiCategoryBg } from '../../data/demoData';
import { FreshnessBadge } from '../common/FreshnessBadge';
import { getFreshnessStyle, getHiddenReadingReason } from '../../utils/freshness';
import { X, MapPin, Wind, Thermometer, Droplets, Compass, ShieldAlert, Activity } from 'lucide-react';

interface StationDetailModalProps {
  station: MonitoringStation | null;
  cityWeather?: CurrentWeatherData | null;
  onClose: () => void;
}

export const StationDetailModal: React.FC<StationDetailModalProps> = ({ station, cityWeather, onClose }) => {
  if (!station) return null;

  const color = getAqiCategoryColor(station.category);
  const bg = getAqiCategoryBg(station.category);
  const temp = station.temperatureC ?? cityWeather?.temperature_c ?? null;
  const humidity = station.humidityPct ?? cityWeather?.relative_humidity_pct ?? null;
  const windSpeed = station.windSpeedKmh ?? cityWeather?.wind_speed_kmh ?? null;
  const windDir = station.windDirectionDeg ?? cityWeather?.wind_direction_deg ?? null;
  const isModelledCityWeather = station.temperatureC === undefined && Boolean(cityWeather?.available);

  return (
    <div 
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(23, 27, 24, 0.45)',
        backdropFilter: 'blur(4px)',
        zIndex: 100,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '1rem'
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div 
        className="card-base modal-animate-enter"
        style={{
          maxWidth: '680px',
          width: '100%',
          maxHeight: '90vh',
          overflowY: 'auto',
          padding: '1.5rem',
          background: '#FFFFFF',
          border: '1px solid var(--border-color)',
          boxShadow: 'var(--shadow-modal)'
        }}
      >
        {/* Modal Header */}
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '1rem', marginBottom: '1.25rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.35rem' }}>
              {station.isSimulated ? (
                <span className="badge-demo">SIMULATED STATION RECORD</span>
              ) : station.isStale ? (
                <span style={{
                  fontSize: '0.7rem',
                  fontWeight: 700,
                  color: '#92400E',
                  background: '#FEF3C7',
                  border: '1px solid #FDE68A',
                  borderRadius: 'var(--radius-sm)',
                  padding: '2px 8px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px'
                }}>
                  <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: '#D97706' }}></span>
                  {(station.dataFreshnessStatus || 'STALE').toUpperCase()} OBSERVATION
                </span>
              ) : (
                <span style={{
                  fontSize: '0.7rem',
                  fontWeight: 700,
                  color: '#15803d',
                  background: '#dcfce7',
                  border: '1px solid #86efac',
                  borderRadius: 'var(--radius-sm)',
                  padding: '2px 8px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px'
                }}>
                  <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: '#16a34a' }}></span>
                  LIVE OBSERVATION
                </span>
              )}
              <span className="badge-simulated">Station ID: {station.id}</span>
              {station.source === 'OpenAQ' && (
                <span
                  style={{
                    fontSize: '0.68rem',
                    fontWeight: 700,
                    fontFamily: 'var(--font-mono)',
                    color: station.openaqStationType === 'community_monitor' ? '#6D28D9' : '#0369A1',
                    background: station.openaqStationType === 'community_monitor' ? '#F3E8FF' : '#E0F2FE',
                    border: `1px solid ${station.openaqStationType === 'community_monitor' ? '#DDD6FE' : '#BAE6FD'}`,
                    borderRadius: 'var(--radius-sm)',
                    padding: '2px 8px',
                  }}
                >
                  {station.openaqStationType === 'community_monitor'
                    ? 'COMMUNITY MONITOR (AIRGRADIENT)'
                    : station.mirrorsStationId
                      ? 'CPCB MIRROR (CO-LOCATED)'
                      : 'CPCB VIA OPENAQ'}
                </span>
              )}
            </div>
            <h2 style={{ fontSize: '1.35rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
              {station.name}
            </h2>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
              <MapPin size={13} style={{ color: 'var(--primary-green)' }} />
              <span>{station.area} • {station.wardName}</span>
              <span>•</span>
              <span className="tabular-nums" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.74rem' }}>
                {station.latitude !== null && station.longitude !== null
                  ? `${station.latitude.toFixed(4)}° N, ${station.longitude.toFixed(4)}° E`
                  : 'Coordinates unavailable'}
              </span>
            </div>
          </div>

          <button
            onClick={onClose}
            aria-label="Close station detail panel"
            style={{
              background: 'var(--bg-card-subtle)',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-sm)',
              color: 'var(--text-secondary)',
              cursor: 'pointer',
              padding: '6px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'all var(--transition-fast)'
            }}
          >
            <X size={18} />
          </button>
        </div>

        {/* Station Mirror / Data Quality Disclosure Banner */}
        {(station.mirrorsStationId || station.stationProvenanceNote || (station.dataQualityWarnings && station.dataQualityWarnings.length > 0)) && (
          <div
            style={{
              background: station.mirrorsStationId || (station.dataQualityWarnings && station.dataQualityWarnings.length > 0) ? '#FFFBEB' : '#F0F9FF',
              border: `1px solid ${station.mirrorsStationId || (station.dataQualityWarnings && station.dataQualityWarnings.length > 0) ? '#FDE68A' : '#BAE6FD'}`,
              borderRadius: 'var(--radius-sm)',
              padding: '0.75rem 0.9rem',
              marginBottom: '1.25rem',
              fontSize: '0.75rem',
              color: station.mirrorsStationId || (station.dataQualityWarnings && station.dataQualityWarnings.length > 0) ? '#92400E' : '#0369A1',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.3rem',
            }}
          >
            {station.stationProvenanceNote && (
              <div style={{ fontWeight: 600 }}>{station.stationProvenanceNote}</div>
            )}
            {station.dataQualityWarnings && station.dataQualityWarnings.length > 0 && (
              <ul style={{ margin: 0, paddingLeft: '1.1rem', display: 'flex', flexDirection: 'column', gap: '0.15rem' }}>
                {station.dataQualityWarnings.slice(0, 5).map((warn, idx) => (
                  <li key={idx}>{warn}</li>
                ))}
              </ul>
            )}
          </div>
        )}

        {/* Primary AQI / Source Highlight Bar */}
        <div style={{
          background: 'var(--bg-card-subtle)',
          border: `1px solid var(--border-color)`,
          borderRadius: 'var(--radius-md)',
          padding: '1.25rem',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
          gap: '1rem',
          marginBottom: '1.25rem'
        }}>
          <div>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', textTransform: 'uppercase', fontWeight: 600 }}>
              {station.source === 'OpenAQ'
                ? 'Supplementary Source'
                : station.isSimulated
                  ? 'Simulated AQI'
                  : 'Calculated NAQI'}
            </span>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.4rem', marginTop: '0.2rem', flexWrap: 'wrap' }}>
              {station.source === 'OpenAQ' ? (
                <span style={{
                  fontSize: '0.85rem',
                  fontWeight: 700,
                  color: '#0369A1',
                  background: '#E0F2FE',
                  border: '1px solid #BAE6FD',
                  padding: '4px 10px',
                  borderRadius: 'var(--radius-full)',
                  fontFamily: 'var(--font-mono)',
                }}>
                  OPENAQ PHYSICAL
                </span>
              ) : station.currentAqi !== null && station.dataFreshnessStatus === 'outdated' ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                  <span style={{ fontSize: '0.92rem', fontWeight: 700, color: '#991B1B' }}>
                    Outdated (&gt;72h)
                  </span>
                  <span style={{ fontSize: '0.68rem', color: 'var(--text-secondary)' }}>
                    Historical readings hidden from live AQI display
                  </span>
                </div>
              ) : (
                <>
                  <span className="tabular-nums" style={{ fontFamily: 'var(--font-display)', fontSize: '2.4rem', fontWeight: 800, color, lineHeight: 1 }}>
                    {station.currentAqi !== null ? station.currentAqi : 'N/A'}
                  </span>
                  <span style={{
                    fontSize: '0.75rem',
                    fontWeight: 700,
                    color,
                    background: bg,
                    padding: '2px 8px',
                    borderRadius: 'var(--radius-full)'
                  }}>
                    {station.category}
                  </span>
                </>
              )}
            </div>
            {station.aqiNotes && (
              <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)', display: 'block', marginTop: '0.25rem' }}>
                {station.aqiNotes}
              </span>
            )}
          </div>

          <div>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', textTransform: 'uppercase', fontWeight: 600 }}>
              {station.source === 'OpenAQ' ? 'Measurement Semantics' : 'Dominant Pollutant'}
            </span>
            <div style={{ fontSize: station.source === 'OpenAQ' ? '0.95rem' : '1.2rem', fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.2rem', fontFamily: 'var(--font-mono)' }}>
              {station.source === 'OpenAQ' ? 'Physical Concentrations' : station.dominantPollutant}
            </div>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>
              {station.source === 'OpenAQ' ? 'Native units (µg/m³ / ppb)' : 'Driving sub-index value'}
            </span>
          </div>

          <div>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', textTransform: 'uppercase', fontWeight: 600 }}>Reported Source</span>
            <div style={{ fontSize: '1.1rem', fontWeight: 600, color: 'var(--text-primary)', marginTop: '0.2rem' }}>
              {station.source === 'OpenAQ' && station.provider
                ? `OpenAQ (${station.provider})`
                : station.source}
            </div>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>
              {station.source === 'OpenAQ' && station.sourceLocationId
                ? `OpenAQ Location #${station.sourceLocationId}`
                : 'Status: Active / Verified GPS'}
            </span>
          </div>

          <div>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', textTransform: 'uppercase', fontWeight: 600 }}>Observation Time</span>
            <div className="tabular-nums" style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary)', marginTop: '0.35rem', fontFamily: 'var(--font-mono)' }}>
              {station.lastUpdated}
            </div>
            <div style={{ marginTop: '0.35rem' }}>
              <FreshnessBadge
                status={station.dataFreshnessStatus}
                ageHours={station.observationAgeHours}
                compact
              />
            </div>
          </div>
        </div>

        {/* Local Micro-Meteorology Conditions */}
        <div style={{ marginBottom: '1.25rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.6rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <h4 style={{ fontSize: '0.85rem', color: 'var(--text-primary)', fontWeight: 600, margin: 0, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <Activity size={15} style={{ color: 'var(--primary-green)' }} />
              {isModelledCityWeather ? 'Bengaluru Meteorological Context' : 'Local Surface Micro-Meteorology'}
            </h4>
            {isModelledCityWeather && (
              <span className="badge-simulated">Modelled (Open-Meteo)</span>
            )}
          </div>
          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
            gap: '0.75rem'
          }}>
            <div style={{ background: '#FFFFFF', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', color: 'var(--text-secondary)', fontSize: '0.72rem' }}>
                <Thermometer size={14} /> Temperature
              </div>
              <div className="tabular-nums" style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.2rem', fontFamily: 'var(--font-mono)' }}>
                {temp !== null ? `${temp}°C` : 'N/A'}
              </div>
            </div>

            <div style={{ background: '#FFFFFF', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', color: 'var(--text-secondary)', fontSize: '0.72rem' }}>
                <Droplets size={14} /> Humidity
              </div>
              <div className="tabular-nums" style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.2rem', fontFamily: 'var(--font-mono)' }}>
                {humidity !== null ? `${humidity}%` : 'N/A'}
              </div>
            </div>

            <div style={{ background: '#FFFFFF', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', color: 'var(--text-secondary)', fontSize: '0.72rem' }}>
                <Wind size={14} /> Wind Speed
              </div>
              <div className="tabular-nums" style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.2rem', fontFamily: 'var(--font-mono)' }}>
                {windSpeed !== null ? `${windSpeed} km/h` : 'N/A'}
              </div>
            </div>

            <div style={{ background: '#FFFFFF', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', color: 'var(--text-secondary)', fontSize: '0.72rem' }}>
                <Compass size={14} /> Wind Vector
              </div>
              <div className="tabular-nums" style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.2rem', fontFamily: 'var(--font-mono)' }}>
                {windDir !== null ? `${windDir}°` : 'N/A'}
              </div>
            </div>
          </div>
        </div>

        {/* Pollutants Breakdown Grid */}
        <div style={{ marginBottom: '1.25rem' }}>
          <h4 style={{ fontSize: '0.85rem', color: 'var(--text-primary)', fontWeight: 600, marginBottom: '0.6rem' }}>
            {station.source === 'OpenAQ'
              ? 'OpenAQ Physical Concentrations (Native Sensor Units — Not Sub-Indices)'
              : 'CPCB Pollutant Sub-Indices (0–500 AQI Scale)'}
          </h4>
          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
            gap: '0.75rem'
          }}>
            {Object.entries(station.pollutants).map(([code, p]) => {
              const pStyle = getFreshnessStyle(p.dataFreshnessStatus, p.observationAgeHours);
              const sensorStale = pStyle.tier !== 'fresh';
              const hiddenReason = getHiddenReadingReason(p);
              const staleBg = pStyle.tier === 'outdated' ? '#FEF2F2' : sensorStale ? '#FFFBEB' : '#FFFFFF';
              const staleBorder = pStyle.tier === 'outdated' ? '#FECACA' : sensorStale ? pStyle.border : (station.source === 'OpenAQ' ? '#BAE6FD' : 'var(--border-color)');
              const freshBadgeBg = pStyle.bg;
              const freshBadgeColor = pStyle.color;

              if (station.source === 'OpenAQ' || p.measurementSemantics === 'openaq_concentration') {
                return (
                  <div
                    key={code}
                    style={{
                      background: staleBg,
                      border: `1px solid ${staleBorder}`,
                      borderRadius: 'var(--radius-sm)',
                      padding: '0.75rem',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem', gap: '0.3rem', flexWrap: 'wrap' }}>
                      <span style={{ fontWeight: 700, color: 'var(--text-primary)', fontSize: '0.85rem' }}>{code}</span>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                        <span style={{ fontSize: '0.58rem', fontFamily: 'var(--font-mono)', background: freshBadgeBg, color: freshBadgeColor, padding: '1px 5px', borderRadius: '4px', fontWeight: 700 }}>
                          {pStyle.shortLabel}{p.observationAgeHours != null ? ` (${p.observationAgeHours}h)` : ''}
                        </span>
                        <span style={{ fontSize: '0.6rem', fontFamily: 'var(--font-mono)', color: '#0369A1', fontWeight: 700 }}>
                          OPENAQ PHYSICAL
                        </span>
                      </div>
                    </div>
                    {hiddenReason ? (
                      <div style={{ marginBottom: '0.35rem', padding: '0.4rem 0.5rem', borderRadius: '4px', background: '#FFF7ED', border: '1px solid #FDBA74', color: '#9A3412', fontSize: '0.68rem', fontWeight: 600, lineHeight: 1.35 }}>
                        {hiddenReason}
                      </div>
                    ) : (
                      <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.3rem', marginBottom: '0.35rem' }}>
                        <span className="tabular-nums" style={{ fontFamily: 'var(--font-mono)', fontSize: '1.25rem', fontWeight: 700, color: sensorStale ? pStyle.color : '#0369A1' }}>
                          {p.value}
                        </span>
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', fontWeight: 600 }}>{p.unit}</span>
                      </div>
                    )}
                    <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)' }}>
                      {p.sensorId ? `Sensor #${p.sensorId}` : 'Physical sensor reading'}
                      {p.provider ? ` • ${p.provider}` : ''}
                    </div>
                    {p.formattedTimestamp && (
                      <div style={{ fontSize: '0.62rem', color: sensorStale ? freshBadgeColor : 'var(--text-muted)', marginTop: '0.2rem', fontWeight: sensorStale ? 600 : 400 }}>
                        Obs: {p.formattedTimestamp}
                      </div>
                    )}
                    {p.unitWarning && (
                      <div
                        style={{
                          marginTop: '0.4rem',
                          padding: '0.35rem 0.45rem',
                          borderRadius: '4px',
                          background: '#FEF3C7',
                          border: '1px solid #FDE68A',
                          color: '#92400E',
                          fontSize: '0.63rem',
                          lineHeight: 1.35,
                        }}
                      >
                        <strong>Unit Notice:</strong> {p.unitWarning}
                      </div>
                    )}
                  </div>
                );
              }

              const subVal = Math.round(p.value);
              const isElevated = subVal > 100;
              const tierLabel =
                subVal <= 50 ? 'Good'
                  : subVal <= 100 ? 'Satisfactory'
                    : subVal <= 200 ? 'Moderate'
                      : subVal <= 300 ? 'Poor'
                        : subVal <= 400 ? 'Very Poor'
                          : 'Severe';
              const scalePct = Math.min(100, Math.max(2, Math.round((subVal / 500) * 100)));
              const tierColor =
                subVal <= 50 ? '#238636'
                  : subVal <= 100 ? '#65A30D'
                    : subVal <= 200 ? '#d97706'
                      : '#dc2626';

              return (
                <div 
                  key={code}
                  style={{
                    background: '#FFFFFF',
                    border: '1px solid var(--border-color)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '0.75rem'
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem' }}>
                    <span style={{ fontWeight: 700, color: 'var(--text-primary)', fontSize: '0.85rem' }}>{code}</span>
                    <span style={{
                      fontSize: '0.65rem',
                      fontFamily: 'var(--font-mono)',
                      color: tierColor,
                      fontWeight: 700
                    }}>
                      {hiddenReason ? 'Outdated' : tierLabel}
                    </span>
                  </div>

                  {hiddenReason ? (
                    <div style={{ marginBottom: '0.4rem', fontSize: '0.7rem', color: '#991B1B', fontWeight: 600 }}>
                      {hiddenReason}
                    </div>
                  ) : (
                    <>
                      <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.3rem', marginBottom: '0.4rem' }}>
                        <span className="tabular-nums" style={{ fontFamily: 'var(--font-mono)', fontSize: '1.25rem', fontWeight: 700, color: isElevated ? '#ea580c' : 'var(--text-primary)' }}>
                          {p.value}
                        </span>
                        <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>{p.unit}</span>
                      </div>

                      {/* 0-500 AQI scale indicator bar */}
                      <div style={{ width: '100%', height: '4px', background: '#E5EAE5', borderRadius: '2px', overflow: 'hidden' }}>
                        <div style={{
                          width: `${scalePct}%`,
                          height: '100%',
                          background: tierColor,
                          borderRadius: '2px'
                        }} />
                      </div>
                    </>
                  )}
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.3rem', gap: '0.3rem', flexWrap: 'wrap' }}>
                    <span style={{ fontSize: '0.65rem', color: 'var(--text-muted)' }}>
                      CPCB Sub-Index (0–500 scale)
                    </span>
                    <span style={{ fontSize: '0.58rem', fontFamily: 'var(--font-mono)', background: freshBadgeBg, color: freshBadgeColor, padding: '1px 5px', borderRadius: '4px', fontWeight: 700 }}>
                      {pStyle.shortLabel}{p.observationAgeHours != null ? ` (${p.observationAgeHours}h)` : ''}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Disclaimer / Provenance Footer */}
        {station.isSimulated ? (
          <div style={{
            background: '#FEF3C7',
            border: '1px solid #FDE68A',
            borderRadius: 'var(--radius-sm)',
            padding: '0.75rem 0.9rem',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.65rem',
            fontSize: '0.73rem',
            color: '#92400E'
          }}>
            <ShieldAlert size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <div style={{ lineHeight: 1.4 }}>
              <strong>Demonstration Simulation Note:</strong> {station.simulationNote || 'Evaluation dataset'}. Geographic coordinates correspond to valid documented Bengaluru locations; readings represent synthetic demonstration models rather than live CPCB ingest pipelines.
            </div>
          </div>
        ) : (
          <div style={{
            background: station.source === 'OpenAQ' ? '#F0F9FF' : '#F0FDF4',
            border: `1px solid ${station.source === 'OpenAQ' ? '#BAE6FD' : '#BBF7D0'}`,
            borderRadius: 'var(--radius-sm)',
            padding: '0.75rem 0.9rem',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.65rem',
            fontSize: '0.73rem',
            color: station.source === 'OpenAQ' ? '#075985' : '#166534'
          }}>
            <Activity size={16} style={{ flexShrink: 0, marginTop: '2px', color: station.source === 'OpenAQ' ? '#0284C7' : '#16a34a' }} />
            <div style={{ lineHeight: 1.4 }}>
              <strong>Live Ingestion Provenance:</strong>{' '}
              {station.source === 'OpenAQ'
                ? `Ingested via OpenAQ API v3 (https://api.openaq.org/v3/). Provider: ${station.provider || 'Partner'}. Latest target pollutant observation: `
                : 'Ingested via CPCB / data.gov.in official monitoring API. Observed timestamp: '}
              <strong>{station.lastUpdated}</strong>.
              {station.mirrorsStationId && (
                <span> Co-located mirror of primary station <strong>{station.mirrorsStationId}</strong>.</span>
              )}
            </div>
          </div>
        )}

        {/* Footer Actions */}
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '1.25rem' }}>
          <button onClick={onClose} className="btn-secondary">
            Close Station Panel
          </button>
        </div>
      </div>
    </div>
  );
};
