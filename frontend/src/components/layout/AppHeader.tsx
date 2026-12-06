import { useState, useRef, useEffect } from 'react';
import {
  Menu,
  Search,
  MapPin,
  Clock,
  Info,
  X
} from 'lucide-react';
import { getAqiCategoryColor } from '../../data/demoData';
import { formatTimestamp, type OverviewSummaryData } from '../../services/api';
import { getFreshnessStyle } from '../../utils/freshness';
import type { MonitoringStation } from '../../types/dashboard';
import type { NavItemKey } from './AppSidebar';

interface AppHeaderProps {
  activeNav: NavItemKey;
  onOpenMobileSidebar: () => void;
  onSelectStation?: (stationId: string) => void;
  stations: MonitoringStation[];
  summary: OverviewSummaryData | null;
  isBackendReachable: boolean;
}

const PAGE_TITLES: Record<NavItemKey, { title: string; subtitle: string }> = {
  overview: {
    title: 'Citywide Environmental Overview',
    subtitle: 'Live CPCB ground monitoring, derived NAQI summary, and Bengaluru dispersion context'
  },
  map: {
    title: 'Interactive Air Quality Map',
    subtitle: 'Spatial sensor telemetry, station coordinates, and pollutant-level filtering'
  },
  wards: {
    title: 'Bengaluru Monitoring Coverage',
    subtitle: 'Ground station spatial coverage across Bengaluru zones and monitoring gap assessment'
  },
  forecasts: {
    title: 'Multi-Day Air Quality Forecasts',
    subtitle: 'Open-Meteo / CAMS regional modelled projections (up to 5 days) with weather context'
  },
  why: {
    title: 'Why Is the Air Bad?',
    subtitle: 'Rule-based atmospheric dispersion analysis: ventilation coefficient, PM ratios, and meteorology'
  },
  health: {
    title: 'Public Health Advisories & Guidance',
    subtitle: 'Dynamic CPCB NAQI health guidance calibrated to observed concentrations and data freshness'
  },
  routes: {
    title: 'Clean Commute Corridor Comparison',
    subtitle: 'Comparing Bengaluru transit corridors using nearby active CPCB monitoring stations'
  },
  reports: {
    title: 'Citizen Pollution Incident Reports',
    subtitle: 'Community-submitted incident reports persisted in PostgreSQL/PostGIS'
  }
};

