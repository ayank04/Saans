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
import type { TimeseriesResponseData } from '../../services/api';
import { Clock } from 'lucide-react';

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

interface AqiTrendChartProps {
  height?: number;
  pm25Series?: TimeseriesResponseData | null;
  pm10Series?: TimeseriesResponseData | null;
  isLoading?: boolean;
  windowHours?: number;
  onChangeWindowHours?: (hours: number) => void;
}

function formatHourIst(iso: string): string {
  try {
    const normalized = /(?:Z|[+-]\d{2}:\d{2})$/i.test(iso) ? iso : `${iso}Z`;
    return (
      new Date(normalized).toLocaleString('en-IN', {
        timeZone: 'Asia/Kolkata',
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
      }) + ' IST'
    );
  } catch {
    return iso;
  }
}

export const AqiTrendChart: React.FC<AqiTrendChartProps> = ({
  height = 260,
  pm25Series,
  pm10Series,
  isLoading = false,
  windowHours = 24,
  onChangeWindowHours,
}) => {
  const pm25Points = pm25Series?.series || [];
  const pm10Points = pm10Series?.series || [];

  // Merge unique sorted timestamps across PM2.5 and PM10
  const tsSet = new Set<string>([
    ...pm25Points.map((p) => p.timestamp),
    ...pm10Points.map((p) => p.timestamp),
  ]);
  const sortedTimestamps = Array.from(tsSet).sort();

  const pm25Map = new Map(pm25Points.map((p) => [p.timestamp, p.average_value]));
  const pm10Map = new Map(pm10Points.map((p) => [p.timestamp, p.average_value]));

  const labels = sortedTimestamps.map(formatHourIst);
  const pm25Data = sortedTimestamps.map((ts) => pm25Map.get(ts) ?? null);
  const pm10Data = sortedTimestamps.map((ts) => pm10Map.get(ts) ?? null);

  const validPm25 = pm25Data.filter((v): v is number => v !== null);
  const maxPm25 = validPm25.length > 0 ? Math.max(...validPm25) : null;
  const minPm25 = validPm25.length > 0 ? Math.min(...validPm25) : null;

  const data = {
    labels,
    datasets: [
      {
        label: 'PM2.5 Hourly Mean (Sub-Index)',
        data: pm25Data,
        borderColor: '#238636',
        backgroundColor: 'rgba(35, 134, 54, 0.08)',
        fill: true,
        tension: 0.3,
        borderWidth: 2.4,
        pointRadius: sortedTimestamps.length <= 4 ? 5 : 2.5,
        pointHoverRadius: 6,
        pointBackgroundColor: '#238636',
        pointBorderColor: '#FFFFFF',
        pointBorderWidth: 1.5,
        spanGaps: true,
      },
      {
        label: 'PM10 Hourly Mean (Sub-Index)',
        data: pm10Data,
        borderColor: '#737B75',
        backgroundColor: 'transparent',
        borderDash: [4, 4],
        tension: 0.3,
        borderWidth: 1.8,
        pointRadius: sortedTimestamps.length <= 4 ? 4 : 2,
        pointHoverRadius: 5,
        pointBackgroundColor: '#737B75',
        spanGaps: true,
      },
    ],
  };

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
        boxPadding: 4,
        usePointStyle: true,
        callbacks: {
          label: (context: { dataset: { label?: string }; raw: unknown }) =>
            context.raw !== null ? ` ${context.dataset.label}: ${context.raw}` : '',
        },
      },
    },
    scales: {
      x: {
        grid: { color: 'rgba(23, 27, 24, 0.05)' },
        ticks: { color: '#737B75', font: { size: 10 }, maxRotation: 0, autoSkip: true, maxTicksLimit: 8 },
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
          <h3 className="card-title">Measured Particulate Sub-Index Trend ({windowHours}h Window)</h3>
          <span className="card-subtitle">
            Hourly CPCB sub-index means on 0–500 scale (missing intervals are never fabricated)
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          {onChangeWindowHours && (
            <div style={{ display: 'flex', gap: '3px', background: 'var(--bg-card-subtle)', padding: '2px', borderRadius: '6px', border: '1px solid var(--border-color)' }}>
              {[24, 72, 168].map((h) => (
                <button
                  key={h}
                  onClick={() => onChangeWindowHours(h)}
                  style={{
                    border: 'none',
                    borderRadius: '4px',
                    padding: '2px 7px',
                    fontSize: '0.68rem',
                    fontWeight: 600,
                    cursor: 'pointer',
                    background: windowHours === h ? 'var(--primary-green)' : 'transparent',
                    color: windowHours === h ? '#FFFFFF' : 'var(--text-secondary)',
                  }}
                >
                  {h === 168 ? '7d' : `${h}h`}
                </button>
              ))}
            </div>
          )}
          <span
            style={{
              fontSize: '0.66rem',
              fontFamily: 'var(--font-mono)',
              fontWeight: 700,
              padding: '2px 8px',
              borderRadius: 'var(--radius-full)',
              background: '#F0FDF4',
              color: '#15803D',
              border: '1px solid #BBF7D0',
            }}
          >
            MEASURED
          </span>
        </div>
      </div>

      <div style={{ flex: 1, minHeight: `${height}px`, position: 'relative' }}>
        {isLoading ? (
          <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
            Loading database timeseries...
          </div>
        ) : sortedTimestamps.length === 0 ? (
          <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', padding: '1.5rem', gap: '0.5rem', color: 'var(--text-secondary)' }}>
            <Clock size={24} style={{ color: 'var(--text-muted)' }} />
            <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary)' }}>
              No observations recorded in the last {windowHours} hours
            </div>
            <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)', maxWidth: '380px' }}>
              {pm25Series?.explanation || 'Try expanding the lookback window to 72h or 7d, or trigger a live CPCB sync.'}
            </div>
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
          {maxPm25 !== null && minPm25 !== null
            ? `PM2.5 Sub-Index Range: ${minPm25.toFixed(1)}–${maxPm25.toFixed(1)} across ${sortedTimestamps.length} observed hour(s)`
            : 'Source: CPCB / data.gov.in'}
        </span>
        <span style={{ fontWeight: 600 }}>Scale: CPCB Sub-Index (0–500)</span>
      </div>
    </div>
  );
};
