import React, { useState, useEffect, useRef, useCallback } from 'react';
import L from 'leaflet';
import {
  fetchCitizenReports,
  submitCitizenReport,
  formatTimestamp,
  type ApiCitizenReport,
} from '../services/api';
import { Plus, CheckCircle2, Clock, MapPin, Send, Flame, Truck, Hammer, Building, AlertCircle, RefreshCw, X } from 'lucide-react';

interface CitizenReportsPageProps {
  onReportsUpdated?: () => void;
}

const CATEGORIES = [
  'Garbage Burning',
  'Construction Dust',
  'Heavy Vehicle Smoke',
  'Industrial Fugitive',
  'Other',
] as const;

const PRESET_LOCATIONS: Array<{ label: string; lat: number; lon: number }> = [
  { label: 'MG Road / Central Bengaluru', lat: 12.9716, lon: 77.5946 },
  { label: 'Silk Board Junction', lat: 12.9173, lon: 77.6228 },
  { label: 'Koramangala 4th Block', lat: 12.9352, lon: 77.6245 },
  { label: 'Indiranagar 100ft Road', lat: 12.9784, lon: 77.6408 },
  { label: 'Whitefield / ITPL', lat: 12.9698, lon: 77.7499 },
  { label: 'Hebbal Flyover', lat: 13.0292, lon: 77.5859 },
  { label: 'Peenya Industrial Area', lat: 13.0270, lon: 77.4941 },
  { label: 'Jayanagar 4th Block', lat: 12.9250, lon: 77.5938 },
];

