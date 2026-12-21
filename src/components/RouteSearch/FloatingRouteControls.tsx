import React, { useState, useRef, useEffect } from 'react';
import {
  MapPin, Locate, MousePointer, ArrowUpDown,
  Car, Bike, Bus, Footprints, Clock, Sparkles, X, ChevronDown, ChevronUp,
  Sliders, Check, Minimize2, Maximize2
} from 'lucide-react';
import { INDIA_LOCATIONS } from '../../data/static/indiaGeoData';
import { GeographicLocation } from '../../models/road';
import { VehicleMode } from '../../models/route';
import { OptimizationWeights } from '../../models/algorithm';
import { getCurrentClockTime } from '../../utils/timeUtils';

interface FloatingRouteControlsProps {
  sourceQuery: string;
  setSourceQuery: (val: string) => void;
  destQuery: string;
  setDestQuery: (val: string) => void;
  onSelectSource?: (loc: GeographicLocation) => void;
  onSelectDest?: (loc: GeographicLocation) => void;
  onSwapLocations: () => void;
  onRunOptimization: () => void;
  isOptimizing: boolean;
  errorMsg: string | null;
  vehicleMode: VehicleMode;
  setVehicleMode: (mode: VehicleMode) => void;
  departureTime: string;
  setDepartureTime: (time: string) => void;
  weights: OptimizationWeights;
  setWeights: React.Dispatch<React.SetStateAction<OptimizationWeights>>;
  onUseCurrentLocation?: () => void;
  mapSelectMode?: 'origin' | 'destination' | null;
  setMapSelectMode?: (mode: 'origin' | 'destination' | null) => void;
  onOpenTrafficScenario?: () => void;
}

