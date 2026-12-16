import React, { useState } from 'react';
import {
  Star, Compass, Navigation, ChevronRight, ChevronDown, ChevronUp, X
} from 'lucide-react';
import { RouteResult, VehicleMode } from '../../models/route';
import { VEHICLE_CONFIGS } from '../../services/routing';
import { getCurrentClockTime, computeArrivalClockTime } from '../../utils/timeUtils';

interface RouteResultsPanelProps {
  recommendedRoute: RouteResult | null;
  alternativeRoutes: RouteResult[];
  activeSelectedRouteKey: string;
  setActiveSelectedRouteKey: (key: string) => void;
  onOpenCompareModal: () => void;
  isOptimizing: boolean;
  onStartNavigation?: () => void;
  isNavigating?: boolean;
  vehicleMode?: VehicleMode;
  departureTime?: string;
  onClose?: () => void;
  isMobileExpanded?: boolean;
  onToggleMobileExpand?: () => void;
}

export default function RouteResultsPanel({
  recommendedRoute,
  alternativeRoutes = [],
  activeSelectedRouteKey,
  setActiveSelectedRouteKey,
  onOpenCompareModal,
  isOptimizing,
  onStartNavigation,
  isNavigating = false,
  vehicleMode = 'car',
  departureTime,
  onClose,
  isMobileExpanded = true,
  onToggleMobileExpand
}: RouteResultsPanelProps) {
  const [isDetailsExpanded, setIsDetailsExpanded] = useState(false);

  if (isOptimizing) {
    return (
      <div className="route-panel-inner" style={{ alignItems: 'center', textAlign: 'center', padding: '2.5rem 1.25rem' }}>
        <Star size={32} className="quantum-pulse" color="#00D9FF" />
        <div style={{ fontWeight: 600, fontSize: '0.95rem', color: '#F1F5F9' }}>
          Optimizing Weighted Multi-Objective Routes...
        </div>
        <div style={{ fontSize: '0.76rem', color: '#94A3B8', lineHeight: 1.45 }}>
          Evaluating multi-objective corridors for {VEHICLE_CONFIGS[vehicleMode].name}.
        </div>
      </div>
    );
  }

  if (!recommendedRoute) {
    return (
      <div className="route-panel-inner" style={{ alignItems: 'center', textAlign: 'center', padding: '2.5rem 1.25rem' }}>
        <Compass size={30} color="#64748B" />
        <div style={{ fontWeight: 600, fontSize: '0.92rem', color: '#CBD5E1' }}>No Route Selected</div>
        <div style={{ fontSize: '0.76rem', color: '#64748B', lineHeight: 1.45 }}>
          Choose origin and destination in the top-left planner, then click <strong>Find Routes</strong>.
        </div>
      </div>
    );
  }

  const activeRoute =
    alternativeRoutes.find((r) => r.algorithm === activeSelectedRouteKey) || recommendedRoute;
  const vehicleConfig = VEHICLE_CONFIGS[activeRoute.vehicleMode || vehicleMode];
  const displayDeparture = activeRoute.departureTime || departureTime || getCurrentClockTime();
  const displayArrival =
    activeRoute.arrivalTime || computeArrivalClockTime(displayDeparture, activeRoute.travelTimeMins);

  const fastest = alternativeRoutes.find((r) => r.algorithm === 'FASTEST') || alternativeRoutes[0] || recommendedRoute;
  const shortest = alternativeRoutes.find((r) => r.algorithm === 'SHORTEST') || alternativeRoutes[1] || recommendedRoute;
  const lessCong = alternativeRoutes.find((r) => r.algorithm === 'LESS_CONGESTION') || alternativeRoutes[2] || recommendedRoute;
  const lowerEm = alternativeRoutes.find((r) => r.algorithm === 'LOWER_EMISSIONS') || alternativeRoutes[3] || recommendedRoute;

  const displayAlternatives = [
    { num: 1, key: fastest.algorithm, title: 'Fastest (Recommended)', route: fastest },
    { num: 2, key: shortest.algorithm, title: 'Shortest', route: shortest },
    { num: 3, key: lessCong.algorithm, title: 'Less Congestion', route: lessCong },
    { num: 4, key: lowerEm.algorithm, title: 'Lower Emissions', route: lowerEm }
  ];

  return (
    <div>
      <div
        className="mobile-sheet-handle-bar"
        onClick={() => onToggleMobileExpand && onToggleMobileExpand()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if ((e.key === 'Enter' || e.key === ' ') && onToggleMobileExpand) onToggleMobileExpand();
        }}
        aria-label="Toggle Mobile Route Summary"
      >
        <div className="mobile-sheet-grabber" />
        <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.78rem' }}>
          <span style={{ fontWeight: 700, color: '#00D9FF' }}>
            {activeRoute.travelTimeMins} min · {activeRoute.distanceKm} km
          </span>
          <span style={{ color: '#94A3B8', display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
            <span>{isMobileExpanded ? 'Collapse' : 'Expand'}</span>
            {isMobileExpanded ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
          </span>
        </div>
      </div>

      <div className="route-panel-inner">
        <div className="route-panel-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', minWidth: 0 }}>
            <span className="algo-badge-cyan">
              <Star size={12} fill="#00D9FF" />
              <span>{activeRoute.algorithmName || 'Quantum-Inspired GA'}</span>
            </span>
          </div>

          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="floating-controls-collapse-btn"
              title="Collapse Panel (Full Map)"
              aria-label="Collapse Recommended Route Panel"
            >
              <X size={14} />
            </button>
          )}
        </div>

        <div className="kpi-quad-grid">
          <div className="kpi-tile">
            <div className="kpi-tile-label">ETA</div>
            <div className="kpi-tile-val">
              {activeRoute.travelTimeMins}
              <span className="kpi-tile-unit">min</span>
            </div>
          </div>

          <div className="kpi-tile">
            <div className="kpi-tile-label">Distance</div>
            <div className="kpi-tile-val">
              {activeRoute.distanceKm}
              <span className="kpi-tile-unit">km</span>
            </div>
          </div>

          <div className="kpi-tile">
            <div className="kpi-tile-label">Fuel (est.)</div>
            <div className="kpi-tile-val">
              {activeRoute.fuelLitres}
              <span className="kpi-tile-unit">L</span>
            </div>
          </div>

          <div className="kpi-tile">
            <div className="kpi-tile-label">CO₂ (est.)</div>
            <div className="kpi-tile-val">
              {activeRoute.co2Kg}
              <span className="kpi-tile-unit">kg</span>
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
          <div className="route-meta-row">
            <span style={{ color: '#94A3B8' }}>Traffic Conditions</span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
              <span style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                color: activeRoute.trafficBadgeColor || '#FFB547',
                fontWeight: 600
              }}>
                <span style={{
                  width: '7px',
                  height: '7px',
                  borderRadius: '50%',
                  background: activeRoute.trafficBadgeColor || '#FFB547'
                }} />
                {activeRoute.trafficLabel || 'Simulated Flow'}
              </span>
              <span className="simulated-badge" style={{ fontSize: '0.6rem', padding: '1px 5px' }}>SIMULATED</span>
            </span>
          </div>

          <div className="route-meta-row">
            <span style={{ color: '#94A3B8' }}>Optimization Score</span>
            <strong className="mono" style={{ color: '#00D9FF' }}>
              {activeRoute.optimizationScore !== undefined ? `${activeRoute.optimizationScore.toFixed(2)} / 1.00` : '—'}
            </strong>
          </div>

          {activeRoute.engineLimitation && (
            <div style={{
              marginTop: '0.2rem',
              padding: '0.5rem 0.65rem',
              borderRadius: '7px',
              background: 'rgba(255, 181, 71, 0.1)',
              border: '1px solid rgba(255, 181, 71, 0.35)',
              color: '#FDE68A',
              fontSize: '0.7rem',
              lineHeight: 1.4
            }}>
              <strong>Routing Profile Notice:</strong> {activeRoute.engineLimitation}
            </div>
          )}
        </div>

        {onStartNavigation && (
          <button
            type="button"
            className={`start-nav-cta-btn ${isNavigating ? 'navigating' : ''}`}
            onClick={onStartNavigation}
          >
            <Navigation size={15} style={{ transform: isNavigating ? 'none' : 'rotate(45deg)' }} />
            <span>{isNavigating ? 'Stop Navigation' : 'Start Navigation'}</span>
          </button>
        )}

        <div>
          <button
            type="button"
            className="advanced-toggle-btn"
            onClick={() => setIsDetailsExpanded((prev) => !prev)}
            aria-expanded={isDetailsExpanded}
          >
            <span>{isDetailsExpanded ? 'Hide Route Details' : 'Detailed Route Information'}</span>
            {isDetailsExpanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
          </button>

          {isDetailsExpanded && (
            <div className="route-details-box" style={{ marginTop: '0.45rem' }}>
              <div className="route-detail-line">
                <span style={{ color: '#94A3B8' }}>Departure Time</span>
                <strong className="mono">{displayDeparture}</strong>
              </div>
              <div className="route-detail-line">
                <span style={{ color: '#94A3B8' }}>Estimated Arrival</span>
                <strong className="mono" style={{ color: '#00D9FF' }}>{displayArrival}</strong>
              </div>
              <div className="route-detail-line">
                <span style={{ color: '#94A3B8' }}>CO₂ Reduction (vs. worst)</span>
                <strong className="mono" style={{ color: '#18C98B' }}>
                  +{activeRoute.co2ReductionPercent ?? 0}%
                </strong>
              </div>
              <div className="route-detail-line">
                <span style={{ color: '#94A3B8' }}>Routing Engine</span>
                <span className="mono" style={{ color: '#9270FF' }}>
                  {activeRoute.routingEngine === 'stadia' ? 'Stadia Maps Valhalla' : 'OpenStreetMap OSRM'}
                </span>
              </div>
              <div className="route-detail-line">
                <span style={{ color: '#94A3B8' }}>Vehicle Profile</span>
                <span>{vehicleConfig.name}</span>
              </div>
              <div className="route-detail-line">
                <span style={{ color: '#94A3B8' }}>Peak V/C Ratio</span>
                <strong className="mono">{(activeRoute.maxVcRatio ?? 0).toFixed(2)}</strong>
              </div>
              <div className="route-detail-line">
                <span style={{ color: '#94A3B8' }}>Turn Maneuvers</span>
                <strong className="mono">{activeRoute.maneuvers?.length ?? 0} steps</strong>
              </div>
            </div>
          )}
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.78rem', fontWeight: 600, color: '#CBD5E1' }}>
              Alternative Routes
            </span>
            <button
              type="button"
              onClick={onOpenCompareModal}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#00D9FF',
                fontSize: '0.73rem',
                fontWeight: 600,
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '2px'
              }}
            >
              <span>Compare All</span>
              <ChevronRight size={13} />
            </button>
          </div>

          <div className="alt-routes-list">
            {displayAlternatives.map((alt) => {
              const isSelected =
                activeSelectedRouteKey === alt.key ||
                (alt.key === 'FASTEST' && activeSelectedRouteKey === 'QGA');

              return (
                <button
                  key={alt.key}
                  type="button"
                  className={`alt-route-item ${isSelected ? 'selected' : ''}`}
                  onClick={() => setActiveSelectedRouteKey(alt.key)}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <span style={{
                      width: '18px',
                      height: '18px',
                      borderRadius: '50%',
                      background: isSelected ? '#00D9FF' : 'rgba(148, 163, 184, 0.2)',
                      color: isSelected ? '#07111F' : '#CBD5E1',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontSize: '0.66rem',
                      fontWeight: 700
                    }}>
                      {alt.num}
                    </span>
                    <span style={{ fontSize: '0.76rem', fontWeight: isSelected ? 600 : 500 }}>
                      {alt.title}
                    </span>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.73rem' }}>
                    <span className="mono" style={{ color: '#00D9FF', fontWeight: 600 }}>
                      {alt.route.travelTimeMins}m
                    </span>
                    <span className="mono" style={{ color: '#94A3B8' }}>
                      {alt.route.distanceKm}km
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
