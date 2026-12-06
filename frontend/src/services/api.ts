import type { MonitoringStation, PollutantMeasurement, AqiCategory } from '../types/dashboard';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export interface ApiPollutantReading {
  code: string;
  value: number;
  unit: string;
  measurement_semantics?: string;
  source_resource_id?: string | null;
  sensor_id?: string | null;
  provider?: string | null;
  observation_timestamp: string;
  data_freshness_status?: 'fresh' | 'delayed' | 'stale' | 'outdated' | 'unavailable';
  observation_age_hours?: number | null;
  is_stale?: boolean;
  unit_warning?: string | null;
}

export interface ApiStation {
  id: string;
  name: string;
  source: string;
  provider?: string | null;
  source_location_id?: string | null;
  openaq_station_type?: 'reference_mirror' | 'community_monitor' | null;
  mirrors_station_id?: string | null;
  station_provenance_note?: string | null;
  measurement_semantics?: string;
  source_resource_id?: string | null;
  latitude: number | null;
  longitude: number | null;
  pollutants: Record<string, ApiPollutantReading>;
  aqi?: number | null;
  aqi_category?: string | null;
  dominant_pollutant?: string | null;
  can_calculate_aqi?: boolean;
  aqi_notes?: string | null;
  last_updated: string | null;
  data_freshness_status?: 'fresh' | 'delayed' | 'stale' | 'outdated' | 'unavailable';
  observation_age_hours?: number | null;
  is_stale?: boolean;
  data_quality_warnings?: string[];
  is_active: boolean;
  is_live: boolean;
}

export interface ApiStationListResponse {
  total: number;
  stations: ApiStation[];
  source: string;
  cpcb_count?: number;
  openaq_count?: number;
  openaq_reference_mirror_count?: number;
  openaq_overlaps_primary_count?: number;
  openaq_community_count?: number;
  distinct_physical_stations_count?: number;
  measurement_semantics?: string;
  source_resource_id?: string | null;
  is_live: boolean;
  latest_ingestion_time?: string | null;
  latest_observation_time?: string | null;
  data_freshness_status?: 'fresh' | 'delayed' | 'stale' | 'outdated' | 'unavailable';
  is_stale?: boolean;
}

export interface FetchStationsResult {
  stations: MonitoringStation[];
  isLive: boolean;
  total: number;
  source: string;
  openaqReferenceMirrorCount?: number;
  openaqOverlapsPrimaryCount?: number;
  openaqCommunityCount?: number;
  distinctPhysicalStationsCount?: number;
  rawTimestamp?: string;
  latestIngestionTime?: string;
  dataFreshnessStatus?: 'fresh' | 'delayed' | 'stale' | 'outdated' | 'unavailable';
  isStale?: boolean;
  error?: string;
}

export interface IngestionStatusData {
  source: string;
  latest_observation_time: string | null;
  latest_ingestion_time: string | null;
  observation_age_hours: number | null;
  staleness_threshold_hours: number;
  freshness_status: 'fresh' | 'delayed' | 'stale' | 'outdated' | 'unavailable';
  is_stale: boolean;
  scheduler: {
    enabled: boolean;
    is_running?: boolean;
    interval_seconds: number;
    last_run_status: string;
    last_run_started: string | null;
    last_run_completed: string | null;
    last_records_inserted: number;
    last_records_skipped: number;
    status_note?: string | null;
  };
}

/**
 * Standard pollutant names (without assuming physical concentration limits on CPCB sub-indices)
 */
const POLLUTANT_CONFIGS: Record<string, { name: string }> = {
  'PM2.5': { name: 'Fine Particulate Matter (PM2.5)' },
  'PM10': { name: 'Coarse Particulate Matter (PM10)' },
  'NO2': { name: 'Nitrogen Dioxide (NO2)' },
  'SO2': { name: 'Sulphur Dioxide (SO2)' },
  'CO': { name: 'Carbon Monoxide (CO)' },
  'O3': { name: 'Ozone (O3)' },
  'NH3': { name: 'Ammonia (NH3)' },
};

/**
 * Format ISO or source timestamp to friendly display
 */
