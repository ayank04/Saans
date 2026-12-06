import React from 'react';
import {
  LayoutDashboard,
  MapPin,
  Building2,
  TrendingUp,
  HelpCircle,
  HeartPulse,
  Navigation,
  AlertTriangle,
  Wind,
  X,
  ChevronLeft,
  ChevronRight
} from 'lucide-react';

export type NavItemKey =
  | 'overview'
  | 'map'
  | 'wards'
  | 'forecasts'
  | 'why'
  | 'health'
  | 'routes'
  | 'reports';

interface AppSidebarProps {
  activeNav: NavItemKey;
  onSelectNav: (key: NavItemKey) => void;
  isMobileOpen: boolean;
  onCloseMobile: () => void;
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  aqiCategory?: string | null;
  reportsCount?: number | null;
}

interface NavItemConfig {
  key: NavItemKey;
  label: string;
  icon: React.ComponentType<{ size?: number; className?: string }>;
}

const NAV_ITEMS: NavItemConfig[] = [
  { key: 'overview', label: 'Overview', icon: LayoutDashboard },
  { key: 'map', label: 'Air Quality Map', icon: MapPin },
  { key: 'wards', label: 'Monitoring Coverage', icon: Building2 },
  { key: 'forecasts', label: 'Forecasts', icon: TrendingUp },
  { key: 'why', label: 'Why Is the Air Bad?', icon: HelpCircle },
  { key: 'health', label: 'Health Alerts', icon: HeartPulse },
  { key: 'routes', label: 'Clean Routes', icon: Navigation },
  { key: 'reports', label: 'Citizen Reports', icon: AlertTriangle }
];

