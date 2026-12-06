import React, { useState, useEffect, useCallback } from 'react';
import {
  fetchHourlyForecasts,
  fetchAqiSummary,
  formatTimestamp,
  type HourlyForecastResponseData,
  type OverviewSummaryData,
} from '../services/api';
import { ForecastChart, type ForecastMetricKey } from '../components/dashboard/ForecastChart';
import { FreshnessBadge } from '../components/common/FreshnessBadge';
import { getAqiCategoryColor, getAqiCategoryBg } from '../data/demoData';
import { Cpu, RefreshCw, AlertTriangle, Wind, Thermometer } from 'lucide-react';

const HORIZONS = [24, 48, 72, 120] as const;
const METRIC_OPTIONS: Array<{ key: ForecastMetricKey; label: string }> = [
  { key: 'modelled_aqi', label: 'Modelled AQI' },
  { key: 'pm25', label: 'PM2.5 (µg/m³)' },
  { key: 'pm10', label: 'PM10 (µg/m³)' },
  { key: 'no2', label: 'NO2 (µg/m³)' },
];

export const ForecastsPage: React.FC = () => {
  const [horizonHours, setHorizonHours] = useState<number>(72);
  const [selectedMetric, setSelectedMetric] = useState<ForecastMetricKey>('modelled_aqi');
  const [forecastData, setForecastData] = useState<HourlyForecastResponseData | null>(null);
  const [summary, setSummary] = useState<OverviewSummaryData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadForecasts = useCallback(async (hours: number, refresh = false) => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const [fc, sum] = await Promise.all([
        fetchHourlyForecasts(hours, refresh),
        fetchAqiSummary(),
      ]);
      if (!fc || fc.points.length === 0) {
        setErrorMsg(fc?.error || 'Unable to load Open-Meteo forecasts from backend.');
      }
      setForecastData(fc);
      setSummary(sum);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Forecast request failed.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadForecasts(horizonHours, false);
  }, [horizonHours, loadForecasts]);

  // Only overlay CPCB measured citywide AQI on the Index view when ground data is not outdated; NEVER overlay CPCB sub-indices onto Open-Meteo µg/m³ concentrations.
  const currentMeasuredValue =
    selectedMetric === 'modelled_aqi' && summary && summary.data_freshness_status !== 'outdated'
      ? summary.citywide_aqi
      : null;

  const firstForecastPoint = forecastData?.points?.[0];
  const sampleTimelinePoints = (forecastData?.points || [])
    .filter((_, idx) => (horizonHours <= 48 ? idx % 3 === 0 : idx % 6 === 0))
    .filter((pt) => pt.modelled_aqi !== null || pt.pm25 !== null || pt.pm10 !== null || pt.no2 !== null);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', paddingBottom: '2.5rem' }}>
      {/* Header Bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
            {horizonHours === 120 ? '5-Day (120h)' : `${horizonHours}-Hour`} Modelled Air Quality Forecasts
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            Open-Meteo / CAMS regional numerical atmospheric forecasts paired with weather dispersion parameters
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <span
            style={{
              fontSize: '0.68rem',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700,
              padding: '3px 9px',
              borderRadius: 'var(--radius-full)',
              background: '#F3F4F6',
              color: '#374151',
              border: '1px solid #D1D5DB',
            }}
          >
            MODELLED ESTIMATE (NO ML CORRECTION)
          </span>
          <button
            onClick={() => loadForecasts(horizonHours, true)}
            disabled={isLoading}
            className="btn-secondary"
            style={{ fontSize: '0.72rem', padding: '4px 10px' }}
          >
            <RefreshCw size={12} className={isLoading ? 'animate-spin' : ''} /> Refresh
          </button>
        </div>
      </div>

      {/* Controls Toolbar */}
      <div className="card-base" style={{ padding: '0.85rem 1.25rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '0.76rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Forecast Horizon:</span>
          {HORIZONS.map((h) => (
            <button
              key={h}
              onClick={() => setHorizonHours(h)}
              style={{
                padding: '4px 10px',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.75rem',
                fontWeight: 600,
                cursor: 'pointer',
                border: `1px solid ${horizonHours === h ? 'var(--primary-green)' : 'var(--border-color)'}`,
                background: horizonHours === h ? 'var(--primary-green)' : '#FFFFFF',
                color: horizonHours === h ? '#FFFFFF' : 'var(--text-primary)',
              }}
            >
              {h === 120 ? '5 Days (120h)' : `${h} Hours`}
            </button>
          ))}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '0.76rem', fontWeight: 600, color: 'var(--text-secondary)' }}>Parameter:</span>
          {METRIC_OPTIONS.map((m) => (
            <button
              key={m.key}
              onClick={() => setSelectedMetric(m.key)}
              style={{
                padding: '4px 10px',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.75rem',
                fontWeight: 600,
                cursor: 'pointer',
                border: `1px solid ${selectedMetric === m.key ? 'var(--primary-green)' : 'var(--border-color)'}`,
                background: selectedMetric === m.key ? 'var(--pale-green)' : '#FFFFFF',
                color: selectedMetric === m.key ? 'var(--primary-green)' : 'var(--text-secondary)',
              }}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {errorMsg && (
        <div
          style={{
            background: '#FEF2F2',
            border: '1px solid #FECACA',
            borderRadius: 'var(--radius-md)',
            padding: '0.85rem 1rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.6rem',
            color: '#991B1B',
            fontSize: '0.8rem',
          }}
        >
          <AlertTriangle size={16} />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Current Measured vs Current Hour Modelled Comparison */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem' }}>
        <div className="card-base" style={{ padding: '1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.74rem', fontWeight: 700, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
              CPCB Ground Measured
            </span>
            <span style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', fontWeight: 700, padding: '2px 7px', borderRadius: '9999px', background: '#DCFCE7', color: '#15803D' }}>
              MEASURED
            </span>
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>
            {currentMeasuredValue !== null ? currentMeasuredValue : 'Unavailable'}
          </div>
          <div style={{ marginTop: '0.3rem', display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
            <FreshnessBadge
              status={summary?.data_freshness_status}
              ageHours={summary?.observation_age_hours}
              compact
            />
            <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>
              {summary?.latest_observation_time ? formatTimestamp(summary.latest_observation_time) : 'Unavailable'}
            </span>
          </div>
        </div>

        <div className="card-base" style={{ padding: '1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.74rem', fontWeight: 700, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
              Open-Meteo / CAMS Baseline
            </span>
            <span style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', fontWeight: 700, padding: '2px 7px', borderRadius: '9999px', background: '#F3F4F6', color: '#374151' }}>
              MODELLED
            </span>
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.75rem', fontWeight: 800, color: 'var(--primary-green)', fontFamily: 'var(--font-mono)' }}>
            {firstForecastPoint && firstForecastPoint[selectedMetric] !== null ? firstForecastPoint[selectedMetric] : 'N/A'}
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
            Run Ref: {forecastData?.reference_time ? formatTimestamp(forecastData.reference_time) : 'N/A'}
          </div>
        </div>

        <div className="card-base" style={{ padding: '1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.74rem', fontWeight: 700, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
              Model & ML Attribution
            </span>
            <Cpu size={14} style={{ color: 'var(--primary-green)' }} />
          </div>
          <div style={{ fontSize: '0.84rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            ECMWF / CAMS via Open-Meteo
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', marginTop: '0.25rem', lineHeight: 1.4 }}>
            {forecastData?.ml_note || 'Raw NWP model estimates. Local XGBoost bias correction is not yet trained.'}
          </div>
        </div>
      </div>

      {/* Main Interactive Forecast Chart (hidden cleanly if no points returned) */}
      {(isLoading || (forecastData?.points?.length ?? 0) > 0) ? (
        <ForecastChart
          height={320}
          forecastData={forecastData}
          selectedMetric={selectedMetric}
          currentMeasuredValue={currentMeasuredValue}
          isLoading={isLoading}
        />
      ) : (
        <div className="card-base" style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--text-secondary)', fontSize: '0.84rem' }}>
          No modelled forecast intervals are currently available for the selected horizon.
        </div>
      )}

      {/* Chronological Breakdown (only when valid points exist) */}
      {sampleTimelinePoints.length > 0 && (
        <div>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 700, marginBottom: '0.75rem', color: 'var(--text-primary)' }}>
            Chronological Forecast Breakdown (Modelled Intervals)
          </h3>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(195px, 1fr))', gap: '0.85rem' }}>
            {sampleTimelinePoints.map((pt, idx) => {
              const cat = pt.aqi_category || 'Unavailable';
              const color = getAqiCategoryColor(cat);
              const bg = getAqiCategoryBg(cat);
              const rawTs = /(?:Z|[+-]\d{2}:\d{2})$/i.test(pt.timestamp) ? pt.timestamp : `${pt.timestamp}Z`;
              const timeFormatted = new Date(rawTs).toLocaleString('en-IN', {
                timeZone: 'Asia/Kolkata',
                day: '2-digit',
                month: 'short',
                hour: '2-digit',
                minute: '2-digit',
                hour12: false,
              }) + ' IST';

              return (
                <div
                  key={idx}
                  className="card-base"
                  style={{ padding: '0.85rem', display: 'flex', flexDirection: 'column', gap: '0.45rem' }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem' }}>
                    <span className="tabular-nums" style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                      {timeFormatted}
                    </span>
                    {pt.aqi_category && (
                      <span style={{ fontSize: '0.62rem', fontWeight: 700, padding: '0.1rem 0.4rem', borderRadius: 'var(--radius-full)', background: bg, color }}>
                        {cat}
                      </span>
                    )}
                  </div>

                  <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between' }}>
                    <span className="tabular-nums" style={{ fontSize: '1.35rem', fontWeight: 800, color, fontFamily: 'var(--font-mono)' }}>
                      {pt.modelled_aqi ?? (pt.pm25 != null ? `${pt.pm25} µg/m³` : 'Unavailable')}
                    </span>
                    {pt.modelled_aqi !== null && pt.pm25 !== null && (
                      <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                        PM2.5: {pt.pm25} µg/m³
                      </span>
                    )}
                  </div>

                  <div style={{ fontSize: '0.68rem', color: 'var(--text-muted)', display: 'flex', justifyContent: 'space-between', borderTop: '1px solid var(--border-subtle)', paddingTop: '0.35rem' }}>
                    <span style={{ display: 'flex', alignItems: 'center', gap: '3px' }}>
                      <Wind size={11} /> {pt.wind_speed_kmh ?? '--'} km/h
                    </span>
                    <span style={{ display: 'flex', alignItems: 'center', gap: '3px' }}>
                      <Thermometer size={11} /> {pt.temperature_c ?? '--'}°C
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
