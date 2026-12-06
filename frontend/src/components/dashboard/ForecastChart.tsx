import React from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
} from 'chart.js';
import { Line } from 'react-chartjs-2';
import type { HourlyForecastResponseData } from '../../services/api';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

export type ForecastMetricKey = 'modelled_aqi' | 'pm25' | 'pm10' | 'no2';

interface ForecastChartProps {
  height?: number;
  forecastData?: HourlyForecastResponseData | null;
  selectedMetric?: ForecastMetricKey;
  currentMeasuredValue?: number | null;
  isLoading?: boolean;
}

const METRIC_META: Record<ForecastMetricKey, { label: string; unit: string; color: string }> = {
  modelled_aqi: { label: 'Modelled NAQI (CAMS Rolling 24h/8h CPCB Window)', unit: 'Index', color: '#238636' },
  pm25: { label: 'Modelled PM2.5 (CAMS Physical)', unit: 'µg/m³', color: '#238636' },
  pm10: { label: 'Modelled PM10 (CAMS Physical)', unit: 'µg/m³', color: '#0369A1' },
  no2: { label: 'Modelled NO2 (CAMS Physical)', unit: 'µg/m³', color: '#d97706' },
};

function formatForecastLabel(iso: string): string {
  try {
    const normalized = /(?:Z|[+-]\d{2}:\d{2})$/i.test(iso) ? iso : `${iso}Z`;
    return (
      new Date(normalized).toLocaleString('en-IN', {
        timeZone: 'Asia/Kolkata',
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        hour12: false,
      }) + ' IST'
    );
  } catch {
    return iso;
  }
}

export const ForecastChart: React.FC<ForecastChartProps> = ({
  height = 260,
  forecastData,
  selectedMetric = 'modelled_aqi',
  currentMeasuredValue = null,
  isLoading = false,
}) => {
  const points = forecastData?.points || [];
  const meta = METRIC_META[selectedMetric];
  const labels = points.map((p) => formatForecastLabel(p.timestamp));
  const values = points.map((p) => p[selectedMetric]);

  const validValues = values.filter((v): v is number => v !== null);
  const peakVal = validValues.length > 0 ? Math.max(...validValues) : null;
  const minVal = validValues.length > 0 ? Math.min(...validValues) : null;

  const datasets: Array<{
    label: string;
    data: Array<number | null>;
    borderColor: string;
    backgroundColor: string;
    fill?: boolean;
    borderDash?: number[];
    borderWidth: number;
    pointRadius: number;
    pointHoverRadius: number;
    tension: number;
  }> = [
    {
      label: meta.label,
      data: values,
      borderColor: meta.color,
      backgroundColor: 'rgba(35, 134, 54, 0.08)',
      fill: true,
      borderWidth: 2.4,
      pointRadius: points.length > 72 ? 1.5 : 2.5,
      pointHoverRadius: 5,
      tension: 0.3,
    },
  ];

  if (currentMeasuredValue !== null && selectedMetric === 'modelled_aqi' && points.length > 0) {
    datasets.push({
      label: `CPCB Measured Citywide AQI (${currentMeasuredValue} ${meta.unit})`,
      data: points.map(() => currentMeasuredValue),
      borderColor: '#171B18',
      backgroundColor: 'transparent',
      borderDash: [6, 4],
      borderWidth: 1.5,
      pointRadius: 0,
      pointHoverRadius: 0,
      tension: 0,
    });
  }

  const data = { labels, datasets };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: {
      mode: 'index' as const,
      intersect: false,
    },
    plugins: {
      legend: {
        position: 'top' as const,
        align: 'end' as const,
        labels: {
          color: '#737B75',
          font: { size: 11, family: 'Inter, sans-serif', weight: 500 },
          boxWidth: 12,
          usePointStyle: true,
        },
      },
      tooltip: {
        backgroundColor: '#FFFFFF',
        titleColor: '#171B18',
        bodyColor: '#171B18',
        borderColor: '#E5EAE5',
        borderWidth: 1,
        padding: 10,
        callbacks: {
          afterTitle: (items: Array<{ dataIndex: number }>) => {
            const idx = items[0]?.dataIndex;
            const pt = idx !== undefined ? points[idx] : undefined;
            if (!pt) return '';
            const parts: string[] = [];
            if (pt.wind_speed_kmh !== null) parts.push(`Wind: ${pt.wind_speed_kmh} km/h`);
            if (pt.temperature_c !== null) parts.push(`Temp: ${pt.temperature_c}°C`);
            if (pt.boundary_layer_height_m !== null) parts.push(`PBL: ${Math.round(pt.boundary_layer_height_m)}m`);
            return parts.join(' • ');
          },
          label: (context: { dataset: { label?: string }; raw: unknown }) =>
            context.raw !== null ? ` ${context.dataset.label}: ${context.raw} ${meta.unit}` : '',
        },
      },
    },
    scales: {
      x: {
        grid: { color: 'rgba(23, 27, 24, 0.05)' },
        ticks: { color: '#737B75', font: { size: 10 }, maxRotation: 0, autoSkip: true, maxTicksLimit: 9 },
      },
      y: {
        grid: { color: 'rgba(23, 27, 24, 0.05)' },
        ticks: { color: '#737B75', font: { size: 10 } },
        suggestedMin: 0,
      },
    },
  };

  return (
    <div className="card-base" style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div className="card-header-row" style={{ marginBottom: '0.5rem', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div>
          <h3 className="card-title">
            {forecastData?.horizon_hours || 72}-Hour Atmospheric Forecast ({meta.label})
          </h3>
          <span className="card-subtitle">
            {forecastData?.source || 'Open-Meteo Air Quality (CAMS)'} — Raw NWP model output (no ML bias correction applied)
          </span>
        </div>
        <span
          style={{
            fontSize: '0.66rem',
            fontFamily: 'var(--font-mono)',
            fontWeight: 700,
            padding: '2px 8px',
            borderRadius: 'var(--radius-full)',
            background: '#F3F4F6',
            color: '#374151',
            border: '1px solid #D1D5DB',
          }}
        >
          MODELLED FORECAST
        </span>
      </div>

      <div style={{ flex: 1, minHeight: `${height}px`, position: 'relative' }}>
        {isLoading ? (
          <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
            Loading Open-Meteo / CAMS forecast...
          </div>
        ) : points.length === 0 || (selectedMetric === 'modelled_aqi' && validValues.length === 0) ? (
          <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-secondary)', fontSize: '0.82rem', textAlign: 'center', padding: '1rem' }}>
            {points.length === 0
              ? (forecastData?.error || 'Open-Meteo forecast data is currently unavailable.')
              : (forecastData?.aqi_methodology_note || 'Modelled CPCB NAQI unavailable because trailing 24h/8h rolling windows are incomplete. Select PM2.5 / PM10 / NO2 (µg/m³) to inspect physical concentrations.')}
          </div>
        ) : (
          <Line data={data} options={options} />
        )}
      </div>

      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginTop: '0.5rem',
          paddingTop: '0.5rem',
          borderTop: '1px solid var(--border-subtle)',
          fontSize: '0.72rem',
          color: 'var(--text-secondary)',
          flexWrap: 'wrap',
          gap: '0.5rem',
        }}
      >
        <span>
          {peakVal !== null && minVal !== null
            ? `Projected Range: ${minVal}–${peakVal} ${meta.unit} over ${points.length}h`
            : 'Forecast horizon summary'}
        </span>
        <span style={{ fontWeight: 500 }}>Classification: Modelled NWP Estimate</span>
      </div>
    </div>
  );
};