export function formatTimestamp(timestampStr: string | null): string {
  if (!timestampStr) return 'Recent';
  try {
    const normalized = /(?:Z|[+-]\d{2}:\d{2})$/i.test(timestampStr)
      ? timestampStr
      : `${timestampStr}Z`;
    const d = new Date(normalized);
    if (isNaN(d.getTime())) return timestampStr;
    return d.toLocaleString('en-IN', {
      timeZone: 'Asia/Kolkata',
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
    }) + ' IST';
  } catch {
    return timestampStr;
  }
}

/**
 * Transform a backend API station to the frontend MonitoringStation interface.
 * Trusts backend-calculated AQI and measurement_semantics; never re-indexes sub-indices client-side.
 */
export function transformApiStation(apiStation: ApiStation): MonitoringStation {
  const pollutantMeasurements: Record<string, PollutantMeasurement> = {};

  for (const [code, r] of Object.entries(apiStation.pollutants)) {
    const cfg = POLLUTANT_CONFIGS[code] || { name: code };
    const semantics = r.measurement_semantics || apiStation.measurement_semantics || 'cpcb_subindex';
    const isSubIndex = semantics === 'cpcb_subindex';

    pollutantMeasurements[code] = {
      code: code as PollutantMeasurement['code'],
      name: cfg.name,
      value: r.value,
      unit: r.unit === 'aqi_subindex' ? 'Sub-Index' : r.unit,
      measurementSemantics: semantics,
      sourceResourceId: r.source_resource_id ?? apiStation.source_resource_id,
      sensorId: r.sensor_id ?? null,
      provider: r.provider ?? apiStation.provider ?? null,
      observationTimestamp: r.observation_timestamp,
      formattedTimestamp: formatTimestamp(r.observation_timestamp),
      dataFreshnessStatus: r.data_freshness_status,
      observationAgeHours: r.observation_age_hours ?? null,
      isStale: r.is_stale,
      unitWarning: r.unit_warning ?? null,
      subIndex: isSubIndex ? Math.round(r.value) : undefined,
    };
  }

  const resolvedAqi = apiStation.aqi ?? null;
  const resolvedCategory: MonitoringStation['category'] =
    resolvedAqi !== null
      ? ((apiStation.aqi_category as AqiCategory) || 'Satisfactory')
      : 'Unavailable';

  const resolvedDominant = apiStation.dominant_pollutant || 'Unavailable';

  // Clean area name from station name
  const nameParts = apiStation.name.split(',');
  const area = nameParts[0].trim();
  const isOpenAQ = apiStation.source === 'openaq';
  const sourceName: 'CPCB' | 'KSPCB' | 'OpenAQ' = isOpenAQ
    ? 'OpenAQ'
    : apiStation.name.toUpperCase().includes('KSPCB')
      ? 'KSPCB'
      : 'CPCB';

  return {
    id: apiStation.id,
    name: apiStation.name,
    area: area,
    wardName: `${area} Area`,
    wardNumber: 0,
    latitude: apiStation.latitude,
    longitude: apiStation.longitude,
    currentAqi: resolvedAqi,
    category: resolvedCategory,
    dominantPollutant: resolvedDominant,
    canCalculateAqi: apiStation.can_calculate_aqi ?? (resolvedAqi !== null),
    aqiNotes: apiStation.aqi_notes ?? undefined,
    measurementSemantics: apiStation.measurement_semantics || (isOpenAQ ? 'openaq_concentration' : 'cpcb_subindex'),
    sourceResourceId: apiStation.source_resource_id,
    rawSource: apiStation.source,
    provider: apiStation.provider ?? null,
    sourceLocationId: apiStation.source_location_id ?? null,
    openaqStationType: apiStation.openaq_station_type ?? null,
    mirrorsStationId: apiStation.mirrors_station_id ?? null,
    stationProvenanceNote: apiStation.station_provenance_note ?? null,
    pollutants: pollutantMeasurements,
    lastUpdated: formatTimestamp(apiStation.last_updated),
    rawLastUpdated: apiStation.last_updated,
    dataFreshnessStatus: apiStation.data_freshness_status,
    observationAgeHours: apiStation.observation_age_hours,
    isStale: apiStation.is_stale,
    dataQualityWarnings: apiStation.data_quality_warnings,
    source: sourceName,
    isSimulated: false,
    status: apiStation.is_active && Object.keys(pollutantMeasurements).length > 0 ? 'active' : 'offline',
  };
}