export default function FloatingRouteControls({
  sourceQuery,
  setSourceQuery,
  destQuery,
  setDestQuery,
  onSelectSource,
  onSelectDest,
  onSwapLocations,
  onRunOptimization,
  isOptimizing,
  errorMsg,
  vehicleMode,
  setVehicleMode,
  departureTime,
  setDepartureTime,
  weights,
  setWeights,
  onUseCurrentLocation,
  mapSelectMode,
  setMapSelectMode,
  onOpenTrafficScenario
}: FloatingRouteControlsProps) {
  const [activeDropdown, setActiveDropdown] = useState<'origin' | 'dest' | 'time' | null>(null);
  const [originSearch, setOriginSearch] = useState('');
  const [destSearch, setDestSearch] = useState('');
  const [isAdvancedOpen, setIsAdvancedOpen] = useState(false);
  const [isMinimized, setIsMinimized] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setActiveDropdown(null);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const filterLocations = (query: string) => {
    if (!query || query.trim().length === 0) {
      return INDIA_LOCATIONS.slice(0, 8);
    }
    const q = query.toLowerCase().trim();
    return INDIA_LOCATIONS.filter(
      (l) =>
        l.shortName.toLowerCase().includes(q) ||
        l.name.toLowerCase().includes(q) ||
        l.keywords.some((k) => k.toLowerCase().includes(q))
    ).slice(0, 8);
  };

  const originSuggestions = filterLocations(originSearch || sourceQuery);
  const destSuggestions = filterLocations(destSearch || destQuery);

  const currentVehicle: 'car' | 'bike' | 'bus' | 'walk' =
    vehicleMode === 'car'
      ? 'car'
      : vehicleMode === 'bus'
        ? 'bus'
        : vehicleMode === 'walk'
          ? 'walk'
          : 'bike';

  const handleSetQuickTime = (type: 'now' | '15' | '30' | '60') => {
    if (type === 'now') {
      setDepartureTime(getCurrentClockTime());
    } else {
      const mins = parseInt(type, 10);
      setDepartureTime(getCurrentClockTime(new Date(Date.now() + mins * 60000)));
    }
    setActiveDropdown(null);
  };

  const applyPreset = (preset: 'balanced' | 'fastest' | 'eco') => {
    if (preset === 'balanced') {
      setWeights({ timeWeight: 0.35, congestionWeight: 0.30, distanceWeight: 0.15, fuelWeight: 0.10, emissionsWeight: 0.10 });
    } else if (preset === 'fastest') {
      setWeights({ timeWeight: 0.55, congestionWeight: 0.25, distanceWeight: 0.10, fuelWeight: 0.05, emissionsWeight: 0.05 });
    } else {
      setWeights({ timeWeight: 0.15, congestionWeight: 0.20, distanceWeight: 0.15, fuelWeight: 0.25, emissionsWeight: 0.25 });
    }
  };

  if (isMinimized) {
    return (
      <div className="floating-route-controls" ref={containerRef} style={{ width: 'auto', padding: '0.45rem 0.7rem' }}>
        <div className="floating-controls-header">
          <button
            type="button"
            className="floating-controls-title"
            style={{ background: 'transparent', border: 'none', cursor: 'pointer', padding: 0 }}
            onClick={() => setIsMinimized(false)}
          >
            <MapPin size={14} color="#00D9FF" />
            <span>{sourceQuery || 'Origin'} → {destQuery || 'Destination'}</span>
          </button>
          <button
            type="button"
            className="floating-controls-collapse-btn"
            onClick={() => setIsMinimized(false)}
            title="Expand Route Controls"
            aria-label="Expand Route Controls"
          >
            <Maximize2 size={13} />
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="floating-route-controls" ref={containerRef} aria-label="Route Controls">
      <div className="floating-controls-header">
        <div className="floating-controls-title">
          <MapPin size={14} color="#00D9FF" />
          <span>Route Planner</span>
        </div>
        <button
          type="button"
          className="floating-controls-collapse-btn"
          onClick={() => setIsMinimized(true)}
          title="Minimize Route Controls"
          aria-label="Minimize Route Controls"
        >
          <Minimize2 size={13} />
        </button>
      </div>

      <div className="route-input-stack">
        <div className="route-field-box">
          <span className="route-dot origin" title="Origin" />
          <input
            type="text"
            className="route-text-input"
            aria-label="Origin location"
            value={sourceQuery}
            onChange={(e) => {
              setSourceQuery(e.target.value);
              setOriginSearch(e.target.value);
            }}
            onFocus={() => {
              setActiveDropdown('origin');
              setOriginSearch('');
            }}
            placeholder="Origin (e.g. Gachibowli)"
          />
          {onUseCurrentLocation && (
            <button
              type="button"
              className="route-inline-btn"
              onClick={onUseCurrentLocation}
              title="Use your live GPS location as the route origin"
              aria-label="Use live location as origin"
              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.25rem', width: 'auto', padding: '0 0.35rem' }}
            >
              <Locate size={13} />
              <span style={{ fontSize: '0.68rem', whiteSpace: 'nowrap' }}>Live</span>
            </button>
          )}
          {setMapSelectMode && (
            <button
              type="button"
              className={`route-inline-btn ${mapSelectMode === 'origin' ? 'active' : ''}`}
              onClick={() => setMapSelectMode(mapSelectMode === 'origin' ? null : 'origin')}
              title="Pick Origin on Map"
              aria-label="Pick Origin on Map"
            >
              <MousePointer size={13} />
            </button>
          )}
          {sourceQuery && (
            <button
              type="button"
              className="route-inline-btn"
              onClick={() => setSourceQuery('')}
              title="Clear origin"
              aria-label="Clear origin"
            >
              <X size={13} />
            </button>
          )}

          {activeDropdown === 'origin' && (
            <div className="route-suggestions-menu">
              {originSuggestions.map((loc) => (
                <button
                  key={loc.id}
                  type="button"
                  className="route-suggestion-row"
                  onMouseDown={() => {
                    setSourceQuery(loc.shortName);
                    if (onSelectSource) onSelectSource(loc);
                    setActiveDropdown(null);
                  }}
                >
                  <MapPin size={13} color="#18C98B" style={{ flexShrink: 0 }} />
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 600 }}>{loc.shortName}</div>
                    <div className="route-suggestion-sub">{loc.name}</div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        <button
          type="button"
          className="route-swap-floating-btn"
          onClick={onSwapLocations}
          title="Swap Origin and Destination"
          aria-label="Swap Locations"
        >
          <ArrowUpDown size={12} />
        </button>

        <div className="route-field-box">
          <span className="route-dot dest" title="Destination" />
          <input
            type="text"
            className="route-text-input"
            aria-label="Destination location"
            value={destQuery}
            onChange={(e) => {
              setDestQuery(e.target.value);
              setDestSearch(e.target.value);
            }}
            onFocus={() => {
              setActiveDropdown('dest');
              setDestSearch('');
            }}
            placeholder="Destination (e.g. Secunderabad)"
          />
          {setMapSelectMode && (
            <button
              type="button"
              className={`route-inline-btn ${mapSelectMode === 'destination' ? 'active' : ''}`}
              onClick={() => setMapSelectMode(mapSelectMode === 'destination' ? null : 'destination')}
              title="Pick Destination on Map"
              aria-label="Pick Destination on Map"
            >
              <MousePointer size={13} />
            </button>
          )}
          {destQuery && (
            <button
              type="button"
              className="route-inline-btn"
              onClick={() => setDestQuery('')}
              title="Clear destination"
              aria-label="Clear destination"
            >
              <X size={13} />
            </button>
          )}

          {activeDropdown === 'dest' && (
            <div className="route-suggestions-menu">
              {destSuggestions.map((loc) => (
                <button
                  key={loc.id}
                  type="button"
                  className="route-suggestion-row"
                  onMouseDown={() => {
                    setDestQuery(loc.shortName);
                    if (onSelectDest) onSelectDest(loc);
                    setActiveDropdown(null);
                  }}
                >
                  <MapPin size={13} color="#FF5263" style={{ flexShrink: 0 }} />
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontWeight: 600 }}>{loc.shortName}</div>
                    <div className="route-suggestion-sub">{loc.name}</div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="vehicle-segment-row" role="group" aria-label="Vehicle type">
        <button
          type="button"
          className={`vehicle-chip-btn ${currentVehicle === 'car' ? 'active' : ''}`}
          onClick={() => setVehicleMode('car')}
        >
          <Car size={14} />
          <span>Car</span>
        </button>
        <button
          type="button"
          className={`vehicle-chip-btn ${currentVehicle === 'bike' ? 'active' : ''}`}
          onClick={() => setVehicleMode('bike')}
        >
          <Bike size={14} />
          <span>Bike</span>
        </button>
        <button
          type="button"
          className={`vehicle-chip-btn ${currentVehicle === 'bus' ? 'active' : ''}`}
          onClick={() => setVehicleMode('bus')}
        >
          <Bus size={14} />
          <span>Bus</span>
        </button>
        <button
          type="button"
          className={`vehicle-chip-btn ${currentVehicle === 'walk' ? 'active' : ''}`}
          onClick={() => setVehicleMode('walk')}
        >
          <Footprints size={14} />
          <span>Walk</span>
        </button>
      </div>

      <div className="controls-action-row">
        <div className="departure-compact-wrap">
          <button
            type="button"
            className="departure-compact-btn"
            onClick={() => setActiveDropdown(activeDropdown === 'time' ? null : 'time')}
            title="Departure Time"
          >
            <Clock size={13} color="#94A3B8" />
            <span>{departureTime || getCurrentClockTime()}</span>
            <ChevronDown size={12} color="#94A3B8" />
          </button>

          {activeDropdown === 'time' && (
            <div className="route-suggestions-menu" style={{ width: '210px' }}>
              <button type="button" className="route-suggestion-row" onClick={() => handleSetQuickTime('now')}>
                <span>Leave Now</span>
              </button>
              <button type="button" className="route-suggestion-row" onClick={() => handleSetQuickTime('15')}>
                <span>In 15 minutes</span>
              </button>
              <button type="button" className="route-suggestion-row" onClick={() => handleSetQuickTime('30')}>
                <span>In 30 minutes</span>
              </button>
              <button type="button" className="route-suggestion-row" onClick={() => handleSetQuickTime('60')}>
                <span>In 1 hour</span>
              </button>
              <div style={{ display: 'flex', gap: '4px', padding: '0.35rem 0.25rem 0.15rem' }}>
                <input
                  type="text"
                  value={departureTime}
                  onChange={(e) => setDepartureTime(e.target.value)}
                  placeholder="e.g. 05:30 PM"
                  style={{
                    flex: 1,
                    background: '#07111F',
                    border: '1px solid rgba(148,163,184,0.2)',
                    borderRadius: '6px',
                    color: '#F1F5F9',
                    padding: '0.25rem 0.45rem',
                    fontSize: '0.74rem'
                  }}
                />
                <button
                  type="button"
                  onClick={() => setActiveDropdown(null)}
                  style={{
                    background: '#00D9FF',
                    color: '#07111F',
                    border: 'none',
                    borderRadius: '6px',
                    padding: '0 0.45rem',
                    cursor: 'pointer'
                  }}
                >
                  <Check size={12} />
                </button>
              </div>
            </div>
          )}
        </div>

        <button
          type="button"
          className="find-routes-primary-btn"
          onClick={onRunOptimization}
          disabled={isOptimizing}
        >
          <Sparkles size={14} />
          <span>{isOptimizing ? 'Optimizing...' : 'Find Routes'}</span>
        </button>
      </div>

      {errorMsg && (
        <div className="workspace-error-banner" role="alert">
          {errorMsg}
        </div>
      )}

      <div>
        <button
          type="button"
          className="advanced-toggle-btn"
          onClick={() => setIsAdvancedOpen((prev) => !prev)}
          aria-expanded={isAdvancedOpen}
        >
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
            <Sliders size={12} color="#9270FF" />
            <span>Advanced Optimization &amp; Traffic</span>
          </span>
          {isAdvancedOpen ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
        </button>

        {isAdvancedOpen && (
          <div className="advanced-drawer-body" style={{ marginTop: '0.4rem' }}>
            <div style={{ display: 'flex', gap: '0.35rem' }}>
              <button type="button" className="vehicle-chip-btn" style={{ flex: 1, padding: '0.28rem' }} onClick={() => applyPreset('balanced')}>
                Balanced
              </button>
              <button type="button" className="vehicle-chip-btn" style={{ flex: 1, padding: '0.28rem' }} onClick={() => applyPreset('fastest')}>
                Fastest
              </button>
              <button type="button" className="vehicle-chip-btn" style={{ flex: 1, padding: '0.28rem' }} onClick={() => applyPreset('eco')}>
                Eco
              </button>
            </div>

            <label className="weight-slider-row">
              <span>Time ({Math.round(weights.timeWeight * 100)}%)</span>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={weights.timeWeight}
                onChange={(e) => setWeights((w) => ({ ...w, timeWeight: parseFloat(e.target.value) }))}
              />
            </label>
            <label className="weight-slider-row">
              <span>Congestion ({Math.round(weights.congestionWeight * 100)}%)</span>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={weights.congestionWeight}
                onChange={(e) => setWeights((w) => ({ ...w, congestionWeight: parseFloat(e.target.value) }))}
              />
            </label>
            <label className="weight-slider-row">
              <span>Emissions ({Math.round(weights.emissionsWeight * 100)}%)</span>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={weights.emissionsWeight}
                onChange={(e) => setWeights((w) => ({ ...w, emissionsWeight: parseFloat(e.target.value) }))}
              />
            </label>

            {onOpenTrafficScenario && (
              <button
                type="button"
                className="vehicle-chip-btn"
                style={{ width: '100%', justifyContent: 'center', color: '#00D9FF', borderColor: 'rgba(0,217,255,0.28)' }}
                onClick={onOpenTrafficScenario}
              >
                <Sliders size={12} />
                <span>Traffic Simulation Scenarios</span>
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