export const AppHeader: React.FC<AppHeaderProps> = ({
  activeNav,
  onOpenMobileSidebar,
  onSelectStation,
  stations,
  summary,
  isBackendReachable
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [isSearchFocused, setIsSearchFocused] = useState(false);
  const [showProvenanceModal, setShowProvenanceModal] = useState(false);
  const searchContainerRef = useRef<HTMLDivElement>(null);

  const q = searchQuery.trim().toLowerCase();
  const searchResults =
    q.length > 0
      ? stations
          .filter(
            (s) =>
              s.name.toLowerCase().includes(q) ||
              s.area.toLowerCase().includes(q) ||
              s.source.toLowerCase().includes(q)
          )
          .slice(0, 8)
      : [];

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (searchContainerRef.current && !searchContainerRef.current.contains(event.target as Node)) {
        setIsSearchFocused(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const pageInfo = PAGE_TITLES[activeNav] || {
    title: 'SAANS Air Intelligence',
    subtitle: 'Hyperlocal environmental monitoring for Bengaluru'
  };

  const freshness = summary?.data_freshness_status || (isBackendReachable ? 'unavailable' : 'offline');
  const formattedUpdated = summary?.latest_observation_time
    ? formatTimestamp(summary.latest_observation_time)
    : isBackendReachable
      ? 'No observations'
      : 'Backend offline';

  const statusBadgeConfig = (() => {
    if (!isBackendReachable) {
      return { bg: '#FEE2E2', color: '#991B1B', border: '#FECACA', dot: '#DC2626', text: 'API OFFLINE' };
    }
    const fStyle = getFreshnessStyle(freshness, summary?.observation_age_hours);
    return {
      bg: fStyle.bg,
      color: fStyle.color,
      border: fStyle.border,
      dot: fStyle.dot,
      text: fStyle.label.toUpperCase(),
    };
  })();

  return (
    <>
      <header
        role="banner"
        style={{
          height: '68px',
          background: 'transparent',
          padding: '0.75rem 1.5rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          position: 'sticky',
          top: 0,
          zIndex: 30
        }}
      >
        {/* Left: Mobile Toggle & Page Title */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', minWidth: 0 }}>
          <button
            onClick={onOpenMobileSidebar}
            aria-label="Open mobile navigation menu"
            className="mobile-header-menu-btn"
            style={{
              display: 'none',
              background: '#FFFFFF',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-sm)',
              color: 'var(--text-primary)',
              padding: '6px',
              cursor: 'pointer',
              boxShadow: 'var(--shadow-sm)'
            }}
          >
            <Menu size={20} />
          </button>

          <div style={{ display: 'flex', flexDirection: 'column', minWidth: 0 }}>
            <h1
              style={{
                fontSize: '1.18rem',
                fontWeight: 700,
                color: 'var(--text-primary)',
                margin: 0,
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis'
              }}
            >
              {pageInfo.title}
            </h1>
            <span
              className="header-subtitle-text"
              style={{
                fontSize: '0.75rem',
                color: 'var(--text-secondary)',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis'
              }}
            >
              {pageInfo.subtitle}
            </span>
          </div>
        </div>

        {/* Center: Live Station Search Input */}
        <div
          ref={searchContainerRef}
          style={{
            position: 'relative',
            width: '280px',
            maxWidth: '100%'
          }}
          className="header-search-container"
        >
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              background: '#FFFFFF',
              border: `1px solid ${isSearchFocused ? 'var(--primary-green)' : 'var(--border-color)'}`,
              borderRadius: 'var(--radius-md)',
              padding: '0.45rem 0.75rem',
              gap: '0.5rem',
              boxShadow: 'var(--shadow-sm)',
              transition: 'border-color var(--transition-fast)'
            }}
          >
            <Search size={15} style={{ color: isSearchFocused ? 'var(--primary-green)' : 'var(--text-muted)' }} />
            <input
              type="text"
              placeholder="Search live stations..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onFocus={() => setIsSearchFocused(true)}
              aria-label="Search monitoring stations"
              style={{
                background: 'transparent',
                border: 'none',
                outline: 'none',
                color: 'var(--text-primary)',
                fontSize: '0.82rem',
                width: '100%',
                fontFamily: 'var(--font-sans)'
              }}
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                aria-label="Clear search query"
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: 'var(--text-muted)',
                  cursor: 'pointer',
                  padding: '2px'
                }}
              >
                <X size={14} />
              </button>
            )}
          </div>

          {isSearchFocused && searchResults.length > 0 && (
            <div
              style={{
                position: 'absolute',
                top: 'calc(100% + 6px)',
                left: 0,
                right: 0,
                background: '#FFFFFF',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-md)',
                boxShadow: 'var(--shadow-floating)',
                zIndex: 50,
                overflow: 'hidden',
                maxHeight: '320px',
                overflowY: 'auto'
              }}
            >
              <div
                style={{
                  padding: '0.45rem 0.75rem',
                  background: 'var(--bg-card-subtle)',
                  borderBottom: '1px solid var(--border-subtle)',
                  fontSize: '0.68rem',
                  color: 'var(--text-muted)',
                  fontWeight: 600,
                  textTransform: 'uppercase'
                }}
              >
                Matched CPCB Stations ({searchResults.length})
              </div>

              {searchResults.map((st) => (
                <div
                  key={st.id}
                  onClick={() => {
                    if (onSelectStation) {
                      onSelectStation(st.id);
                    }
                    setIsSearchFocused(false);
                    setSearchQuery('');
                  }}
                  style={{
                    padding: '0.6rem 0.75rem',
                    borderBottom: '1px solid var(--border-subtle)',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between'
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.background = 'var(--bg-card-subtle)';
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.background = 'transparent';
                  }}
                >
                  <div>
                    <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-primary)' }}>
                      {st.name}
                    </div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
                      {st.source} • {st.area}
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <span
                      style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.76rem',
                        fontWeight: 700,
                        color: getAqiCategoryColor(st.category)
                      }}
                    >
                      {st.currentAqi !== null ? `AQI ${st.currentAqi}` : 'N/A'}
                    </span>
                    <span
                      style={{
                        width: '8px',
                        height: '8px',
                        borderRadius: '50%',
                        background: getAqiCategoryColor(st.category)
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right side: Bengaluru badge, Dynamic Freshness & Timestamp */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexShrink: 0 }}>
          <div
            className="header-location-badge"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              padding: '0.35rem 0.65rem',
              borderRadius: 'var(--radius-sm)',
              background: '#FFFFFF',
              border: '1px solid var(--border-color)',
              fontSize: '0.75rem',
              color: 'var(--text-secondary)',
              boxShadow: 'var(--shadow-sm)'
            }}
          >
            <MapPin size={13} style={{ color: 'var(--primary-green)' }} />
            <span>
              <strong style={{ color: 'var(--text-primary)' }}>Bengaluru</strong>, KA
            </span>
          </div>

          <div
            className="header-timestamp"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              fontSize: '0.73rem',
              color: 'var(--text-muted)'
            }}
          >
            <Clock size={13} />
            <span>
              Obs: <strong style={{ color: 'var(--text-secondary)' }}>{formattedUpdated}</strong>
            </span>
          </div>

          <button
            onClick={() => setShowProvenanceModal(true)}
            aria-label="View data provenance and freshness details"
            style={{
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.35rem',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.68rem',
              fontWeight: 700,
              letterSpacing: '0.03em',
              padding: '0.25rem 0.65rem',
              borderRadius: 'var(--radius-full)',
              background: statusBadgeConfig.bg,
              color: statusBadgeConfig.color,
              border: `1px solid ${statusBadgeConfig.border}`
            }}
          >
            <span
              style={{
                width: '6px',
                height: '6px',
                borderRadius: '50%',
                background: statusBadgeConfig.dot
              }}
            />
            <span>{statusBadgeConfig.text}</span>
            <Info size={12} />
          </button>
        </div>
      </header>

      {/* Data Provenance Modal */}
      {showProvenanceModal && (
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
        >
          <div
            className="modal-animate-enter"
            style={{
              background: '#FFFFFF',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-lg)',
              maxWidth: '540px',
              width: '100%',
              padding: '1.5rem',
              boxShadow: 'var(--shadow-modal)'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span className="badge-simulated">DATA PROVENANCE & SCIENTIFIC AUDIT</span>
              </div>
              <button
                onClick={() => setShowProvenanceModal(false)}
                aria-label="Close dialog"
                style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', padding: '4px' }}
              >
                <X size={18} />
              </button>
            </div>

            <h3 style={{ fontSize: '1.08rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.5rem' }}>
              SAANS Live Data Sources & Classification
            </h3>
            <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: '1rem', lineHeight: 1.5 }}>
              SAANS strictly separates ground sensor telemetry, atmospheric model forecasts, derived calculations, and citizen submissions.
            </p>

            <div
              style={{
                background: 'var(--bg-card-subtle)',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-md)',
                padding: '0.9rem',
                fontSize: '0.78rem',
                color: 'var(--text-secondary)',
                marginBottom: '1.25rem',
                display: 'flex',
                flexDirection: 'column',
                gap: '0.45rem'
              }}
            >
              <div>
                <strong style={{ color: 'var(--text-primary)' }}>CPCB Ground Telemetry (Sub-Index Scale):</strong> CPCB / data.gov.in resource <code>3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69</code> ({summary?.active_stations_count ?? stations.filter((s) => s.source !== 'OpenAQ').length} active stations, freshness: <strong>{freshness.toUpperCase()}</strong>) publishes pre-computed <strong>0–500 pollutant AQI sub-indices</strong> (<code>cpcb_subindex</code>), not physical µg/m³ or mg/m³ concentrations.
              </div>
              <div>
                <strong style={{ color: 'var(--text-primary)' }}>OpenAQ v3 Supplementary Monitors (Physical Concentrations):</strong> Partner and community feeds via OpenAQ API v3 ({summary?.supplementary_openaq_stations_count ?? stations.filter((s) => s.source === 'OpenAQ').length} feeds: {stations.filter((s) => s.source === 'OpenAQ' && s.openaqStationType === 'reference_mirror').length} CPCB/KSPCB reference mirrors [{stations.filter((s) => Boolean(s.mirrorsStationId)).length} co-located with primary CPCB] + {stations.filter((s) => s.source === 'OpenAQ' && s.openaqStationType === 'community_monitor').length} independent AirGradient community monitors) preserve original physical concentration units (<code>µg/m³</code>, <code>ppb</code>, <code>openaq_concentration</code>) without unit conversion and are excluded from CPCB citywide AQI calculations.
              </div>
              <div>
                <strong style={{ color: 'var(--text-primary)' }}>Modelled Forecasts & Weather (Physical Concentrations):</strong> Open-Meteo / CAMS regional outputs (<code>modelled_concentration</code> in µg/m³ / mg/m³). Modelled NAQI is derived only where complete rolling 24h/8h CPCB windows exist; no XGBoost bias correction is active yet.
              </div>
              <div>
                <strong style={{ color: 'var(--text-primary)' }}>Derived Calculations:</strong> Station &amp; citywide AQI aggregated directly from CPCB sub-indices (max operator, &ge;3 pollutants incl. PM2.5/PM10), derived PM2.5/PM10 ratios (breakpoint-inverted), and ventilation coefficient.
              </div>
              <div>
                <strong style={{ color: 'var(--text-primary)' }}>Spatial Coverage:</strong> Nearest-station geodesic coverage (official 198-ward BBMP polygons and Kriging are not included in this build).
              </div>
              <div>
                <strong style={{ color: 'var(--text-primary)' }}>Freshness Thresholds (SAANS display thresholds):</strong> Fresh (0–3h), Delayed (&gt;3–24h), Stale (&gt;24–72h), Outdated (&gt;72h). Outdated (&gt;72h), unknown-unit, and flagged CO anomalies are hidden from current numeric summaries.
              </div>
              <div>
                <strong style={{ color: 'var(--text-primary)' }}>User-Submitted:</strong> Citizen pollution reports persisted in PostGIS (unverified until reviewed).
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <button onClick={() => setShowProvenanceModal(false)} className="btn-primary">
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      <style>{`
        @media (max-width: 1024px) {
          .mobile-header-menu-btn { display: block !important; }
          .header-subtitle-text { display: none !important; }
          .header-location-badge { display: none !important; }
          .header-timestamp { display: none !important; }
          .header-search-container { width: 180px !important; }
        }
        @media (max-width: 640px) {
          .header-search-container { display: none !important; }
        }
      `}</style>
    </>
  );
};