/**
 * Fetch live stations from backend API
 */
export async function fetchLiveStations(): Promise<FetchStationsResult> {
  try {
    const response = await fetch(`${API_BASE_URL}/stations`, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) {
      return {
        stations: [],
        isLive: false,
        total: 0,
        source: 'backend_error',
        error: `Server responded with status ${response.status}`,
      };
    }

    const data: ApiStationListResponse = await response.json();

    if (!data.stations || data.stations.length === 0) {
      return {
        stations: [],
        isLive: false,
        total: 0,
        source: 'empty_response',
      };
    }

    const transformed = data.stations.map(transformApiStation);

    return {
      stations: transformed,
      isLive: true,
      total: data.total,
      source: data.source || 'cpcb_datagov',
      openaqReferenceMirrorCount: data.openaq_reference_mirror_count,
      openaqOverlapsPrimaryCount: data.openaq_overlaps_primary_count,
      openaqCommunityCount: data.openaq_community_count,
      distinctPhysicalStationsCount: data.distinct_physical_stations_count,
      rawTimestamp: data.latest_observation_time || data.stations[0]?.last_updated || undefined,
      latestIngestionTime: data.latest_ingestion_time || undefined,
      dataFreshnessStatus: data.data_freshness_status || 'fresh',
      isStale: data.is_stale || false,
    };
  } catch (err: any) {
    return {
      stations: [],
      isLive: false,
      total: 0,
      source: 'network_error',
      error: err?.message || 'Failed to connect to backend',
    };
  }
}

/**
 * Fetch detailed ingestion and freshness status from backend
 */
export async function fetchIngestionStatus(): Promise<IngestionStatusData | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/ingestion/status`, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}
/**
 * Manually trigger a CPCB ingestion run (backend throttles / locks prevent overlaps)
 */
export async function triggerManualIngestion(): Promise<{
  status: string;
  message: string;
  run_id?: number;
  records_fetched?: number;
  measurements_inserted?: number;
} | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/ingestion/trigger`, {
      method: 'POST',
      headers: {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
      },
    });

    return await response.json();
  } catch {
    return null;
  }
}

export interface OverviewSummaryData {
  active_stations_count: number;
  reporting_stations_count: number;
  pm25_average: number | null;
  pm10_average: number | null;
  citywide_aqi: number | null;
  aqi_category: string | null;
  dominant_pollutant: string | null;
  pollutant_averages: Record<string, number>;
  sub_indices: Record<string, number>;
  pollutant_units?: Record<string, string>;
  measurement_semantics?: string;
  source_resource_id?: string | null;
  latest_observation_time: string | null;
  latest_ingestion_time: string | null;
  data_freshness_status: 'fresh' | 'stale' | 'outdated' | 'unavailable';
  observation_age_hours: number | null;
  is_stale: boolean;
  source_provenance: string;
  data_classification: string;
  can_calculate_aqi: boolean;
  calculation_notes: string | null;
  supplementary_openaq_stations_count?: number;
}

export interface TimeseriesPointData {
  timestamp: string;
  average_value: number;
  min_value: number | null;
  max_value: number | null;
  sample_count: number;
  pollutant_code: string;
  unit: string;
  measurement_semantics?: string;
}

export interface TimeseriesResponseData {
  pollutant: string | null;
  station_id: number | null;
  station_name: string | null;
  start_time: string | null;
  end_time: string | null;
  aggregation: string;
  total_points: number;
  series: TimeseriesPointData[];
  source: string;
  data_classification: string;
  measurement_semantics?: string;
  source_resource_id?: string | null;
  explanation: string | null;
}

export interface TimeseriesQueryOptions {
  pollutant?: string;
  stationId?: string | number;
  startTime?: string;
  endTime?: string;
  hours?: number;
  aggregate?: 'hourly' | 'raw';
}

/**
 * Fetch real-time citywide overview summary backed by genuine database observations
 */
