import React from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
} from 'chart.js';
import { Bar } from 'react-chartjs-2';

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
);

interface PollutantComparisonChartProps {
  height?: number;
  pollutantAverages?: Record<string, number>;
  isLoading?: boolean;
}

const KNOWN_CPCB_POLLUTANTS = ['PM2.5', 'PM10', 'NO2', 'SO2', 'O3', 'NH3', 'CO'];

function getSubIndexTier(subIndex: number): { category: string; color: string } {
  const rounded = Math.round(subIndex);
  if (rounded <= 50) return { category: 'Good', color: '#238636' };
  if (rounded <= 100) return { category: 'Satisfactory', color: '#65A30D' };
  if (rounded <= 200) return { category: 'Moderate', color: '#d97706' };
  if (rounded <= 300) return { category: 'Poor', color: '#ea580c' };
  if (rounded <= 400) return { category: 'Very Poor', color: '#dc2626' };
  return { category: 'Severe', color: '#991b1b' };
}

export const PollutantComparisonChart: React.FC<PollutantComparisonChartProps> = ({
  height = 260,
  pollutantAverages,
  isLoading = false,
}) => {
  const entries = Object.entries(pollutantAverages || {})
    .filter(([code]) => KNOWN_CPCB_POLLUTANTS.includes(code))
    .map(([code, val]) => {
      const tier = getSubIndexTier(val);
      return {
        code,
        value: val,
        category: tier.category,
        color: tier.color,
      };
    });

  const labels = entries.map((p) => p.code);
  const subIndexData = entries.map((p) => p.value);
  const backgroundColors = entries.map((p) => p.color);

  const data = {
    labels,
    datasets: [
      {
        label: 'CPCB AQI Sub-Index (0–500 Scale)',
        data: subIndexData,
        backgroundColor: backgroundColors,
        borderRadius: 4,
        maxBarThickness: 36,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: '#FFFFFF',
        titleColor: '#171B18',
        bodyColor: '#171B18',
        borderColor: '#E5EAE5',
        borderWidth: 1,
        padding: 10,
        callbacks: {
          label: (context: { dataIndex: number }) => {
            const item = entries[context.dataIndex];
            if (!item) return '';
            return [
              ` Mean Sub-Index: ${item.value} (0–500 scale)`,
              ` AQI Band: ${item.category}`,
              ' Source: CPCB data.gov.in (3b01bcb8)',
            ];
          },
        },
      },
    },
    scales: {
      x: {
        grid: { display: false },
        ticks: { color: '#171B18', font: { size: 11, weight: 600 } },
      },
      y: {
        grid: { color: 'rgba(23, 27, 24, 0.05)' },
        ticks: {
          color: '#737B75',
          font: { size: 10 },
        },
        suggestedMin: 0,
        suggestedMax: 150,
      },
    },
  };

  return (
    <div className="card-base" style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div className="card-header-row" style={{ marginBottom: '0.5rem' }}>
        <div>
          <h3 className="card-title">CPCB Pollutant Sub-Indices (0–500 Scale)</h3>
          <span className="card-subtitle">
            Latest-cycle station mean sub-indices from CPCB data.gov.in resource 3b01bcb8 (dimensionless)
          </span>
        </div>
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
          CPCB SUB-INDEX
        </span>
      </div>

      <div style={{ flex: 1, minHeight: `${height}px`, position: 'relative' }}>
        {isLoading ? (
          <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', fontSize: '0.82rem' }}>
            Loading CPCB sub-indices...
          </div>
        ) : entries.length === 0 ? (
          <div style={{ height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-secondary)', fontSize: '0.82rem' }}>
            No pollutant sub-index observations available in the latest cycle.
          </div>
        ) : (
          <Bar data={data} options={options} />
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
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <span style={{ width: '8px', height: '8px', borderRadius: '2px', background: '#238636' }} /> 0–50 Good
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <span style={{ width: '8px', height: '8px', borderRadius: '2px', background: '#65A30D' }} /> 51–100 Satisfactory
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <span style={{ width: '8px', height: '8px', borderRadius: '2px', background: '#d97706' }} /> 101–200 Moderate
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <span style={{ width: '8px', height: '8px', borderRadius: '2px', background: '#dc2626' }} /> &gt;200 Poor+
          </span>
        </div>
        <span style={{ fontWeight: 500 }}>
          Overall AQI = max(Sub-Indices)
        </span>
      </div>
    </div>
  );
};