export const AppSidebar: React.FC<AppSidebarProps> = ({
  activeNav,
  onSelectNav,
  isMobileOpen,
  onCloseMobile,
  isCollapsed,
  onToggleCollapse,
  aqiCategory,
  reportsCount
}) => {
  return (
    <>
      {isMobileOpen && (
        <div
          onClick={onCloseMobile}
          aria-hidden="true"
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(23, 27, 24, 0.4)',
            backdropFilter: 'blur(3px)',
            zIndex: 40,
            display: 'block'
          }}
        />
      )}

      <div
        className={`floating-sidebar-container ${isMobileOpen ? 'mobile-open' : ''}`}
        style={{
          width: isCollapsed ? '92px' : '266px',
          minWidth: isCollapsed ? '92px' : '266px',
          transition: 'width 240ms cubic-bezier(0.4, 0, 0.2, 1)'
        }}
      >
        <aside
          aria-label="Main Navigation Sidebar"
          className="floating-sidebar-inner"
          style={{
            width: isCollapsed ? '76px' : '250px',
            minWidth: isCollapsed ? '76px' : '250px'
          }}
        >
          {/* Brand header */}
          <div
            style={{
              padding: isCollapsed ? '1.25rem 0.5rem' : '1.25rem 1.15rem',
              borderBottom: '1px solid var(--border-subtle)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: isCollapsed ? 'center' : 'space-between'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', overflow: 'hidden' }}>
              <div
                style={{
                  width: '36px',
                  height: '36px',
                  borderRadius: '10px',
                  background: 'var(--primary-green)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#FFFFFF',
                  boxShadow: '0 2px 8px rgba(35, 134, 54, 0.25)',
                  flexShrink: 0
                }}
              >
                <Wind size={20} strokeWidth={2.4} />
              </div>

              {!isCollapsed && (
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <span
                    style={{
                      fontFamily: 'var(--font-display)',
                      fontWeight: 800,
                      fontSize: '1.18rem',
                      letterSpacing: '0.04em',
                      color: 'var(--text-primary)',
                      lineHeight: 1.1
                    }}
                  >
                    SAANS
                  </span>
                  <span
                    style={{
                      fontSize: '0.67rem',
                      fontWeight: 600,
                      color: 'var(--primary-green)',
                      letterSpacing: '0.02em',
                      textTransform: 'uppercase',
                      marginTop: '2px'
                    }}
                  >
                    Hyperlocal Air Intelligence
                  </span>
                </div>
              )}
            </div>

            <button
              onClick={onCloseMobile}
              className="mobile-close-btn"
              aria-label="Close navigation sidebar"
              style={{
                display: 'none',
                background: 'transparent',
                border: 'none',
                color: 'var(--text-secondary)',
                cursor: 'pointer',
                padding: '4px'
              }}
            >
              <X size={20} />
            </button>
          </div>

          {/* Navigation items list */}
          <nav
            style={{
              flex: 1,
              padding: '0.85rem 0.65rem',
              overflowY: 'auto',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.25rem'
            }}
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeNav === item.key;

              let dynamicBadge: string | null = null;
              if (item.key === 'health' && aqiCategory && aqiCategory !== 'Unavailable') {
                dynamicBadge = aqiCategory;
              } else if (item.key === 'reports' && typeof reportsCount === 'number' && reportsCount > 0) {
                dynamicBadge = `${reportsCount}`;
              }

              return (
                <button
                  key={item.key}
                  onClick={() => {
                    onSelectNav(item.key);
                    onCloseMobile();
                  }}
                  aria-current={isActive ? 'page' : undefined}
                  title={isCollapsed ? item.label : undefined}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.75rem',
                    width: '100%',
                    padding: isCollapsed ? '0.7rem 0' : '0.6rem 0.8rem',
                    justifyContent: isCollapsed ? 'center' : 'flex-start',
                    borderRadius: 'var(--radius-md)',
                    background: isActive ? 'var(--pale-green)' : 'transparent',
                    color: isActive ? 'var(--primary-green)' : 'var(--text-secondary)',
                    border: isActive ? '1px solid rgba(35, 134, 54, 0.25)' : '1px solid transparent',
                    cursor: 'pointer',
                    fontWeight: isActive ? 600 : 500,
                    fontSize: '0.84rem',
                    transition: 'all var(--transition-fast)',
                    textAlign: 'left'
                  }}
                  onMouseEnter={(e) => {
                    if (!isActive) {
                      e.currentTarget.style.background = 'var(--bg-card-subtle)';
                      e.currentTarget.style.color = 'var(--text-primary)';
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (!isActive) {
                      e.currentTarget.style.background = 'transparent';
                      e.currentTarget.style.color = 'var(--text-secondary)';
                    }
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: isActive ? 'var(--primary-green)' : 'var(--text-muted)'
                    }}
                  >
                    <Icon size={18} />
                  </div>

                  {!isCollapsed && (
                    <span style={{ flex: 1, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {item.label}
                    </span>
                  )}

                  {!isCollapsed && dynamicBadge && (
                    <span
                      style={{
                        fontSize: '0.62rem',
                        fontWeight: 700,
                        padding: '0.12rem 0.45rem',
                        borderRadius: 'var(--radius-full)',
                        background: item.key === 'health' ? '#FEF3C7' : '#DCFCE7',
                        color: item.key === 'health' ? '#92400E' : '#15803D',
                        border: item.key === 'health' ? '1px solid #FDE68A' : '1px solid #BBF7D0'
                      }}
                    >
                      {dynamicBadge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Bottom Collapse Toggle */}
          <div
            style={{
              padding: '0.85rem',
              borderTop: '1px solid var(--border-subtle)',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.65rem'
            }}
          >
            {!isCollapsed && (
              <div
                style={{
                  background: 'var(--bg-card-subtle)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-md)',
                  padding: '0.65rem 0.75rem',
                  fontSize: '0.71rem',
                  color: 'var(--text-secondary)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.2rem'
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>Bengaluru Grid</span>
                  <span style={{ color: 'var(--primary-green)', fontWeight: 600 }}>CPCB + Open-Meteo</span>
                </div>
                <span style={{ fontSize: '0.66rem', color: 'var(--text-muted)' }}>
                  PostGIS Spatial DB • WGS84
                </span>
              </div>
            )}

            <button
              onClick={onToggleCollapse}
              className="desktop-collapse-btn"
              aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '0.45rem',
                width: '100%',
                padding: '0.45rem',
                background: 'var(--bg-card-subtle)',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-sm)',
                color: 'var(--text-secondary)',
                cursor: 'pointer',
                fontSize: '0.75rem',
                fontWeight: 500
              }}
            >
              {isCollapsed ? <ChevronRight size={15} /> : <ChevronLeft size={15} />}
              {!isCollapsed && <span>Collapse</span>}
            </button>
          </div>
        </aside>
      </div>

      <style>{`
        @media (max-width: 1024px) {
          .floating-sidebar-container {
            position: fixed !important;
            left: -290px !important;
            top: 0 !important;
            padding: 0.75rem !important;
            transition: left 260ms cubic-bezier(0.16, 1, 0.3, 1) !important;
          }
          .floating-sidebar-container.mobile-open {
            left: 0 !important;
          }
          .mobile-close-btn {
            display: block !important;
          }
          .desktop-collapse-btn {
            display: none !important;
          }
        }
      `}</style>
    </>
  );
};
