import React, { useState, useRef, useEffect, useCallback } from 'react';
import { getAqiCategoryColor, getAqiCategoryBg } from '../data/demoData';
import { MonitoringMap } from '../components/dashboard/MonitoringMap';
import { StationDetailModal } from '../components/dashboard/StationDetailModal';
import { FreshnessBadge } from '../components/common/FreshnessBadge';
import { getFreshnessStyle, getHiddenReadingReason } from '../utils/freshness';
import type { MonitoringStation } from '../types/dashboard';
import {
  fetchLiveStations,
  fetchCurrentWeather,
  formatTimestamp,
  type CurrentWeatherData,
} from '../services/api';
import { Search, MapPin, X, ArrowUpDown, ExternalLink, SlidersHorizontal, RefreshCw, AlertTriangle } from 'lucide-react';

interface MapExplorerPageProps {
  initialSelectedStationId?: string;
}

const POLLUTANT_FILTER_OPTIONS = ['all', 'PM2.5', 'PM10', 'NO2', 'SO2', 'O3', 'CO', 'NH3'] as const;

export const MapExplorerPage: React.FC<MapExplorerPageProps> = ({ initialSelectedStationId }) => {
  const [stations, setStations] = useState<MonitoringStation[]>([]);
  const [cityWeather, setCityWeather] = useState<CurrentWeatherData | null>(null);
  const [isLive, setIsLive] = useState<boolean>(false);
  const [liveTimestamp, setLiveTimestamp] = useState<string | null>(null);
  const [latestIngestionTime, setLatestIngestionTime] = useState<string | null>(null);
  const [freshnessStatus, setFreshnessStatus] = useState<string>('unavailable');
  const [distinctPhysicalCount, setDistinctPhysicalCount] = useState<number>(0);
  const [overlapMirrorCount, setOverlapMirrorCount] = useState<number>(0);
  const [isFetching, setIsFetching] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [selectedStationId, setSelectedStationId] = useState<string>('');
  const [searchFilter, setSearchFilter] = useState('');
  const [sourceFilter, setSourceFilter] = useState<'all' | 'cpcb' | 'openaq' | 'community'>('all');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const [pollutantFilter, setPollutantFilter] = useState<string>('all');
  const [sortBy, setSortBy] = useState<'aqi-desc' | 'aqi-asc' | 'name'>('aqi-desc');
  const [modalStation, setModalStation] = useState<MonitoringStation | null>(null);

  const cardRefs = useRef<Record<string, HTMLDivElement | null>>({});

  const loadStations = useCallback(async () => {
    setIsFetching(true);
    setErrorMsg(null);
    try {
      const [res, weather] = await Promise.all([fetchLiveStations(), fetchCurrentWeather()]);
      setCityWeather(weather);

      if (res.isLive && res.stations.length > 0) {
        setStations(res.stations);
        setIsLive(true);
        setLiveTimestamp(res.rawTimestamp ? formatTimestamp(res.rawTimestamp) : res.stations[0].lastUpdated);
        setLatestIngestionTime(res.latestIngestionTime ? formatTimestamp(res.latestIngestionTime) : null);
        setFreshnessStatus(res.dataFreshnessStatus || 'fresh');
        setDistinctPhysicalCount(res.distinctPhysicalStationsCount ?? res.stations.length);
        setOverlapMirrorCount(res.openaqOverlapsPrimaryCount ?? 0);

        if (initialSelectedStationId && res.stations.some((s) => s.id === initialSelectedStationId)) {
          setSelectedStationId(initialSelectedStationId);
        } else {
          setSelectedStationId((prev) => prev || res.stations[0].id);
        }
      } else {
        setStations([]);
        setIsLive(false);
        setErrorMsg(res.error || 'No live monitoring stations found in database.');
      }
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load monitoring stations.');
    } finally {
      setIsFetching(false);
    }
  }, [initialSelectedStationId]);

  useEffect(() => {
    loadStations();
  }, [loadStations]);

  useEffect(() => {
    if (initialSelectedStationId && stations.some((s) => s.id === initialSelectedStationId)) {
      setSelectedStationId(initialSelectedStationId);
    }
  }, [initialSelectedStationId, stations]);

  const selectedStation = stations.find((s) => s.id === selectedStationId) || stations[0] || null;

  const filteredStations = stations
    .filter((s) => {
      const q = searchFilter.toLowerCase();
      const matchesSearch =
        s.name.toLowerCase().includes(q) ||
        s.area.toLowerCase().includes(q) ||
        s.source.toLowerCase().includes(q) ||
        (s.provider || '').toLowerCase().includes(q);
      const matchesSource =
        sourceFilter === 'all' ||
        (sourceFilter === 'openaq'
          ? s.source === 'OpenAQ'
          : sourceFilter === 'community'
            ? s.source === 'OpenAQ' && s.openaqStationType === 'community_monitor'
            : s.source !== 'OpenAQ');
      const matchesCategory = categoryFilter === 'all' || s.category.toLowerCase() === categoryFilter.toLowerCase();
      const matchesPollutant = pollutantFilter === 'all' || Boolean(s.pollutants[pollutantFilter]);
      return matchesSearch && matchesSource && matchesCategory && matchesPollutant;
    })
    .sort((a, b) => {
      if (sortBy === 'aqi-desc') return (b.currentAqi ?? -1) - (a.currentAqi ?? -1);
      if (sortBy === 'aqi-asc') return (a.currentAqi ?? 9999) - (b.currentAqi ?? 9999);
      return a.name.localeCompare(b.name);
    });

  useEffect(() => {
    if (selectedStationId && cardRefs.current[selectedStationId]) {
      cardRefs.current[selectedStationId]?.scrollIntoView({
        behavior: 'smooth',
        block: 'nearest',
      });
    }
  }, [selectedStationId]);

  const handleResetFilters = () => {
    setSearchFilter('');
    setSourceFilter('all');
    setCategoryFilter('all');
    setPollutantFilter('all');
    setSortBy('aqi-desc');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', paddingBottom: '2.5rem' }}>
      {/* Page Header Bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
            Geospatial Air Quality Explorer
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            Bengaluru ground monitoring network (WGS84 EPSG:4326)
            {distinctPhysicalCount > 0 && ` • ${distinctPhysicalCount} distinct physical sites`}
            {overlapMirrorCount > 0 && ` (${overlapMirrorCount} OpenAQ feeds mirror primary CPCB sites)`}
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          {isFetching ? (
            <span style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '5px' }}>
              <RefreshCw size={13} className="animate-spin" /> Loading live stations...
            </span>
          ) : isLive ? (
            <>
              <FreshnessBadge
                status={freshnessStatus}
                sourceLabel={`${stations.filter((s) => !s.isStale).length}/${stations.length} Fresh`}
                observationTime={liveTimestamp}
                ingestionTime={latestIngestionTime}
                showThresholdNote
              />
            </>
          ) : (
            <span className="badge-demo">UNAVAILABLE</span>
          )}
          <button onClick={loadStations} className="btn-secondary" style={{ fontSize: '0.72rem', padding: '3px 8px' }}>
            <RefreshCw size={12} /> Refresh
          </button>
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
            justifyContent: 'space-between',
            color: '#991B1B',
            fontSize: '0.8rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <AlertTriangle size={16} />
            <span>{errorMsg}</span>
          </div>
          <button onClick={loadStations} className="btn-secondary" style={{ fontSize: '0.72rem' }}>
            Retry
          </button>
        </div>
      )}

      {/* Main 2-column layout */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '365px 1fr',
          gap: '1.25rem',
          minHeight: '640px',
        }}
        className="map-explorer-layout"
      >
        {/* Left station selector list */}
        <div
          className="card-base"
          style={{
            display: 'flex',
            flexDirection: 'column',
            padding: '1rem',
            height: '660px',
            overflow: 'hidden',
          }}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', marginBottom: '0.75rem' }}>
            <div style={{ position: 'relative' }}>
              <Search size={15} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-muted)' }} />
              <input
                type="text"
                placeholder="Search station or area..."
                value={searchFilter}
                onChange={(e) => setSearchFilter(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.45rem 0.5rem 0.45rem 2.1rem',
                  fontSize: '0.78rem',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-sm)',
                  background: '#FFFFFF',
                  color: 'var(--text-primary)',
                  outline: 'none',
                  boxSizing: 'border-box',
                }}
              />
              {searchFilter && (
                <button
                  onClick={() => setSearchFilter('')}
                  aria-label="Clear station search"
                  style={{
                    position: 'absolute',
                    right: '8px',
                    top: '50%',
                    transform: 'translateY(-50%)',
                    background: 'none',
                    border: 'none',
                    color: 'var(--text-muted)',
                    cursor: 'pointer',
                    padding: '2px',
                  }}
                >
                  <X size={13} />
                </button>
              )}
            </div>

            {/* Source Filter Chips */}
            <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap', alignItems: 'center' }}>
              <span style={{ fontSize: '0.66rem', color: 'var(--text-muted)', fontWeight: 600 }}>Source:</span>
              {(
                [
                  { key: 'all', label: 'All Sources' },
                  { key: 'cpcb', label: 'CPCB (Sub-Index)' },
                  { key: 'openaq', label: 'OpenAQ (Physical)' },
                  { key: 'community', label: 'AirGradient Community' },
                ] as const
              ).map((src) => (
                <button
                  key={src.key}
                  onClick={() => setSourceFilter(src.key)}
                  style={{
                    background: sourceFilter === src.key ? (src.key === 'community' ? '#6D28D9' : src.key === 'openaq' ? '#0284C7' : 'var(--primary-green)') : 'var(--bg-card-subtle)',
                    color: sourceFilter === src.key ? '#FFFFFF' : 'var(--text-secondary)',
                    fontSize: '0.66rem',
                    fontWeight: 600,
                    border: `1px solid ${sourceFilter === src.key ? (src.key === 'community' ? '#6D28D9' : src.key === 'openaq' ? '#0284C7' : 'var(--primary-green)') : 'var(--border-subtle)'}`,
                    borderRadius: 'var(--radius-sm)',
                    padding: '2px 6px',
                    cursor: 'pointer',
                  }}
                >
                  {src.label}
                </button>
              ))}
            </div>

            {/* Pollutant Filter Chips */}
            <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap', alignItems: 'center' }}>
              <span style={{ fontSize: '0.66rem', color: 'var(--text-muted)', fontWeight: 600 }}>Pollutant:</span>
              {POLLUTANT_FILTER_OPTIONS.map((pol) => (
                <button
                  key={pol}
                  onClick={() => setPollutantFilter(pol)}
                  style={{
                    background: pollutantFilter === pol ? 'var(--primary-green)' : 'var(--bg-card-subtle)',
                    color: pollutantFilter === pol ? '#FFFFFF' : 'var(--text-secondary)',
                    fontSize: '0.66rem',
                    fontWeight: 600,
                    border: `1px solid ${pollutantFilter === pol ? 'var(--primary-green)' : 'var(--border-subtle)'}`,
                    borderRadius: 'var(--radius-sm)',
                    padding: '2px 6px',
                    cursor: 'pointer',
                  }}
                >
                  {pol === 'all' ? 'All' : pol}
                </button>
              ))}
            </div>

            {/* Category Filter & Sort */}
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                aria-label="Filter by AQI category"
                style={{
                  background: '#FFFFFF',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: '0.7rem',
                  color: 'var(--text-secondary)',
                  padding: '3px 6px',
                  outline: 'none',
                  cursor: 'pointer',
                }}
              >
                <option value="all">All Categories</option>
                <option value="good">Good</option>
                <option value="satisfactory">Satisfactory</option>
                <option value="moderate">Moderate</option>
                <option value="poor">Poor</option>
                <option value="unavailable">Unavailable AQI</option>
              </select>

              <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                <ArrowUpDown size={12} style={{ color: 'var(--text-muted)' }} />
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as 'aqi-desc' | 'aqi-asc' | 'name')}
                  aria-label="Sort stations"
                  style={{
                    background: '#FFFFFF',
                    border: '1px solid var(--border-color)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.7rem',
                    color: 'var(--text-secondary)',
                    padding: '3px 6px',
                    outline: 'none',
                    cursor: 'pointer',
                  }}
                >
                  <option value="aqi-desc">AQI (High)</option>
                  <option value="aqi-asc">AQI (Low)</option>
                  <option value="name">Name</option>
                </select>
              </div>
            </div>
          </div>

          {/* Scrollable station list */}
          <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.5rem', paddingRight: '2px' }}>
            {isFetching ? (
              <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                Querying PostgreSQL/PostGIS station records...
              </div>
            ) : filteredStations.length === 0 ? (
              <div
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  padding: '2.5rem 1rem',
                  textAlign: 'center',
                  color: 'var(--text-secondary)',
                  gap: '0.75rem',
                }}
              >
                <SlidersHorizontal size={28} style={{ color: 'var(--text-muted)' }} />
                <div>
                  <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                    No stations match filter
                  </div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                    Clear filters or check backend telemetry connectivity.
                  </div>
                </div>
                <button onClick={handleResetFilters} className="btn-secondary" style={{ fontSize: '0.72rem', padding: '0.35rem 0.75rem' }}>
                  Reset Filters
                </button>
              </div>
            ) : (
              filteredStations.map((station) => {
                const isOpenAQ = station.source === 'OpenAQ';
                const isCommunityMonitor = isOpenAQ && station.openaqStationType === 'community_monitor';
                const color = isCommunityMonitor ? '#6D28D9' : isOpenAQ ? '#0369A1' : getAqiCategoryColor(station.category);
                const isSelected = selectedStationId === station.id;
                const isUnavailable = station.currentAqi === null;
                const displayedPollutantKey =
                  pollutantFilter !== 'all' && station.pollutants[pollutantFilter]
                    ? pollutantFilter
                    : station.pollutants['PM2.5']
                      ? 'PM2.5'
                      : null;
                const displayedPollutant = displayedPollutantKey ? station.pollutants[displayedPollutantKey] : null;
                const stalePollutantsCount = Object.values(station.pollutants).filter((p) => p.isStale).length;
                const unitWarningCount = Object.values(station.pollutants).filter((p) => Boolean(p.unitWarning)).length;

                return (
                  <div
                    key={station.id}
                    ref={(el) => {
                      cardRefs.current[station.id] = el;
                    }}
                    onClick={() => setSelectedStationId(station.id)}
                    style={{
                      background: isSelected ? (isOpenAQ ? '#F0F9FF' : 'var(--pale-green)') : '#FFFFFF',
                      border: `1px solid ${isSelected ? (isOpenAQ ? '#0284C7' : 'var(--primary-green)') : 'var(--border-color)'}`,
                      borderRadius: 'var(--radius-md)',
                      padding: '0.75rem',
                      cursor: 'pointer',
                      transition: 'all var(--transition-fast)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.25rem', gap: '0.5rem' }}>
                      <span style={{ fontSize: '0.83rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                        {station.name}
                      </span>
                      <span
                        className="tabular-nums"
                        style={{
                          fontFamily: 'var(--font-mono)',
                          fontSize: isOpenAQ ? '0.68rem' : '0.88rem',
                          fontWeight: 800,
                          color: station.dataFreshnessStatus === 'outdated' && !isOpenAQ ? '#991B1B' : color,
                          flexShrink: 0,
                        }}
                      >
                        {isOpenAQ
                          ? 'OPENAQ'
                          : station.dataFreshnessStatus === 'outdated'
                            ? 'Outdated'
                            : isUnavailable
                              ? 'N/A'
                              : station.currentAqi}
                      </span>
                    </div>

                    <div style={{ fontSize: '0.7rem', color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>
                      {isOpenAQ ? `OpenAQ (${station.provider || 'Partner'})` : station.source} • {station.lastUpdated}
                    </div>

                    {isOpenAQ && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem', marginBottom: '0.38rem' }}>
                        <span
                          style={{
                            fontSize: '0.6rem',
                            fontFamily: 'var(--font-mono)',
                            fontWeight: 700,
                            padding: '1px 5px',
                            borderRadius: '4px',
                            background: isCommunityMonitor ? '#F3E8FF' : '#E0F2FE',
                            color: isCommunityMonitor ? '#6D28D9' : '#0369A1',
                            border: `1px solid ${isCommunityMonitor ? '#DDD6FE' : '#BAE6FD'}`,
                          }}
                        >
                          {isCommunityMonitor ? 'COMMUNITY MONITOR' : station.mirrorsStationId ? 'CPCB MIRROR' : 'CPCB VIA OPENAQ'}
                        </span>
                        {station.mirrorsStationId && (
                          <span style={{ fontSize: '0.62rem', color: '#92400E', fontWeight: 500 }}>
                            Same physical site as CPCB primary
                          </span>
                        )}
                      </div>
                    )}

                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.68rem', gap: '0.4rem', flexWrap: 'wrap' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', flexWrap: 'wrap' }}>
                        <span
                          style={{
                            padding: '0.1rem 0.45rem',
                            borderRadius: 'var(--radius-full)',
                            background: isOpenAQ ? '#E0F2FE' : getAqiCategoryBg(station.category),
                            color: isOpenAQ ? '#0369A1' : getAqiCategoryColor(station.category),
                            fontWeight: 600,
                          }}
                        >
                          {isOpenAQ ? 'Physical Conc.' : station.category}
                        </span>
                        {(station.isStale || stalePollutantsCount > 0) && (() => {
                          const targetStatus = displayedPollutant?.isStale
                            ? displayedPollutant.dataFreshnessStatus
                            : station.dataFreshnessStatus;
                          const targetAge = displayedPollutant?.isStale
                            ? displayedPollutant.observationAgeHours
                            : station.observationAgeHours;
                          const fBadge = getFreshnessStyle(targetStatus, targetAge);
                          return (
                            <span
                              style={{
                                padding: '0.1rem 0.4rem',
                                borderRadius: '4px',
                                background: fBadge.bg,
                                color: fBadge.color,
                                border: `1px solid ${fBadge.border}`,
                                fontSize: '0.6rem',
                                fontFamily: 'var(--font-mono)',
                                fontWeight: 700,
                              }}
                            >
                              {displayedPollutant?.isStale
                                ? `${fBadge.shortLabel} ${displayedPollutant.code}`
                                : station.isStale
                                  ? fBadge.shortLabel
                                  : `${stalePollutantsCount} DELAYED/STALE`}
                            </span>
                          );
                        })()}
                        {unitWarningCount > 0 && (
                          <span
                            title="Upstream unit discrepancy flagged; suspicious CO numeric value hidden until validated"
                            style={{
                              padding: '0.1rem 0.4rem',
                              borderRadius: '4px',
                              background: '#FEF3C7',
                              color: '#92400E',
                              fontSize: '0.6rem',
                              fontFamily: 'var(--font-mono)',
                              fontWeight: 700,
                            }}
                          >
                            CO UNIT CHECK
                          </span>
                        )}
                      </div>
                      <span className="tabular-nums" style={{ color: displayedPollutant?.isStale ? '#9A3412' : 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                        {displayedPollutant
                          ? (() => {
                              const hiddenReason = getHiddenReadingReason(displayedPollutant);
                              if (hiddenReason) {
                                return displayedPollutant.code === 'CO' && displayedPollutant.unitWarning
                                  ? 'CO: Unit check (hidden)'
                                  : `${displayedPollutant.code}: Outdated/hidden`;
                              }
                              const pTier = getFreshnessStyle(displayedPollutant.dataFreshnessStatus, displayedPollutant.observationAgeHours);
                              return `${displayedPollutant.code}: ${displayedPollutant.value} ${displayedPollutant.unit}${displayedPollutant.isStale ? ` (${pTier.shortLabel.toLowerCase()})` : ''}`;
                            })()
                          : pollutantFilter !== 'all'
                            ? `${pollutantFilter}: No recent reading`
                            : Object.keys(station.pollutants).length > 0
                              ? `${Object.keys(station.pollutants).length} params`
                              : 'No recent reading'}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Bottom Selected Station Diagnostic Strip */}
          {selectedStation && (
            <div style={{ marginTop: '0.75rem', paddingTop: '0.75rem', borderTop: '1px solid var(--border-subtle)', display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  <MapPin size={13} style={{ color: 'var(--primary-green)', flexShrink: 0 }} />
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{selectedStation.name}</span>
                </div>
                <span className="tabular-nums" style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
                  {selectedStation.latitude !== null && selectedStation.longitude !== null
                    ? `${selectedStation.latitude.toFixed(2)}° N, ${selectedStation.longitude.toFixed(2)}° E`
                    : 'No GPS'}
                </span>
              </div>

              <button
                onClick={() => setModalStation(selectedStation)}
                className="btn-primary"
                style={{ width: '100%', padding: '0.45rem 0.75rem', fontSize: '0.75rem' }}
              >
                <span>Inspect Full Sensor Audit</span>
                <ExternalLink size={13} />
              </button>
            </div>
          )}
        </div>

        {/* Right Map Canvas */}
        <div className="map-explorer-map-container" style={{ height: '660px', position: 'relative' }}>
          <MonitoringMap
            selectedStationId={selectedStationId}
            onSelectStation={(st) => setSelectedStationId(st.id)}
            onInspectStation={(st) => setModalStation(st)}
            height="100%"
            stations={filteredStations}
            isLive={isLive}
          />
        </div>
      </div>

      <StationDetailModal
        station={modalStation}
        cityWeather={cityWeather}
        onClose={() => setModalStation(null)}
      />

      <style>{`
        @media (max-width: 980px) {
          .map-explorer-layout { grid-template-columns: 1fr !important; }
          .map-explorer-map-container { height: 520px !important; }
        }
      `}</style>
    </div>
  );
};
