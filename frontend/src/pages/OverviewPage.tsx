import React, { useState, useEffect, useCallback } from 'react';
import { AqiSummaryCard } from '../components/dashboard/AqiSummaryCard';
import { MonitoringMap } from '../components/dashboard/MonitoringMap';
import { StationDetailModal } from '../components/dashboard/StationDetailModal';
import { AqiTrendChart } from '../components/dashboard/AqiTrendChart';
import { PollutantComparisonChart } from '../components/dashboard/PollutantComparisonChart';
import { ForecastChart } from '../components/dashboard/ForecastChart';
import { IntelligencePanel } from '../components/dashboard/IntelligencePanel';
import { FreshnessBadge } from '../components/common/FreshnessBadge';
import type { AqiCategory, AqiSummaryMetric, MonitoringStation } from '../types/dashboard';
import {
  fetchAqiSummary,
  fetchLiveStations,
  fetchStationTimeSeries,
  fetchHourlyForecasts,
  fetchEnvironmentalAnalysis,
  fetchCurrentWeather,
  formatTimestamp,
  triggerManualIngestion,
  type OverviewSummaryData,
  type TimeseriesResponseData,
  type HourlyForecastResponseData,
  type EnvironmentalAnalysisData,
  type CurrentWeatherData,
} from '../services/api';
import { Sparkles, RefreshCw, Clock, AlertTriangle, Database } from 'lucide-react';

