import React, { useState, useEffect, useRef, useCallback } from 'react';
import L from 'leaflet';
import {
  fetchWardCoverage,
  formatTimestamp,
  type WardCoverageData,
} from '../services/api';
import { getAqiCategoryColor, getAqiCategoryBg } from '../data/demoData';
import { FreshnessBadge } from '../components/common/FreshnessBadge';
import { Search, Radio, MapPin, AlertCircle, RefreshCw } from 'lucide-react';

export const WardIntelligencePage: React.FC = () => {
  const [coverage, setCoverage] = useState<WardCoverageData | null>(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const mapRef = useRef<HTMLDivElement>(null);
  const leafletRef = useRef<L.Map | null>(null);

  const loadCoverage = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchWardCoverage();
      if (!res) {
        setErrorMsg('Unable to load spatial coverage data from backend.');
      }
      setCoverage(res);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load coverage.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadCoverage();
  }, [loadCoverage]);

  useEffect(() => {
    const container = mapRef.current;
    if (!container || !coverage) return;

    if (leafletRef.current) {
      leafletRef.current.remove();
      leafletRef.current = null;
    }

    const map = L.map(container, {
      center: [12.9716, 77.5946],
      zoom: 11,
      zoomControl: true,
    });
    leafletRef.current = map;

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    // Draw 3km nominal station coverage rings around measured stations
    coverage.station_coverage.forEach((st) => {
      const color = getAqiCategoryColor(st.aqi_category || 'Unavailable');
      L.circle([st.latitude, st.longitude], {
        radius: 3000,
        color,
        fillColor: color,
        fillOpacity: 0.14,
        weight: 1.5,
      })
        .bindPopup(
          `<div style="padding:8px;font-family:Inter,sans-serif;">
            <strong>${st.station_name}</strong><br/>
            <span style="font-size:11px;color:#555;">${st.zone_label}</span><br/>
            <span style="font-size:12px;font-weight:700;color:${color};">AQI: ${st.aqi ?? 'N/A'} (${st.aqi_category || 'Unavailable'})</span><br/>
            <span style="font-size:11px;">PM2.5 Sub-Index: ${st.pm25 ?? '--'} • Nearest peer: ${st.nearest_neighbor_km ?? '--'} km</span>
          </div>`
        )
        .addTo(map);

      L.circleMarker([st.latitude, st.longitude], {
        radius: 6,
        color: '#FFFFFF',
        fillColor: color,
        fillOpacity: 1,
        weight: 2,
      }).addTo(map);
    });

    // Draw dashed indicators for identified underserved coverage gaps
    coverage.coverage_gaps.forEach((gap) => {
      L.circle([gap.center_lat, gap.center_lon], {
        radius: 3500,
        color: '#d97706',
        fillColor: '#FEF3C7',
        fillOpacity: 0.2,
        dashArray: '6, 6',
        weight: 1.5,
      })
        .bindPopup(
          `<div style="padding:8px;font-family:Inter,sans-serif;">
            <strong>Coverage Gap: ${gap.zone_name}</strong><br/>
            <span style="font-size:11px;color:#92400E;">Nearest station: ${gap.nearest_station_name || 'N/A'} (${gap.nearest_station_km ?? '--'} km away)</span>
          </div>`
        )
        .addTo(map);
    });

    const t = setTimeout(() => map.invalidateSize(), 150);
    return () => {
      clearTimeout(t);
      if (leafletRef.current) {
        leafletRef.current.remove();
        leafletRef.current = null;
      }
    };
  }, [coverage]);

  const filteredStations = (coverage?.station_coverage || []).filter((s) => {
    const q = searchTerm.toLowerCase();
    return s.station_name.toLowerCase().includes(q) || s.zone_label.toLowerCase().includes(q);
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', paddingBottom: '2.5rem' }}>
      {/* Header bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
            Bengaluru Monitoring Coverage
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            Ground station spatial coverage (3 km nominal buffers), inter-station spacing, and underserved zones
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <span className="badge-simulated">STATION BUFFER COVERAGE (3 KM)</span>
          <button onClick={loadCoverage} className="btn-secondary" style={{ fontSize: '0.72rem', padding: '4px 10px' }}>
            <RefreshCw size={12} className={isLoading ? 'animate-spin' : ''} /> Refresh
          </button>
        </div>
      </div>

      {/* Station Coverage Summary Note */}
      {coverage && (
        <div
          style={{
            background: '#F0F9FF',
            border: '1px solid #BAE6FD',
            borderRadius: 'var(--radius-md)',
            padding: '0.85rem 1.1rem',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.65rem',
            color: '#075985',
            fontSize: '0.79rem',
            lineHeight: 1.45,
          }}
        >
          <AlertCircle size={17} style={{ flexShrink: 0, marginTop: '2px' }} />
          <div>
            <strong>Coverage Scope:</strong> Displays geodesic 3 km monitoring station coverage buffers and gap distances across Bengaluru&apos;s active CPCB ground network. Ward-level boundary aggregation is omitted where official ward polygons are unavailable.
          </div>
        </div>
      )}

      {errorMsg && (
        <div style={{ background: '#FEF2F2', border: '1px solid #FECACA', borderRadius: 'var(--radius-md)', padding: '0.9rem 1rem', color: '#991B1B', fontSize: '0.82rem' }}>
          {errorMsg}
        </div>
      )}

      {/* Coverage Map + Gaps */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.25rem' }}>
        <div className="card-base" style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 700, margin: 0 }}>Station 3 km Buffer & Gap Map</h3>
            <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>
              Solid = 3km station buffer • Dashed = Gap
            </span>
          </div>
          <div ref={mapRef} style={{ height: '340px', width: '100%', borderRadius: 'var(--radius-md)', overflow: 'hidden', border: '1px solid var(--border-color)' }} />
        </div>

        <div className="card-base" style={{ padding: '1.15rem', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3 style={{ fontSize: '0.95rem', fontWeight: 700, margin: 0 }}>Identified Spatial Coverage Gaps</h3>
            <span className="badge-simulated">Geodesic Haversine</span>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            {(coverage?.coverage_gaps || []).map((gap, idx) => (
              <div
                key={idx}
                style={{
                  background: 'var(--bg-card-subtle)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-sm)',
                  padding: '0.75rem',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.2rem' }}>
                  <strong style={{ fontSize: '0.84rem', color: 'var(--text-primary)' }}>{gap.zone_name}</strong>
                  <span className="tabular-nums" style={{ fontSize: '0.72rem', fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#d97706' }}>
                    {gap.nearest_station_km !== null ? `${gap.nearest_station_km} km to nearest` : 'N/A'}
                  </span>
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--text-secondary)', lineHeight: 1.4 }}>
                  {gap.note}
                  {gap.nearest_station_name && (
                    <span>
                      {' '}Nearest monitor: <strong>{gap.nearest_station_name}</strong> (AQI: {gap.nearest_station_aqi ?? 'N/A'}).
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Station Coverage Search & Grid */}
      <div className="card-base" style={{ padding: '0.85rem 1.25rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', background: '#FFFFFF', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-md)', padding: '0.4rem 0.75rem', gap: '0.5rem', width: '280px' }}>
          <Search size={14} style={{ color: 'var(--text-muted)' }} />
          <input
            type="text"
            placeholder="Filter station or Bengaluru zone..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            style={{ background: 'transparent', border: 'none', outline: 'none', color: 'var(--text-primary)', fontSize: '0.8rem', width: '100%' }}
          />
        </div>

        <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
          Active Stations: <strong>{coverage?.active_stations_count ?? 0}</strong> • Mean Nearest-Neighbor Spacing:{' '}
          <strong>{coverage?.mean_nearest_neighbor_km ?? '--'} km</strong>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1rem' }}>
        {filteredStations.map((st) => {
          const cat = st.aqi_category || 'Unavailable';
          const color = getAqiCategoryColor(cat);
          const bg = getAqiCategoryBg(cat);

          return (
            <div key={st.station_id} className="card-base" style={{ padding: '1.1rem', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem' }}>
                <div>
                  <span style={{ fontSize: '0.68rem', color: 'var(--primary-green)', fontFamily: 'var(--font-mono)', fontWeight: 700 }}>
                    {st.zone_label.toUpperCase()}
                  </span>
                  <h3 style={{ fontSize: '0.96rem', fontWeight: 700, margin: '0.15rem 0 0 0', color: 'var(--text-primary)' }}>
                    {st.station_name}
                  </h3>
                </div>
                <span style={{ fontSize: '0.7rem', fontWeight: 700, padding: '0.18rem 0.55rem', borderRadius: '9999px', background: bg, color, flexShrink: 0 }}>
                  {cat}
                </span>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem', background: 'var(--bg-card-subtle)', padding: '0.6rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
                <div>
                  <span style={{ fontSize: '0.65rem', color: 'var(--text-secondary)', display: 'block' }}>NAQI</span>
                  <strong className="tabular-nums" style={{ fontSize: '1.15rem', fontFamily: 'var(--font-mono)', color }}>
                    {st.aqi ?? 'N/A'}
                  </strong>
                </div>
                <div>
                  <span style={{ fontSize: '0.65rem', color: 'var(--text-secondary)', display: 'block' }}>PM2.5 Sub-Idx</span>
                  <strong className="tabular-nums" style={{ fontSize: '1.05rem', fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>
                    {st.pm25 ?? '--'}
                  </strong>
                </div>
                <div>
                  <span style={{ fontSize: '0.65rem', color: 'var(--text-secondary)', display: 'block' }}>Nearest Peer</span>
                  <strong className="tabular-nums" style={{ fontSize: '1.05rem', fontFamily: 'var(--font-mono)', color: 'var(--text-primary)' }}>
                    {st.nearest_neighbor_km ?? '--'} km
                  </strong>
                </div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--text-muted)', borderTop: '1px solid var(--border-subtle)', paddingTop: '0.45rem' }}>
                <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <MapPin size={11} /> {st.latitude.toFixed(3)}°, {st.longitude.toFixed(3)}°
                </span>
                <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <Radio size={11} style={{ color: 'var(--primary-green)' }} />
                  {st.last_updated ? formatTimestamp(st.last_updated) : 'No timestamp'}
                </span>
              </div>
              {!st.last_updated && (
                <FreshnessBadge status="unavailable" compact />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
