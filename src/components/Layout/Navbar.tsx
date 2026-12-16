import React, { useState, useRef, useEffect } from 'react';
import {
  Navigation, Layers, BarChart3, BookOpen, Menu, X,
  PanelRightClose, PanelRightOpen, ChevronDown, Activity,
  ShieldAlert, Clock, Compass, Cpu, LayoutDashboard, TrendingUp
} from 'lucide-react';

export type PageId =
  | 'route_optimization'
  | 'route_comparison'
  | 'benchmark_arena'
  | 'math_theory'
  | 'overview'
  | 'live_traffic'
  | 'incidents'
  | 'traffic_prediction'
  | 'road_network'
  | 'analytics'
  | 'system_info';

interface NavbarProps {
  currentPage: PageId;
  onPageChange: (page: PageId) => void;
  routingProvider?: string;
  apiConnected?: boolean;
  backendConnected?: boolean;
  isRoutePlannerOpen?: boolean;
  onToggleRoutePlanner?: () => void;
}

const PRIMARY_NAV: { id: PageId; label: string; icon: React.ReactNode; title: string }[] = [
  {
    id: 'route_optimization',
    label: 'Route Optimization',
    icon: <Navigation size={14} style={{ transform: 'rotate(45deg)' }} />,
    title: 'Interactive Route Optimization on Live Map'
  },
  {
    id: 'route_comparison',
    label: 'Route Comparison',
    icon: <BarChart3 size={14} />,
    title: 'Multi-Algorithm Route Comparison'
  },
  {
    id: 'benchmark_arena',
    label: 'Benchmark Arena',
    icon: <Layers size={14} />,
    title: 'QGA vs Classical Dijkstra & A* Benchmark Arena'
  },
  {
    id: 'math_theory',
    label: 'Math & Theory',
    icon: <BookOpen size={14} />,
    title: 'Quantum-Inspired Mathematical Formulations & BPR Theory'
  }
];

const SECONDARY_NAV: { id: PageId; label: string; icon: React.ReactNode }[] = [
  { id: 'overview', label: 'Overview', icon: <LayoutDashboard size={14} /> },
  { id: 'live_traffic', label: 'Live Traffic', icon: <Activity size={14} /> },
  { id: 'incidents', label: 'Incidents', icon: <ShieldAlert size={14} /> },
  { id: 'traffic_prediction', label: 'Traffic Prediction', icon: <Clock size={14} /> },
  { id: 'road_network', label: 'Road Network', icon: <Compass size={14} /> },
  { id: 'analytics', label: 'Analytics', icon: <TrendingUp size={14} /> },
  { id: 'system_info', label: 'System Info', icon: <Cpu size={14} /> }
];

export default function Navbar({
  currentPage,
  onPageChange,
  routingProvider = 'Stadia Maps',
  apiConnected = true,
  backendConnected = false,
  isRoutePlannerOpen = true,
  onToggleRoutePlanner
}: NavbarProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [moreMenuOpen, setMoreMenuOpen] = useState(false);
  const moreMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (moreMenuRef.current && !moreMenuRef.current.contains(e.target as Node)) {
        setMoreMenuOpen(false);
      }
    }
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const handleNavigate = (page: PageId) => {
    onPageChange(page);
    setMobileMenuOpen(false);
    setMoreMenuOpen(false);
  };

  const isSecondaryActive = SECONDARY_NAV.some((item) => item.id === currentPage);

  return (
    <header className="nav-header">
      <div className="nav-brand">
        <div className="nav-logo-mark" aria-hidden="true">
          <Navigation size={16} style={{ transform: 'rotate(45deg)' }} />
        </div>
        <div className="nav-brand-text">
          <span className="nav-brand-title">Quantum Traffic Intelligence</span>
          <span className="nav-brand-sub">QGA Pareto Navigation · Hyderabad &amp; India Network</span>
        </div>
      </div>

      <nav className="nav-links" aria-label="Primary navigation">
        {PRIMARY_NAV.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`nav-link-btn ${currentPage === item.id ? 'active' : ''}`}
            onClick={() => handleNavigate(item.id)}
            title={item.title}
          >
            {item.icon}
            <span>{item.label}</span>
          </button>
        ))}

        <div className="nav-more-wrap" ref={moreMenuRef}>
          <button
            type="button"
            className={`nav-link-btn ${isSecondaryActive ? 'active' : ''}`}
            onClick={() => setMoreMenuOpen((prev) => !prev)}
            aria-expanded={moreMenuOpen}
            title="Traffic, Analytics, Network & System Views"
          >
            <span>Modules</span>
            <ChevronDown size={13} />
          </button>

          {moreMenuOpen && (
            <div className="nav-more-popover" role="menu">
              {SECONDARY_NAV.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  role="menuitem"
                  className={`nav-link-btn ${currentPage === item.id ? 'active' : ''}`}
                  style={{ width: '100%', justifyContent: 'flex-start' }}
                  onClick={() => handleNavigate(item.id)}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </nav>

      <div className="nav-right">
        <div
          className="nav-status-pill"
          title={`Map & Routing: ${routingProvider} (${apiConnected ? 'Connected' : 'Offline'}) · Python Engine: ${backendConnected ? 'Online' : 'Offline'}`}
        >
          <span className={`nav-status-dot ${apiConnected ? 'online' : 'offline'}`} />
          <span className="nav-status-text">
            {routingProvider}
            {backendConnected ? ' · API Online' : ''}
          </span>
        </div>

        {onToggleRoutePlanner && (
          <button
            type="button"
            onClick={() => {
              if (currentPage !== 'route_optimization') {
                onPageChange('route_optimization');
              }
              onToggleRoutePlanner();
            }}
            className={`nav-icon-btn ${currentPage === 'route_optimization' && isRoutePlannerOpen ? 'active' : ''}`}
            title={isRoutePlannerOpen ? 'Collapse Route Panel' : 'Expand Route Panel'}
            aria-label="Toggle Recommended Route Panel"
          >
            {isRoutePlannerOpen ? <PanelRightClose size={16} /> : <PanelRightOpen size={16} />}
          </button>
        )}

        <button
          type="button"
          className="nav-icon-btn nav-mobile-menu-btn"
          onClick={() => setMobileMenuOpen((prev) => !prev)}
          aria-label="Toggle Navigation Menu"
          aria-expanded={mobileMenuOpen}
        >
          {mobileMenuOpen ? <X size={16} /> : <Menu size={16} />}
        </button>
      </div>

      {mobileMenuOpen && (
        <div className="nav-mobile-drawer" role="menu">
          {[...PRIMARY_NAV, ...SECONDARY_NAV].map((item) => (
            <button
              key={item.id}
              type="button"
              role="menuitem"
              className={`nav-link-btn ${currentPage === item.id ? 'active' : ''}`}
              onClick={() => handleNavigate(item.id)}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </div>
      )}
    </header>
  );
}