export async function fetchAqiSummary(): Promise<OverviewSummaryData | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/overview/summary`, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}


/**
 * Fetch station or citywide historical timeseries with aggregation
 */
export async function fetchStationTimeSeries(
  options: TimeseriesQueryOptions = {}
): Promise<TimeseriesResponseData | null> {
  try {
    const params = new URLSearchParams();
    if (options.pollutant) params.append('pollutant', options.pollutant);
    if (options.stationId) params.append('station_id', String(options.stationId));
    if (options.startTime) params.append('start_time', options.startTime);
    if (options.endTime) params.append('end_time', options.endTime);
    if (options.hours) params.append('hours', String(options.hours));
    if (options.aggregate) params.append('aggregate', options.aggregate);

    const queryString = params.toString();
    const url = `${API_BASE_URL}/stations/timeseries${queryString ? `?${queryString}` : ''}`;

    const response = await fetch(url, {
      method: 'GET',
      headers: {
        'Accept': 'application/json',
      },
    });

    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export interface ApiForecastPoint {
  timestamp: string;
  pm25: number | null;
  pm10: number | null;
  no2: number | null;
  so2: number | null;
  o3: number | null;
  co_mgm3: number | null;
  modelled_aqi: number | null;
  aqi_category: string | null;
  dominant_pollutant: string | null;
  aqi_basis?: string | null;
  aqi_note?: string | null;
  temperature_c: number | null;
  relative_humidity_pct: number | null;
  wind_speed_kmh: number | null;
  wind_direction_deg: number | null;
  boundary_layer_height_m: number | null;
}

export interface HourlyForecastResponseData {
  source: string;
  data_classification: string;
  measurement_semantics?: string;
  pollutant_units?: Record<string, string>;
  aqi_methodology_note?: string | null;
  is_ml_corrected: boolean;
  ml_note: string;
  reference_time: string;
  latitude: number;
  longitude: number;
  horizon_hours: number;
  total_points: number;
  points: ApiForecastPoint[];
  error: string | null;
}

export interface CurrentWeatherData {
  available: boolean;
  timestamp: string | null;
  ingestion_timestamp: string | null;
  latitude: number | null;
  longitude: number | null;
  temperature_c: number | null;
  relative_humidity_pct: number | null;
  surface_pressure_hpa: number | null;
  wind_speed_kmh: number | null;
  wind_direction_deg: number | null;
  precipitation_mm: number | null;
  boundary_layer_height_m: number | null;
  source: string;
  data_classification: string;
  note: string | null;
  error: string | null;
}

export interface IntelligenceFactorData {
  id: string;
  title: string;
  category: string;
  severity: 'low' | 'moderate' | 'high';
  basis: 'measured' | 'modelled' | 'derived' | 'rule-based';
  key_metric: string;
  summary: string;
  details: string;
}

export interface EnvironmentalAnalysisData {
  generated_at: string;
  observation_timestamp: string | null;
  data_freshness_status: 'fresh' | 'stale' | 'outdated' | 'unavailable';
  is_stale: boolean;
  citywide_aqi: number | null;
  aqi_category: string | null;
  dominant_pollutant: string | null;
  measurement_semantics?: string;
  pm25_pm10_ratio: number | null;
  pm25_pm10_ratio_semantics?: string | null;
  ventilation_coefficient_m2_s: number | null;
  ventilation_status: string;
  diurnal_window: string;
  measured_pollutants: Record<string, number>;
  pollutant_units?: Record<string, string>;
  weather_context: CurrentWeatherData;
  factors: IntelligenceFactorData[];
  methodology_note: string;
}

export interface HealthAdvisoryData {
  generated_at: string;
  observation_timestamp: string | null;
  data_freshness_status: 'fresh' | 'stale' | 'outdated' | 'unavailable';
  observation_age_hours: number | null;
  is_stale: boolean;
  stale_warning: string | null;
  citywide_aqi: number | null;
  aqi_category: string | null;
  dominant_pollutant: string | null;
  overall_risk_level: string;
  general_advisory: string;
  pollutant_warnings: Array<{
    pollutant: string;
    observed_value: number;
    unit: string;
    measurement_semantics?: string;
    sub_index_category?: string;
    elevated?: boolean;
    standard_limit: number | null;
    ratio_pct: number | null;
    exceeds_standard: boolean | null;
    health_note: string;
  }>;
  group_advisories: Array<{
    group: string;
    risk_level: string;
    summary: string;
    actions: string[];
  }>;
  activity_windows: Array<{
    window: string;
    recommendation: string;
    tone: 'good' | 'caution' | 'avoid';
    rationale: string;
  }>;
  disclaimer: string;
}

export interface WardCoverageData {
  has_official_boundaries: boolean;
  persisted_wards_count: number;
  kriging_operational: boolean;
  active_stations_count: number;
  mean_nearest_neighbor_km: number | null;
  data_freshness_status: string;
  latest_observation_time: string | null;
  station_coverage: Array<{
    station_id: string;
    station_name: string;
    zone_label: string;
    latitude: number;
    longitude: number;
    aqi: number | null;
    aqi_category: string | null;
    dominant_pollutant: string | null;
    pm25: number | null;
    pm10: number | null;
    nearest_neighbor_km: number | null;
    last_updated: string | null;
  }>;
  coverage_gaps: Array<{
    zone_name: string;
    center_lat: number;
    center_lon: number;
    nearest_station_name: string | null;
    nearest_station_km: number | null;
    nearest_station_aqi: number | null;
    note: string;
  }>;
  limitation_notice: string;
  data_classification: string;
}

export interface RouteComparisonData {
  origin: string;
  destination: string;
  available_hubs: string[];
  routes: Array<{
    id: string;
    label: string;
    corridor_type: string;
    waypoints: [number, number][];
    waypoint_names: string[];
    approximate_distance_km: number;
    estimated_duration_minutes: number;
    nearby_stations: Array<{
      station_name: string;
      distance_to_route_km: number;
      aqi: number | null;
      aqi_category: string | null;
      pm25: number | null;
      pm10: number | null;
      last_updated: string | null;
    }>;
    mean_nearby_aqi: number | null;
    mean_nearby_pm25: number | null;
    coverage_status: string;
    notes: string;
  }>;
  data_freshness_status: string;
  latest_observation_time: string | null;
  routing_provider: string;
  methodology_note: string;
  data_classification: string;
}

export interface ApiCitizenReport {
  id: number;
  report_timestamp: string;
  latitude: number | null;
  longitude: number | null;
  category: string;
  description: string;
  status: string;
  image_path: string | null;
  predicted_class: string | null;
  confidence: number | null;
  data_classification: string;
  is_verified: boolean;
  created_at: string;
}

export interface CitizenReportListData {
  total: number;
  reports: ApiCitizenReport[];
  data_classification: string;
  photo_upload_supported: boolean;
  verification_note: string;
}

export async function fetchHourlyForecasts(
  hours = 72,
  refresh = false
): Promise<HourlyForecastResponseData | null> {
  try {
    const response = await fetch(
      `${API_BASE_URL}/forecasts/hourly?hours=${hours}&refresh=${refresh}`,
      { headers: { Accept: 'application/json' } }
    );
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export async function fetchCurrentWeather(refresh = false): Promise<CurrentWeatherData | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/weather/current?refresh=${refresh}`, {
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export async function fetchEnvironmentalAnalysis(): Promise<EnvironmentalAnalysisData | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/intelligence/analysis`, {
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export async function fetchHealthAdvisories(): Promise<HealthAdvisoryData | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/health/advisories`, {
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export async function fetchWardCoverage(): Promise<WardCoverageData | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/wards/coverage`, {
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export async function compareRoutes(
  origin: string,
  destination: string
): Promise<RouteComparisonData | null> {
  try {
    const params = new URLSearchParams({ origin, destination });
    const response = await fetch(`${API_BASE_URL}/routes/compare?${params.toString()}`, {
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export async function fetchCitizenReports(category?: string): Promise<CitizenReportListData | null> {
  try {
    const params = new URLSearchParams();
    if (category && category !== 'all') params.append('category', category);
    const qs = params.toString();
    const response = await fetch(`${API_BASE_URL}/reports${qs ? `?${qs}` : ''}`, {
      headers: { Accept: 'application/json' },
    });
    if (!response.ok) return null;
    return await response.json();
  } catch {
    return null;
  }
}

export async function submitCitizenReport(payload: {
  category: string;
  description: string;
  latitude: number;
  longitude: number;
  location_label?: string;
}): Promise<{ report?: ApiCitizenReport; error?: string }> {
  try {
    const response = await fetch(`${API_BASE_URL}/reports`, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) {
      return { error: data?.detail ? String(data.detail) : `Failed (${response.status})` };
    }
    return { report: data };
  } catch (err: unknown) {
    return { error: err instanceof Error ? err.message : 'Network error submitting report' };
  }
}