export const CitizenReportsPage: React.FC<CitizenReportsPageProps> = ({ onReportsUpdated }) => {
  const [reports, setReports] = useState<ApiCitizenReport[]>([]);
  const [verificationNote, setVerificationNote] = useState<string>('');
  const [filterCategory, setFilterCategory] = useState<string>('all');
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [showSubmitModal, setShowSubmitModal] = useState(false);
  const [category, setCategory] = useState<string>('Garbage Burning');
  const [locationLabel, setLocationLabel] = useState<string>('Silk Board Junction');
  const [latitude, setLatitude] = useState<number>(12.9173);
  const [longitude, setLongitude] = useState<number>(77.6228);
  const [description, setDescription] = useState('');
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [successToast, setSuccessToast] = useState<string | null>(null);

  const mapRef = useRef<HTMLDivElement>(null);
  const leafletRef = useRef<L.Map | null>(null);

  const loadReports = useCallback(async (cat?: string) => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchCitizenReports(cat);
      if (!res) {
        setErrorMsg('Unable to load citizen reports from database.');
      } else {
        setReports(res.reports);
        setVerificationNote(res.verification_note);
      }
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to fetch reports.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadReports(filterCategory);
  }, [filterCategory, loadReports]);

  useEffect(() => {
    const container = mapRef.current;
    if (!container) return;

    if (leafletRef.current) {
      leafletRef.current.remove();
      leafletRef.current = null;
    }

    const map = L.map(container, { center: [12.9716, 77.5946], zoom: 11 });
    leafletRef.current = map;

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    // Click on map to pre-fill coordinates and open submit modal if desired
    map.on('click', (e: L.LeafletMouseEvent) => {
      setLatitude(Number(e.latlng.lat.toFixed(5)));
      setLongitude(Number(e.latlng.lng.toFixed(5)));
      setLocationLabel(`Map Pin (${e.latlng.lat.toFixed(4)}°N, ${e.latlng.lng.toFixed(4)}°E)`);
    });

    reports.forEach((rep) => {
      if (rep.latitude === null || rep.longitude === null) return;
      L.circleMarker([rep.latitude, rep.longitude], {
        radius: 8,
        color: '#FFFFFF',
        fillColor: '#d97706',
        fillOpacity: 0.9,
        weight: 2,
      })
        .bindPopup(
          `<div style="padding:8px;font-family:Inter,sans-serif;max-width:220px;">
            <strong style="font-size:12px;">${rep.category}</strong><br/>
            <span style="font-size:11px;color:#555;">${rep.description}</span><br/>
            <span style="font-size:10px;color:#92400E;">Status: ${rep.status} (Unverified)</span>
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
  }, [reports]);

  const handlePresetChange = (label: string) => {
    setLocationLabel(label);
    const found = PRESET_LOCATIONS.find((p) => p.label === label);
    if (found) {
      setLatitude(found.lat);
      setLongitude(found.lon);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (description.trim().length < 5) {
      setSubmitError('Please enter at least 5 characters describing the incident.');
      return;
    }

    setIsSubmitting(true);
    setSubmitError(null);

    const res = await submitCitizenReport({
      category,
      description: description.trim(),
      latitude,
      longitude,
      location_label: locationLabel,
    });

    setIsSubmitting(false);

    if (res.error) {
      setSubmitError(res.error);
      return;
    }

    if (res.report) {
      setShowSubmitModal(false);
      setDescription('');
      setSuccessToast(`Report #${res.report.id} persisted to PostGIS (status: ${res.report.status}).`);
      setTimeout(() => setSuccessToast(null), 5000);
      await loadReports(filterCategory);
      if (onReportsUpdated) onReportsUpdated();
    }
  };

  const getCategoryIcon = (cat: string) => {
    switch (cat) {
      case 'Garbage Burning':
        return Flame;
      case 'Heavy Vehicle Smoke':
        return Truck;
      case 'Construction Dust':
        return Hammer;
      default:
        return Building;
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', paddingBottom: '2.5rem' }}>
      {/* Header Bar */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 700, margin: 0, color: 'var(--text-primary)' }}>
            Citizen Pollution Incident Reports
          </h2>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            User-submitted environmental observations stored in PostgreSQL/PostGIS (unverified; no moderation or photo upload active)
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <button onClick={() => loadReports(filterCategory)} className="btn-secondary" style={{ fontSize: '0.75rem' }}>
            <RefreshCw size={13} className={isLoading ? 'animate-spin' : ''} /> Refresh
          </button>
          <button onClick={() => setShowSubmitModal(true)} className="btn-primary">
            <Plus size={16} />
            <span>Submit Incident Report</span>
          </button>
        </div>
      </div>

      {/* Verification / Provenance Notice */}
      <div
        style={{
          background: 'var(--bg-card-subtle)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius-md)',
          padding: '0.8rem 1rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.6rem',
          fontSize: '0.78rem',
          color: 'var(--text-secondary)',
        }}
      >
        <AlertCircle size={16} style={{ color: 'var(--primary-green)', flexShrink: 0 }} />
        <span>
          {verificationNote ||
            "Reports are user-submitted observations stored in PostGIS with status 'pending'. They are not officially verified until reviewed."}
        </span>
      </div>

      {successToast && (
        <div
          style={{
            background: '#DCFCE7',
            border: '1px solid #BBF7D0',
            borderRadius: 'var(--radius-md)',
            padding: '0.75rem 1rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.65rem',
            color: '#15803D',
            fontSize: '0.82rem',
          }}
        >
          <CheckCircle2 size={18} />
          <span>{successToast}</span>
        </div>
      )}

      {errorMsg && (
        <div style={{ background: '#FEF2F2', border: '1px solid #FECACA', borderRadius: 'var(--radius-md)', padding: '0.85rem 1rem', color: '#991B1B', fontSize: '0.82rem' }}>
          {errorMsg}
        </div>
      )}

      {/* Map of Submitted Reports */}
      <div className="card-base" style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
          <h3 style={{ fontSize: '0.95rem', fontWeight: 700, margin: 0 }}>
            Incident Locations Map ({reports.length} Persisted)
          </h3>
          <span style={{ fontSize: '0.72rem', color: 'var(--text-secondary)' }}>
            Tip: Click anywhere on the map to capture coordinates ({latitude.toFixed(4)}° N, {longitude.toFixed(4)}° E) before clicking Submit
          </span>
        </div>
        <div ref={mapRef} style={{ height: '300px', width: '100%', borderRadius: 'var(--radius-md)', overflow: 'hidden', border: '1px solid var(--border-color)' }} />
      </div>

      {/* Filter & Feed */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
          <span style={{ fontSize: '0.88rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            Persisted Incident Log ({reports.length})
          </span>

          <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap' }}>
            {(['all', ...CATEGORIES] as const).map((cat) => (
              <button
                key={cat}
                onClick={() => setFilterCategory(cat)}
                style={{
                  background: filterCategory === cat ? 'var(--primary-green)' : '#FFFFFF',
                  color: filterCategory === cat ? '#FFFFFF' : 'var(--text-secondary)',
                  border: `1px solid ${filterCategory === cat ? 'var(--primary-green)' : 'var(--border-color)'}`,
                  borderRadius: 'var(--radius-sm)',
                  padding: '3px 9px',
                  fontSize: '0.72rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                {cat === 'all' ? 'All Categories' : cat}
              </button>
            ))}
          </div>
        </div>

        {isLoading ? (
          <div className="card-base" style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>
            Loading persisted citizen reports...
          </div>
        ) : reports.length === 0 ? (
          <div className="card-base" style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
            <strong style={{ display: 'block', color: 'var(--text-primary)', marginBottom: '0.3rem' }}>
              No incident reports persisted yet
            </strong>
            <span style={{ fontSize: '0.8rem' }}>
              Click "Submit Incident Report" above to log the first real observation into PostgreSQL/PostGIS.
            </span>
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(330px, 1fr))', gap: '1rem' }}>
            {reports.map((rep) => {
              const Icon = getCategoryIcon(rep.category);
              return (
                <div
                  key={rep.id}
                  className="card-base"
                  style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', padding: '1.15rem' }}
                >
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.65rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <div
                          style={{
                            width: '32px',
                            height: '32px',
                            borderRadius: '6px',
                            background: 'var(--bg-card-subtle)',
                            border: '1px solid var(--border-color)',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            color: 'var(--primary-green)',
                          }}
                        >
                          <Icon size={16} />
                        </div>
                        <div>
                          <span style={{ fontSize: '0.86rem', fontWeight: 700, color: 'var(--text-primary)', display: 'block' }}>
                            {rep.category}
                          </span>
                          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Report #{rep.id} • User-Submitted</span>
                        </div>
                      </div>

                      <span
                        style={{
                          fontSize: '0.66rem',
                          fontFamily: 'var(--font-mono)',
                          fontWeight: 700,
                          padding: '0.15rem 0.5rem',
                          borderRadius: 'var(--radius-full)',
                          background: '#FEF3C7',
                          color: '#92400E',
                          border: '1px solid #FDE68A',
                          textTransform: 'uppercase',
                        }}
                      >
                        {rep.status} (Unverified)
                      </span>
                    </div>

                    <p style={{ fontSize: '0.82rem', color: 'var(--text-primary)', lineHeight: 1.45, marginBottom: '0.75rem' }}>
                      {rep.description}
                    </p>
                  </div>

                  <div
                    style={{
                      borderTop: '1px solid var(--border-subtle)',
                      paddingTop: '0.5rem',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      fontSize: '0.7rem',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                      <Clock size={12} /> {formatTimestamp(rep.report_timestamp)}
                    </span>
                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontFamily: 'var(--font-mono)' }}>
                      <MapPin size={12} />
                      {rep.latitude !== null && rep.longitude !== null
                        ? `${rep.latitude.toFixed(4)}°, ${rep.longitude.toFixed(4)}°`
                        : 'No coords'}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Submit Report Modal */}
      {showSubmitModal && (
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
            padding: '1rem',
          }}
        >
          <div className="card-base modal-animate-enter" style={{ maxWidth: '520px', width: '100%', padding: '1.5rem', background: '#FFFFFF', boxShadow: 'var(--shadow-modal)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.25rem' }}>
              <h3 style={{ fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
                Submit Pollution Incident Report
              </h3>
              <button
                onClick={() => setShowSubmitModal(false)}
                aria-label="Close modal"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}
              >
                <X size={18} />
              </button>
            </div>
            <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginBottom: '1rem' }}>
              Saves a real geospatial incident record to the PostgreSQL/PostGIS database (`status = pending`).
            </p>

            {submitError && (
              <div style={{ background: '#FEF2F2', border: '1px solid #FECACA', borderRadius: 'var(--radius-sm)', padding: '0.5rem 0.75rem', fontSize: '0.75rem', color: '#991B1B', marginBottom: '0.75rem' }}>
                {submitError}
              </div>
            )}

            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.3rem', fontWeight: 600 }}>
                  Incident Category
                </label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  style={{ width: '100%', background: '#FFFFFF', color: 'var(--text-primary)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.5rem', fontSize: '0.82rem' }}
                >
                  {CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.3rem', fontWeight: 600 }}>
                  Bengaluru Area Preset
                </label>
                <select
                  value={PRESET_LOCATIONS.some((p) => p.label === locationLabel) ? locationLabel : ''}
                  onChange={(e) => handlePresetChange(e.target.value)}
                  style={{ width: '100%', background: '#FFFFFF', color: 'var(--text-primary)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.5rem', fontSize: '0.82rem' }}
                >
                  <option value="" disabled>
                    Custom map pin ({latitude.toFixed(4)}, {longitude.toFixed(4)})
                  </option>
                  {PRESET_LOCATIONS.map((loc) => (
                    <option key={loc.label} value={loc.label}>
                      {loc.label}
                    </option>
                  ))}
                </select>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.25rem' }}>
                    Latitude (WGS84)
                  </label>
                  <input
                    type="number"
                    step="0.00001"
                    value={latitude}
                    onChange={(e) => setLatitude(parseFloat(e.target.value) || 12.9716)}
                    required
                    style={{ width: '100%', padding: '0.45rem', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', fontSize: '0.8rem', fontFamily: 'var(--font-mono)' }}
                  />
                </div>
                <div>
                  <label style={{ fontSize: '0.72rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.25rem' }}>
                    Longitude (WGS84)
                  </label>
                  <input
                    type="number"
                    step="0.00001"
                    value={longitude}
                    onChange={(e) => setLongitude(parseFloat(e.target.value) || 77.5946)}
                    required
                    style={{ width: '100%', padding: '0.45rem', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', fontSize: '0.8rem', fontFamily: 'var(--font-mono)' }}
                  />
                </div>
              </div>

              <div>
                <label style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', display: 'block', marginBottom: '0.3rem', fontWeight: 600 }}>
                  Description & Observations (min 5 chars)
                </label>
                <textarea
                  rows={3}
                  placeholder="Describe visible smoke, dust source, road/landmark..."
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  required
                  style={{ width: '100%', background: '#FFFFFF', color: 'var(--text-primary)', border: '1px solid var(--border-color)', borderRadius: 'var(--radius-sm)', padding: '0.5rem', fontSize: '0.82rem', resize: 'vertical', fontFamily: 'var(--font-sans)' }}
                />
              </div>

              <div style={{ fontSize: '0.71rem', color: 'var(--text-muted)', background: 'var(--bg-card-subtle)', padding: '0.5rem 0.7rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
                Note: Photo upload storage is not configured in this build. Reports are persisted with status <code>pending</code>.
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.25rem' }}>
                <button type="button" onClick={() => setShowSubmitModal(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={isSubmitting} className="btn-primary">
                  <Send size={14} /> {isSubmitting ? 'Submitting...' : 'Submit Report'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
