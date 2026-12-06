import React, { useState, useEffect, useRef, useCallback } from 'react';
import L from 'leaflet';
import {
  compareRoutes,
  fetchLiveStations,
  type RouteComparisonData,
} from '../services/api';
import { getAqiCategoryColor } from '../data/demoData';
import { FreshnessBadge } from '../components/common/FreshnessBadge';
import type { MonitoringStation } from '../types/dashboard';
import { Navigation, AlertCircle, RefreshCw, MapPin } from 'lucide-react';

const DEFAULT_HUBS = [
  'Silk Board',
  'BTM Layout',
  'Jayanagar',
  'Koramangala',
  'Indiranagar',
  'City Railway Station / Majestic',
  'Hebbal',
  'Peenya',
  'Kasturi Nagar',
  'Whitefield',
];

export const CleanRoutesPage: React.FC = () => {
  const [origin, setOrigin] = useState<string>('Silk Board');
  const [destination, setDestination] = useState<string>('Hebbal');
  const [comparison, setComparison] = useState<RouteComparisonData | null>(null);
  const [stations, setStations] = useState<MonitoringStation[]>([]);
  const [selectedRouteId, setSelectedRouteId] = useState<string>('direct');
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const mapRef = useRef<HTMLDivElement>(null);
  const leafletRef = useRef<L.Map | null>(null);

  const loadComparison = useCallback(async (orig: string, dest: string) => {
    if (orig === dest) {
      setErrorMsg('Please choose a different origin and destination.');
      return;
    }
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const [comp, stRes] = await Promise.all([compareRoutes(orig, dest), fetchLiveStations()]);
      if (!comp) {
        setErrorMsg('Unable to compute corridor comparison from backend.');
      }
      setComparison(comp);
      if (stRes.isLive) setStations(stRes.stations);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Route comparison failed.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadComparison(origin, destination);
  }, [origin, destination, loadComparison]);

  useEffect(() => {
    const container = mapRef.current;
    if (!container || !comparison) return;

    if (leafletRef.current) {
      leafletRef.current.remove();
      leafletRef.current = null;
    }

    const map = L.map(container, { center: [12.9716, 77.5946], zoom: 12 });
    leafletRef.current = map;

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    const allBoundsPoints: [number, number][] = [];

    comparison.routes.forEach((route) => {
      const isSelected = route.id === selectedRouteId;
      const color = route.id === 'alternate' ? '#238636' : '#ea580c';
      L.polyline(route.waypoints, {
        color,
        weight: isSelected ? 5 : 3,
        opacity: isSelected ? 0.9 : 0.45,
        dashArray: route.id === 'alternate' ? undefined : '8, 6',
      })
        .bindPopup(`<strong>${route.label}</strong><br/>Approx. ${route.approximate_distance_km} km • ~${route.estimated_duration_minutes} min`)
        .addTo(map);

      route.waypoints.forEach((pt) => allBoundsPoints.push(pt));
    });

    // Plot active CPCB monitoring stations on map (matches corridor calculation source)
    stations
      .filter((st) => st.source !== 'OpenAQ')
      .forEach((st) => {
      if (st.latitude === null || st.longitude === null) return;
      const color = getAqiCategoryColor(st.category);
      L.circleMarker([st.latitude, st.longitude], {
        radius: 7,
        color: '#FFFFFF',
        fillColor: color,
        fillOpacity: 0.95,
        weight: 2,
      })
        .bindPopup(
          `<div style="padding:6px;font-family:Inter,sans-serif;">
            <strong>${st.name}</strong><br/>
            <span style="color:${color};font-weight:700;">AQI: ${st.currentAqi ?? 'N/A'} (${st.category})</span>
          </div>`
        )
        .addTo(map);
    });

    if (allBoundsPoints.length >= 2) {
      map.fitBounds(L.latLngBounds(allBoundsPoints), { padding: [45, 45] });
    }

    const t = setTimeout(() => map.invalidateSize(), 150);
    return () => {
      clearTimeout(t);
      if (leafletRef.current) {
        leafletRef.current.remove();
        leafletRef.current = null;
      }
    };
  }, [comparison, selectedRouteId, stations]);

  const hubs = comparison?.available_hubs || DEFAULT_HUBS;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', paddingBottom: '2.5rem' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
            Indicative Corridor Comparison
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            Indicative comparison of Bengaluru hubs using CPCB monitoring stations within 4.5 km (not turn-by-turn exposure routing)
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          {comparison && (
            <FreshnessBadge status={comparison.data_freshness_status} showThresholdNote compact />
          )}
          <span className="badge-simulated">INDICATIVE CORRIDOR COMPARISON</span>
        </div>
      </div>

      {/* Origin / Destination Selector */}
      <div className="card-base" style={{ padding: '1rem 1.25rem', display: 'flex', alignItems: 'flex-end', gap: '1rem', flexWrap: 'wrap' }}>
        <div style={{ flex: '1 1 200px' }}>
          <label style={{ fontSize: '0.72rem', fontWeight: 600, color: 'var(--text-secondary)', display: 'block', marginBottom: '0.3rem' }}>
            Origin Hub
          </label>
          <select
            value={origin}
            onChange={(e) => setOrigin(e.target.value)}
            style={{ width: '100%', padding: '0.45rem 0.6rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', background: '#FFFFFF', fontSize: '0.82rem' }}
          >
            {hubs.map((h) => (
              <option key={h} value={h} disabled={h === destination}>
                {h}
              </option>
            ))}
          </select>
        </div>

        <div style={{ flex: '1 1 200px' }}>
          <label style={{ fontSize: '0.72rem', fontWeight: 600, color: 'var(--text-secondary)', display: 'block', marginBottom: '0.3rem' }}>
            Destination Hub
          </label>
          <select
            value={destination}
            onChange={(e) => setDestination(e.target.value)}
            style={{ width: '100%', padding: '0.45rem 0.6rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)', background: '#FFFFFF', fontSize: '0.82rem' }}
          >
            {hubs.map((h) => (
              <option key={h} value={h} disabled={h === origin}>
                {h}
              </option>
            ))}
          </select>
        </div>

        <button
          onClick={() => loadComparison(origin, destination)}
          disabled={isLoading}
          className="btn-primary"
          style={{ fontSize: '0.8rem', padding: '0.5rem 1rem' }}
        >
          <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} /> Compare Corridors
        </button>
      </div>

      {/* Methodology & Limitation Notice */}
      {comparison && (
        <div
          style={{
            background: '#FFFBEB',
            border: '1px solid #FDE68A',
            borderRadius: 'var(--radius-md)',
            padding: '0.85rem 1.1rem',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.6rem',
            color: '#92400E',
            fontSize: '0.78rem',
            lineHeight: 1.45,
          }}
        >
          <AlertCircle size={17} style={{ flexShrink: 0, marginTop: '2px' }} />
          <div>
            <strong>Methodology & Data Limitations:</strong> {comparison.methodology_note} ({comparison.routing_provider})
          </div>
        </div>
      )}

      {errorMsg && (
        <div style={{ background: '#FEF2F2', border: '1px solid #FECACA', borderRadius: 'var(--radius-md)', padding: '0.85rem 1rem', color: '#991B1B', fontSize: '0.82rem' }}>
          {errorMsg}
        </div>
      )}

      {/* Map + Route Cards (hidden when underlying ground telemetry is outdated or unavailable) */}
      {comparison && (comparison.data_freshness_status === 'outdated' || comparison.data_freshness_status === 'unavailable') ? (
        <div className="card-base" style={{ padding: '1.35rem', background: '#FEF2F2', border: '1px solid #FECACA', color: '#991B1B' }}>
          <strong style={{ display: 'block', marginBottom: '0.35rem', fontSize: '0.92rem' }}>
            Corridor Comparison Hidden ({comparison.data_freshness_status.toUpperCase()})
          </strong>
          <span style={{ fontSize: '0.82rem', lineHeight: 1.5 }}>
            Station telemetry required for corridor comparison is missing or outdated (&gt;72h). Refresh ground data before comparing corridors.
          </span>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '1.25rem' }}>
          <div className="card-base" style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ fontSize: '0.95rem', fontWeight: 700, margin: 0, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <Navigation size={15} style={{ color: 'var(--primary-green)' }} /> Corridor Map Overlay
              </h3>
              <span style={{ fontSize: '0.7rem', color: 'var(--text-secondary)' }}>
                Orange Dashed = Direct • Green Solid = Alternate
              </span>
            </div>
            <div ref={mapRef} style={{ height: '360px', width: '100%', borderRadius: 'var(--radius-md)', overflow: 'hidden', border: '1px solid var(--border-color)' }} />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {(comparison?.routes || []).map((route) => {
              const isSelected = selectedRouteId === route.id;
              const isAlt = route.id === 'alternate';
              const hasValidCoverage = route.mean_nearby_aqi !== null && route.nearby_stations.length > 0;

              return (
                <div
                  key={route.id}
                  onClick={() => setSelectedRouteId(route.id)}
                  className="card-base"
                  style={{
                    cursor: 'pointer',
                    border: isSelected ? `2px solid ${isAlt ? 'var(--primary-green)' : '#ea580c'}` : '1px solid var(--border-card)',
                    background: isSelected ? (isAlt ? 'var(--pale-green)' : '#FFF7ED') : '#FFFFFF',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.6rem' }}>
                    <div>
                      <h3 style={{ fontSize: '0.98rem', fontWeight: 700, margin: 0 }}>{route.label}</h3>
                      <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
                        {route.waypoint_names.join(' → ')}
                      </span>
                    </div>
                    <span className="badge-simulated">{route.coverage_status}</span>
                  </div>

                  {!hasValidCoverage ? (
                    <div style={{ padding: '0.65rem 0.75rem', background: '#FFFBEB', border: '1px solid #FDE68A', borderRadius: 'var(--radius-sm)', fontSize: '0.78rem', color: '#92400E' }}>
                      Comparison unavailable for this corridor: no recent regulatory CPCB stations within 4.5 km.
                    </div>
                  ) : (
                    <>
                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem', marginBottom: '0.75rem' }}>
                        <div style={{ background: '#FFFFFF', border: '1px solid var(--border-color)', padding: '0.45rem', borderRadius: '4px', textAlign: 'center' }}>
                          <span style={{ fontSize: '0.64rem', color: 'var(--text-secondary)', display: 'block' }}>Approx. Dist</span>
                          <strong className="tabular-nums" style={{ fontSize: '0.88rem', fontFamily: 'var(--font-mono)' }}>{route.approximate_distance_km} km</strong>
                        </div>
                        <div style={{ background: '#FFFFFF', border: '1px solid var(--border-color)', padding: '0.45rem', borderRadius: '4px', textAlign: 'center' }}>
                          <span style={{ fontSize: '0.64rem', color: 'var(--text-secondary)', display: 'block' }}>Est. Time</span>
                          <strong className="tabular-nums" style={{ fontSize: '0.88rem', fontFamily: 'var(--font-mono)' }}>~{route.estimated_duration_minutes} min</strong>
                        </div>
                        <div style={{ background: '#FFFFFF', border: '1px solid var(--border-color)', padding: '0.45rem', borderRadius: '4px', textAlign: 'center' }}>
                          <span style={{ fontSize: '0.64rem', color: 'var(--text-secondary)', display: 'block' }}>Nearby AQI</span>
                          <strong className="tabular-nums" style={{ fontSize: '0.88rem', fontFamily: 'var(--font-mono)' }}>{route.mean_nearby_aqi}</strong>
                        </div>
                        <div style={{ background: '#FFFFFF', border: '1px solid var(--border-color)', padding: '0.45rem', borderRadius: '4px', textAlign: 'center' }}>
                          <span style={{ fontSize: '0.64rem', color: 'var(--text-secondary)', display: 'block' }}>Nearby PM2.5</span>
                          <strong className="tabular-nums" style={{ fontSize: '0.88rem', fontFamily: 'var(--font-mono)' }}>{route.mean_nearby_pm25 ?? 'Unavailable'}</strong>
                        </div>
                      </div>

                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                        <span style={{ fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-secondary)' }}>
                          Measured CPCB Stations Within 4.5 km:
                        </span>
                        {route.nearby_stations.slice(0, 4).map((ns, idx) => (
                          <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.74rem', background: '#FFFFFF', padding: '0.3rem 0.55rem', borderRadius: '4px', border: '1px solid var(--border-subtle)' }}>
                            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                              <MapPin size={11} style={{ color: 'var(--primary-green)' }} /> {ns.station_name} ({ns.distance_to_route_km} km)
                            </span>
                            <strong className="tabular-nums" style={{ fontFamily: 'var(--font-mono)', color: getAqiCategoryColor(ns.aqi_category || 'Unavailable') }}>
                              AQI {ns.aqi ?? 'N/A'}
                            </strong>
                          </div>
                        ))}
                      </div>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
