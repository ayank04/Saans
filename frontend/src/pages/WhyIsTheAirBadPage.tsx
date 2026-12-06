import React, { useState, useEffect, useCallback } from 'react';
import {
  fetchEnvironmentalAnalysis,
  formatTimestamp,
  type EnvironmentalAnalysisData,
} from '../services/api';
import { IntelligencePanel } from '../components/dashboard/IntelligencePanel';
import { FreshnessBadge } from '../components/common/FreshnessBadge';
import { Wind, Thermometer, Droplets, Gauge, Compass, RefreshCw, AlertTriangle, Layers } from 'lucide-react';

export const WhyIsTheAirBadPage: React.FC = () => {
  const [analysis, setAnalysis] = useState<EnvironmentalAnalysisData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadAnalysis = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchEnvironmentalAnalysis();
      if (!res) {
        setErrorMsg('Unable to load environmental analysis from backend.');
      }
      setAnalysis(res);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load analysis.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAnalysis();
  }, [loadAnalysis]);

  const weather = analysis?.weather_context;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', paddingBottom: '2.5rem' }}>
      {/* Header Bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
            Atmospheric Dispersion & Rule-Based Causal Intelligence
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            Transparent physical analysis combining CPCB measured pollutants with Open-Meteo meteorological dispersion
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          {analysis && (
            <FreshnessBadge
              status={analysis.data_freshness_status}
              showThresholdNote
              compact
            />
          )}
          <span
            style={{
              fontSize: '0.68rem',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700,
              padding: '3px 9px',
              borderRadius: 'var(--radius-full)',
              background: '#EFF6FF',
              color: '#1D4ED8',
              border: '1px solid #BFDBFE',
            }}
          >
            RULE-BASED + MODELLED WEATHER
          </span>
          <button onClick={loadAnalysis} className="btn-secondary" style={{ fontSize: '0.72rem', padding: '4px 10px' }}>
            <RefreshCw size={12} className={isLoading ? 'animate-spin' : ''} /> Refresh
          </button>
        </div>
      </div>

      {analysis?.is_stale && (
        <div
          style={{
            background: '#FEF3C7',
            border: '1px solid #FCD34D',
            borderRadius: 'var(--radius-md)',
            padding: '0.85rem 1.1rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.6rem',
            color: '#92400E',
            fontSize: '0.8rem',
          }}
        >
          <AlertTriangle size={17} style={{ flexShrink: 0 }} />
          <span>
            <strong>Data Freshness Notice:</strong> Measured CPCB pollutant baseline ({analysis.data_freshness_status.toUpperCase()}
            {analysis.observation_timestamp ? `, obs: ${formatTimestamp(analysis.observation_timestamp)}` : ''}) lags behind current Open-Meteo meteorological conditions. Interpret cross-source dispersion relationships accordingly.
          </span>
        </div>
      )}

      {errorMsg && (
        <div
          style={{
            background: '#FEF2F2',
            border: '1px solid #FECACA',
            borderRadius: 'var(--radius-md)',
            padding: '0.85rem 1rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
            color: '#991B1B',
            fontSize: '0.8rem',
          }}
        >
          <AlertTriangle size={16} />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Physical Dispersion Metrics Summary */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>
        {analysis?.ventilation_coefficient_m2_s !== null && analysis?.ventilation_coefficient_m2_s !== undefined && (
          <div className="card-base" style={{ padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
                Ventilation Coefficient
              </span>
              <span className="badge-simulated">MODELLED METEOROLOGY</span>
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.6rem', fontWeight: 800, color: 'var(--primary-green)', fontFamily: 'var(--font-mono)', marginTop: '0.35rem' }}>
              {analysis.ventilation_coefficient_m2_s.toLocaleString()} m²/s
            </div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
              {analysis?.ventilation_status || 'Wind speed × boundary layer height'}
            </div>
          </div>
        )}

        {analysis &&
          analysis.data_freshness_status !== 'outdated' &&
          analysis.data_freshness_status !== 'unavailable' &&
          analysis.pm25_pm10_ratio !== null &&
          analysis.pm25_pm10_ratio !== undefined && (
            <div className="card-base" style={{ padding: '1rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
                  PM2.5 / PM10 Ratio {analysis?.pm25_pm10_ratio_semantics === 'derived_concentration' ? '(Derived)' : ''}
                </span>
                <span className="badge-simulated">DERIVED</span>
              </div>
              <div className="tabular-nums" style={{ fontSize: '1.6rem', fontWeight: 800, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: '0.35rem' }}>
                {analysis.pm25_pm10_ratio.toFixed(2)}
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
                {`${
                  analysis.pm25_pm10_ratio >= 0.6
                    ? 'Fine combustion aerosol signature (>=0.60)'
                    : analysis.pm25_pm10_ratio <= 0.45
                      ? 'Coarse dust / resuspension signature (<=0.45)'
                      : 'Mixed fine & coarse particulate profile'
                }${analysis.pm25_pm10_ratio_semantics === 'derived_concentration' ? ' • inverted from CPCB sub-indices' : ''}`}
              </div>
            </div>
          )}

        {analysis &&
          analysis.data_freshness_status !== 'outdated' &&
          analysis.data_freshness_status !== 'unavailable' &&
          analysis.dominant_pollutant && (
            <div className="card-base" style={{ padding: '1rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-secondary)', textTransform: 'uppercase' }}>
                  Dominant Measured Pollutant
                </span>
                <span style={{ fontSize: '0.62rem', fontFamily: 'var(--font-mono)', fontWeight: 700, padding: '2px 6px', borderRadius: '9999px', background: '#DCFCE7', color: '#15803D' }}>
                  MEASURED
                </span>
              </div>
              <div className="tabular-nums" style={{ fontSize: '1.6rem', fontWeight: 800, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', marginTop: '0.35rem' }}>
                {analysis.dominant_pollutant}
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', marginTop: '0.25rem' }}>
                {analysis?.observation_timestamp
                  ? `Obs: ${formatTimestamp(analysis.observation_timestamp)}`
                  : 'No recent observation timestamp'}
              </div>
            </div>
          )}
      </div>

      {/* Live Modelled Meteorological Context Grid */}
      <div className="card-base" style={{ padding: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.85rem', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div>
            <h3 style={{ fontSize: '0.98rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
              Bengaluru Meteorological Context (Open-Meteo Modelled)
            </h3>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
              {weather?.timestamp ? `Analysis Time: ${formatTimestamp(weather.timestamp)}` : 'Weather snapshot'}
            </span>
          </div>
          <span className="badge-simulated">MODELLED METEOROLOGY</span>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.85rem' }}>
          <div style={{ background: 'var(--bg-card-subtle)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
              <Thermometer size={14} /> Temperature
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 700, fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
              {weather?.temperature_c ?? 'N/A'}{weather?.temperature_c !== null && weather?.temperature_c !== undefined ? '°C' : ''}
            </div>
          </div>

          <div style={{ background: 'var(--bg-card-subtle)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
              <Droplets size={14} /> Relative Humidity
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 700, fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
              {weather?.relative_humidity_pct ?? 'N/A'}{weather?.relative_humidity_pct !== null && weather?.relative_humidity_pct !== undefined ? '%' : ''}
            </div>
          </div>

          <div style={{ background: 'var(--bg-card-subtle)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
              <Wind size={14} /> Surface Wind
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 700, fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
              {weather?.wind_speed_kmh ?? 'N/A'}{weather?.wind_speed_kmh !== null && weather?.wind_speed_kmh !== undefined ? ' km/h' : ''}
            </div>
          </div>

          <div style={{ background: 'var(--bg-card-subtle)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
              <Compass size={14} /> Wind Direction
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 700, fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
              {weather?.wind_direction_deg ?? 'N/A'}{weather?.wind_direction_deg !== null && weather?.wind_direction_deg !== undefined ? '°' : ''}
            </div>
          </div>

          <div style={{ background: 'var(--bg-card-subtle)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
              <Layers size={14} /> Boundary Layer Height
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 700, fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
              {weather?.boundary_layer_height_m !== null && weather?.boundary_layer_height_m !== undefined
                ? `${Math.round(weather.boundary_layer_height_m)} m`
                : 'N/A'}
            </div>
          </div>

          <div style={{ background: 'var(--bg-card-subtle)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
              <Gauge size={14} /> Surface Pressure
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 700, fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
              {weather?.surface_pressure_hpa ?? 'N/A'}{weather?.surface_pressure_hpa !== null && weather?.surface_pressure_hpa !== undefined ? ' hPa' : ''}
            </div>
          </div>
        </div>
      </div>

      {/* Primary Rule-Based Intelligence Factors */}
      <IntelligencePanel analysis={analysis} isLoading={isLoading} />
    </div>
  );
};
