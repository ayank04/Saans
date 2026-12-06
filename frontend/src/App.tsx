import { useState, useEffect, useCallback } from 'react';
import { AppSidebar, type NavItemKey } from './components/layout/AppSidebar';
import { AppHeader } from './components/layout/AppHeader';
import { OverviewPage } from './pages/OverviewPage';
import { MapExplorerPage } from './pages/MapExplorerPage';
import { WardIntelligencePage } from './pages/WardIntelligencePage';
import { ForecastsPage } from './pages/ForecastsPage';
import { WhyIsTheAirBadPage } from './pages/WhyIsTheAirBadPage';
import { HealthAlertsPage } from './pages/HealthAlertsPage';
import { CleanRoutesPage } from './pages/CleanRoutesPage';
import { CitizenReportsPage } from './pages/CitizenReportsPage';
import {
  fetchAqiSummary,
  fetchLiveStations,
  fetchCitizenReports,
  type OverviewSummaryData,
} from './services/api';
import type { MonitoringStation } from './types/dashboard';

export function App() {
  const [activeNav, setActiveNav] = useState<NavItemKey>('overview');
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState<boolean>(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState<boolean>(false);
  const [stations, setStations] = useState<MonitoringStation[]>([]);
  const [summary, setSummary] = useState<OverviewSummaryData | null>(null);
  const [reportsCount, setReportsCount] = useState<number | null>(null);
  const [isBackendReachable, setIsBackendReachable] = useState<boolean>(true);
  const [selectedMapStationId, setSelectedMapStationId] = useState<string | undefined>(undefined);

  const loadGlobalContext = useCallback(async () => {
    const [sumRes, stRes, repRes] = await Promise.all([
      fetchAqiSummary(),
      fetchLiveStations(),
      fetchCitizenReports(),
    ]);

    if (sumRes) {
      setSummary(sumRes);
      setIsBackendReachable(true);
    } else if (!stRes.isLive && stRes.source === 'network_error') {
      setIsBackendReachable(false);
    }

    if (stRes.isLive) {
      setStations(stRes.stations);
      setIsBackendReachable(true);
    }

    if (repRes) {
      setReportsCount(repRes.total);
    }
  }, []);

  useEffect(() => {
    loadGlobalContext();
  }, [loadGlobalContext]);

  const handleSelectStationFromHeader = (stationId: string) => {
    setSelectedMapStationId(stationId);
    setActiveNav('map');
  };

  const renderActivePage = () => {
    switch (activeNav) {
      case 'overview':
        return <OverviewPage onDataRefreshed={loadGlobalContext} />;
      case 'map':
        return <MapExplorerPage initialSelectedStationId={selectedMapStationId} />;
      case 'wards':
        return <WardIntelligencePage />;
      case 'forecasts':
        return <ForecastsPage />;
      case 'why':
        return <WhyIsTheAirBadPage />;
      case 'health':
        return <HealthAlertsPage />;
      case 'routes':
        return <CleanRoutesPage />;
      case 'reports':
        return <CitizenReportsPage onReportsUpdated={loadGlobalContext} />;
      default:
        return <OverviewPage onDataRefreshed={loadGlobalContext} />;
    }
  };

  return (
    <div style={{ display: 'flex', width: '100%', minHeight: '100vh', background: 'var(--bg-app)' }}>
      <AppSidebar
        activeNav={activeNav}
        onSelectNav={(key) => setActiveNav(key)}
        isMobileOpen={isMobileSidebarOpen}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={() => setIsSidebarCollapsed(!isSidebarCollapsed)}
        aqiCategory={summary?.aqi_category}
        reportsCount={reportsCount}
      />

      <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>
        <AppHeader
          activeNav={activeNav}
          onOpenMobileSidebar={() => setIsMobileSidebarOpen(true)}
          onSelectStation={handleSelectStationFromHeader}
          stations={stations}
          summary={summary}
          isBackendReachable={isBackendReachable}
        />

        <main
          id="main-content"
          role="main"
          style={{
            flex: 1,
            padding: '1.5rem',
            maxWidth: '1600px',
            width: '100%',
            margin: '0 auto',
            boxSizing: 'border-box'
          }}
        >
          <div key={activeNav} className="page-transition">
            {renderActivePage()}
          </div>
        </main>
      </div>
    </div>
  );
}

export default App;