interface OverviewPageProps {
  onDataRefreshed?: () => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ onDataRefreshed }) => {
  const [summary, setSummary] = useState<OverviewSummaryData | null>(null);
  const [stations, setStations] = useState<MonitoringStation[]>([]);
  const [pm25Series, setPm25Series] = useState<TimeseriesResponseData | null>(null);
  const [pm10Series, setPm10Series] = useState<TimeseriesResponseData | null>(null);
  const [forecastData, setForecastData] = useState<HourlyForecastResponseData | null>(null);
  const [analysisData, setAnalysisData] = useState<EnvironmentalAnalysisData | null>(null);
  const [cityWeather, setCityWeather] = useState<CurrentWeatherData | null>(null);

  const [trendWindowHours, setTrendWindowHours] = useState<number>(24);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isTrendLoading, setIsTrendLoading] = useState<boolean>(false);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [selectedStation, setSelectedStation] = useState<MonitoringStation | null>(null);

  const loadTrendSeries = useCallback(async (hours: number) => {
    setIsTrendLoading(true);
    try {
      const [ts25, ts10] = await Promise.all([
        fetchStationTimeSeries({ pollutant: 'PM2.5', hours }),
        fetchStationTimeSeries({ pollutant: 'PM10', hours }),
      ]);
      setPm25Series(ts25);
      setPm10Series(ts10);
    } finally {
      setIsTrendLoading(false);
    }
  }, []);

  const loadData = useCallback(async (triggerSync = false) => {
    if (triggerSync) setIsRefreshing(true);
    else setIsLoading(true);
    setErrorMsg(null);

    try {
      if (triggerSync) {
        await triggerManualIngestion();
      }

      const [sumRes, stRes, ts25, ts10, fcRes, intelRes, weatherRes] = await Promise.all([
        fetchAqiSummary(),
        fetchLiveStations(),
        fetchStationTimeSeries({ pollutant: 'PM2.5', hours: trendWindowHours }),
        fetchStationTimeSeries({ pollutant: 'PM10', hours: trendWindowHours }),
        fetchHourlyForecasts(48),
        fetchEnvironmentalAnalysis(),
        fetchCurrentWeather(),
      ]);

      if (!sumRes && !stRes.isLive) {
        setErrorMsg(stRes.error || 'Unable to reach SAANS backend API. Ensure FastAPI and Supabase are online.');
      }

      setSummary(sumRes);
      setStations(stRes.stations);
      setPm25Series(ts25);
      setPm10Series(ts10);
      setForecastData(fcRes);
      setAnalysisData(intelRes);
      setCityWeather(weatherRes);

      if (onDataRefreshed) {
        onDataRefreshed();
      }
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Unexpected error loading overview data');
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  }, [trendWindowHours, onDataRefreshed]);

  useEffect(() => {
    loadData(false);
  }, [loadData]);

  const handleWindowChange = (hours: number) => {
    setTrendWindowHours(hours);
    loadTrendSeries(hours);
  };

  const freshness = summary?.data_freshness_status || 'unavailable';
  const isStale = freshness !== 'fresh';
  const isOutdatedOrUnavailable = freshness === 'outdated' || freshness === 'unavailable';
  const obsTimeFormatted = summary?.latest_observation_time ? formatTimestamp(summary.latest_observation_time) : 'Unavailable';
  const ingestTimeFormatted = summary?.latest_ingestion_time ? formatTimestamp(summary.latest_ingestion_time) : null;

  const pm25Sparkline = (pm25Series?.series || []).slice(-7).map((p) => p.average_value);
  const pm10Sparkline = (pm10Series?.series || []).slice(-7).map((p) => p.average_value);

  const rawSummaryCards: Array<AqiSummaryMetric | null> = summary
    ? [
        summary.can_calculate_aqi && summary.citywide_aqi !== null && !isOutdatedOrUnavailable
          ? {
              title: 'Citywide CPCB NAQI',
              value: summary.citywide_aqi,
              unit: 'NAQI Index',
              category: (summary.aqi_category as AqiCategory) || undefined,
              subtext: `Dominant: ${summary.dominant_pollutant || 'N/A'} • ${summary.reporting_stations_count} reporting`,
              badgeLabel: 'Derived NAQI',
              isSimulated: false,
            }
          : null,
        summary.pm25_average !== null && !isOutdatedOrUnavailable
          ? {
              title: 'Measured PM2.5 Sub-Index',
              value: summary.pm25_average,
              unit: 'Sub-Index',
              subtext: 'CPCB 0–500 Sub-Index Scale (Satisfactory: 51–100)',
              historySparkline: pm25Sparkline,
              badgeLabel: 'CPCB Sub-Index',
              isSimulated: false,
            }
          : null,
        summary.pm10_average !== null && !isOutdatedOrUnavailable
          ? {
              title: 'Measured PM10 Sub-Index',
              value: summary.pm10_average,
              unit: 'Sub-Index',
              subtext: 'CPCB 0–500 Sub-Index Scale (Satisfactory: 51–100)',
              historySparkline: pm10Sparkline,
              badgeLabel: 'CPCB Sub-Index',
              isSimulated: false,
            }
          : null,
        summary.active_stations_count > 0
          ? {
              title: 'Station Coverage',
              value: `${summary.reporting_stations_count}/${summary.active_stations_count}`,
              unit: 'CPCB Stations',
              subtext: summary.supplementary_openaq_stations_count
                ? `${summary.active_stations_count} CPCB primary • OpenAQ supplementary (${stations.filter((s) => s.source === 'OpenAQ' && s.openaqStationType === 'community_monitor').length} community, ${stations.filter((s) => s.source === 'OpenAQ' && s.openaqStationType === 'reference_mirror').length} CPCB mirrors)`
                : `${summary.active_stations_count} registered • ${summary.reporting_stations_count} in latest cycle`,
              badgeLabel: 'Live DB',
              isSimulated: false,
            }
          : null,
        summary.dominant_pollutant && !isOutdatedOrUnavailable
          ? {
              title: 'Dominant Pollutant',
              value: summary.dominant_pollutant,
              unit: summary.sub_indices[summary.dominant_pollutant]
                ? `Sub-Index ${summary.sub_indices[summary.dominant_pollutant]}`
                : undefined,
              subtext: `Obs: ${obsTimeFormatted}`,
              badgeLabel: 'Derived',
              isSimulated: false,
            }
          : null,
      ]
    : [];
  const summaryCards: AqiSummaryMetric[] = rawSummaryCards.filter((c): c is AqiSummaryMetric => c !== null);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', paddingBottom: '2.5rem' }}>
      {/* 1. Telemetry Status Banner */}
      {isLoading ? (
        <div className="card-base" style={{ padding: '0.9rem 1.25rem', display: 'flex', alignItems: 'center', gap: '0.6rem', color: 'var(--text-secondary)' }}>
          <RefreshCw size={16} className="animate-spin" style={{ color: 'var(--primary-green)' }} />
          <span style={{ fontSize: '0.84rem' }}>Loading live CPCB telemetry, database timeseries, and Open-Meteo forecasts...</span>
        </div>
      ) : errorMsg && !summary ? (
        <div
          style={{
            background: '#FEF2F2',
            border: '1px solid #FECACA',
            borderRadius: 'var(--radius-md)',
            padding: '1rem 1.25rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '0.75rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', color: '#991B1B' }}>
            <AlertTriangle size={18} />
            <div>
              <strong style={{ display: 'block', fontSize: '0.85rem' }}>Backend Telemetry Unavailable</strong>
              <span style={{ fontSize: '0.78rem' }}>{errorMsg}</span>
            </div>
          </div>
          <button onClick={() => loadData(false)} className="btn-secondary" style={{ fontSize: '0.78rem' }}>
            <RefreshCw size={13} /> Retry Connection
          </button>
        </div>
      ) : (
        <div
          style={{
            background: freshness === 'fresh' ? '#F0FDF4' : '#FFFBEB',
            border: `1px solid ${freshness === 'fresh' ? '#BBF7D0' : '#FDE68A'}`,
            borderRadius: 'var(--radius-md)',
            padding: '0.85rem 1.25rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '0.75rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
            {isStale ? (
              <Clock size={18} style={{ color: '#D97706', flexShrink: 0 }} />
            ) : (
              <Sparkles size={18} style={{ color: '#16a34a', flexShrink: 0 }} />
            )}
            <span style={{ fontSize: '0.83rem', color: 'var(--text-primary)', lineHeight: 1.4 }}>
              <strong>
                {freshness === 'fresh'
                  ? 'Live Environmental Telemetry:'
                  : freshness === 'unavailable'
                    ? 'No Observations Available:'
                    : `CPCB Telemetry (${freshness.toUpperCase()}):`}
              </strong>{' '}
              {summary?.source_provenance || 'CPCB / data.gov.in'}.{' '}
              <strong>{summary?.reporting_stations_count ?? 0}</strong> of{' '}
              <strong>{summary?.active_stations_count ?? stations.length}</strong> Bengaluru stations reported in latest cycle.
              <span style={{ marginLeft: '0.45rem', color: isStale ? '#92400E' : 'var(--text-secondary)' }}>
                • Source Obs: <strong>{obsTimeFormatted}</strong>
                {ingestTimeFormatted && ` • Persisted: ${ingestTimeFormatted}`}
              </span>
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <FreshnessBadge
              status={freshness}
              ageHours={summary?.observation_age_hours}
              showThresholdNote
              compact
            />

            <button
              onClick={() => loadData(true)}
              disabled={isRefreshing}
              title="Trigger on-demand CPCB ingestion sync"
              style={{
                background: 'white',
                border: '1px solid var(--border-color, #E2E8F0)',
                borderRadius: 'var(--radius-sm)',
                padding: '3px 9px',
                fontSize: '0.72rem',
                cursor: isRefreshing ? 'wait' : 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
                color: 'var(--text-primary)',
                fontWeight: 600,
              }}
            >
              <RefreshCw size={11} className={isRefreshing ? 'animate-spin' : ''} />
              {isRefreshing ? 'Syncing...' : 'Sync Now'}
            </button>
          </div>
        </div>
      )}

      {/* 2. Summary Cards */}
      {isLoading ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '1rem' }}>
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="card-base" style={{ minHeight: '148px', background: 'var(--bg-card-subtle)' }} />
          ))}
        </div>
      ) : summaryCards.length > 0 ? (
        <section aria-label="Key AQI Indicators">
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '1rem' }}>
            {summaryCards.map((metric, idx) => (
              <AqiSummaryCard key={idx} metric={metric} />
            ))}
          </div>
          {summary?.calculation_notes && (
            <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', marginTop: '0.45rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <Database size={12} style={{ color: 'var(--primary-green)' }} />
              <span>{summary.calculation_notes}</span>
            </div>
          )}
        </section>
      ) : (
        <div className="card-base" style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-secondary)' }}>
          No summary metrics available from database. Trigger a sync or check database connectivity.
        </div>
      )}

      {/* 3. Main Monitoring Map */}
      <section aria-label="Bengaluru Spatial Monitoring Map">
        <MonitoringMap
          selectedStationId={selectedStation?.id}
          onSelectStation={(st) => setSelectedStation(st)}
          onInspectStation={(st) => setSelectedStation(st)}
          height="460px"
          stations={stations}
          isLive={stations.length > 0}
        />
      </section>

      {/* 4. Measured Analytics (Timeseries & CPCB Standards Comparison) — hide empty charts */}
      {((pm25Series?.series?.length ?? 0) > 0 || (pm10Series?.series?.length ?? 0) > 0 || Object.keys(summary?.pollutant_averages || {}).length > 0) && (
        <section aria-label="Air Quality Analytics">
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(420px, 1fr))',
              gap: '1.25rem',
            }}
            className="analytics-grid"
          >
            {((pm25Series?.series?.length ?? 0) > 0 || (pm10Series?.series?.length ?? 0) > 0) && (
              <AqiTrendChart
                height={270}
                pm25Series={pm25Series}
                pm10Series={pm10Series}
                isLoading={isTrendLoading || isLoading}
                windowHours={trendWindowHours}
                onChangeWindowHours={handleWindowChange}
              />
            )}
            {Object.keys(summary?.pollutant_averages || {}).length > 0 && !isOutdatedOrUnavailable && (
              <PollutantComparisonChart
                height={270}
                pollutantAverages={summary?.pollutant_averages}
                isLoading={isLoading}
              />
            )}
          </div>
        </section>
      )}

      {/* 5. Open-Meteo Modelled Forecast Section (hidden when empty) */}
      {(isLoading || (forecastData?.points?.length ?? 0) > 0) && (
        <section aria-label="Forecast Intelligence">
          <ForecastChart
            height={260}
            forecastData={forecastData}
            selectedMetric="modelled_aqi"
            currentMeasuredValue={!isOutdatedOrUnavailable ? (summary?.citywide_aqi ?? null) : null}
            isLoading={isLoading}
          />
        </section>
      )}

      {/* 6. Rule-Based Environmental Intelligence Panel */}
      <section aria-label="Environmental Intelligence Factors">
        <IntelligencePanel analysis={analysisData} isLoading={isLoading} />
      </section>

      <StationDetailModal
        station={selectedStation}
        cityWeather={cityWeather}
        onClose={() => setSelectedStation(null)}
      />

      <style>{`
        @media (max-width: 900px) {
          .analytics-grid {
            grid-template-columns: 1fr !important;
          }
        }
      `}</style>
    </div>
  );
};
