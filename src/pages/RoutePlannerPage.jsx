import { useEffect, useMemo, useRef, useState } from 'react';
import { CircleMarker, Polyline, Tooltip } from 'react-leaflet';
import {
  ArrowUpDown,
  ChevronDown,
  ChevronUp,
  Crosshair,
  MapPin,
  Navigation,
} from 'lucide-react';
import OsmMapBase, {
  FitBounds,
  IncidentMarker,
  MapClickHandler,
  RecenterMap,
} from '../components/map/OsmMapBase.jsx';
import PlaceSearchInput from '../components/planner/PlaceSearchInput.jsx';
import DataBadge from '../components/common/DataBadge.jsx';
import SourceTag from '../components/common/SourceTag.jsx';
import { computeAlternatives } from '../api/client.js';
import { useGpsTracker } from '../hooks/useGpsTracker.js';
import { useLiveTraffic } from '../hooks/liveTrafficContext.js';
import { CONGESTION_BANDS, HYDERABAD_CENTER, VEHICLE_MODES } from '../lib/constants.js';
import { formatDistanceKm, formatDurationMinutes } from '../lib/formatters.js';
import { formatCo2Kg } from '../lib/dataHelpers.js';
import { distanceBetweenPointsMeters, getActiveStepIndex, getRouteProgress } from '../lib/navigation.js';

const PRIORITY_OPTIONS = [
  { id: 'fastest', label: 'Fastest' },
  { id: 'balanced', label: 'Balanced' },
  { id: 'low_congestion', label: 'Low congestion' },
  { id: 'shortest', label: 'Shortest' },
  { id: 'eco', label: 'Eco (CO₂)' },
];

const DEFAULT_ORIGIN = {
  id: 'hub:gachibowli',
  short_name: 'Gachibowli',
  name: 'Gachibowli, Hyderabad',
  lat: 17.4401,
  lng: 78.3489,
  source: 'hyderabad_hubs_local',
};

const DEFAULT_DEST = {
  id: 'hub:secunderabad',
  short_name: 'Secunderabad',
  name: 'Secunderabad Junction, Hyderabad',
  lat: 17.4399,
  lng: 78.4983,
  source: 'hyderabad_hubs_local',
};

export default function RoutePlannerPage() {
  const live = useLiveTraffic();
  const gps = useGpsTracker();
  const [isNavigating, setIsNavigating] = useState(false);
  const navigationOwnsGpsRef = useRef(false);
  const [gpsOriginPending, setGpsOriginPending] = useState(false);

  const [origin, setOrigin] = useState(DEFAULT_ORIGIN);
  const [destination, setDestination] = useState(DEFAULT_DEST);
  const [mode, setMode] = useState('car');
  const [priority, setPriority] = useState('fastest');
  const [preferLocalGraph, setPreferLocalGraph] = useState(false);

  // Layer visibility toggles
  const [showTrafficFlow, setShowTrafficFlow] = useState(true);
  const [showIncidents, setShowIncidents] = useState(true);
  const [showAlternatives, setShowAlternatives] = useState(true);
  const [stepsOpen, setStepsOpen] = useState(false);

  const [pickTarget, setPickTarget] = useState(null);
  const [controlsOpen, setControlsOpen] = useState(true);
  const [resultsOpen, setResultsOpen] = useState(true);

  const [routeData, setRouteData] = useState(null);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const useLiveLocationAsOrigin = () => {
    setError(null);
    if (gps.position) {
      setOrigin({
        id: 'current-gps-origin',
        short_name: 'Your live location',
        name: `Your live location (±${Math.round(gps.position.accuracyM || 0)} m)`,
        lat: gps.position.lat,
        lng: gps.position.lng,
        source: 'browser_gps',
      });
      return;
    }
    setGpsOriginPending(true);
    if (!gps.tracking) gps.start();
  };

  useEffect(() => {
    if (gpsOriginPending && gps.position) {
      setOrigin({
        id: 'current-gps-origin',
        short_name: 'Your live location',
        name: `Your live location (±${Math.round(gps.position.accuracyM || 0)} m)`,
        lat: gps.position.lat,
        lng: gps.position.lng,
        source: 'browser_gps',
      });
      setGpsOriginPending(false);
    } else if (gpsOriginPending && gps.error) {
      setGpsOriginPending(false);
      setError(`Could not use live location: ${gps.error}`);
    }
  }, [gps.error, gps.position, gpsOriginPending]);

  const stopNavigation = () => {
    setIsNavigating(false);
    if (navigationOwnsGpsRef.current) gps.stop();
    navigationOwnsGpsRef.current = false;
  };

  const handleToggleNavigation = () => {
    if (isNavigating) {
      stopNavigation();
      return;
    }

    if (!selectedRoute || selectedRoute.geometry?.length < 2) {
      setError('Calculate a route before starting navigation.');
      return;
    }

    setError(null);
    setIsNavigating(true);
    setStepsOpen(true);
    navigationOwnsGpsRef.current = !gps.tracking;
    if (!gps.tracking) gps.start();
  };

  const handleFindRoutes = async (event) => {
    if (event) event.preventDefault();
    if (!origin || !destination) {
      setError('Select both an origin and a destination.');
      return;
    }
    if (isNavigating) stopNavigation();
    setLoading(true);
    setError(null);
    try {
      const res = await computeAlternatives({
        origin: { lat: origin.lat, lng: origin.lng },
        destination: { lat: destination.lat, lng: destination.lng },
        origin_label: origin.short_name || origin.name,
        destination_label: destination.short_name || destination.name,
        mode,
        priority,
        max_alternatives: 2,
        prefer_local_graph: preferLocalGraph,
      });
      setRouteData(res);
      setSelectedIndex(0);
      setResultsOpen(true);
    } catch (err) {
      setError(err.message || 'Unable to compute routes.');
    } finally {
      setLoading(false);
    }
  };

  const handleMapClick = (latlng) => {
    if (!pickTarget) return;
    const picked = {
      id: `pin:${latlng.lat.toFixed(5)},${latlng.lng.toFixed(5)}`,
      short_name: `${latlng.lat.toFixed(4)}, ${latlng.lng.toFixed(4)}`,
      name: `Pinned point (${latlng.lat.toFixed(5)}, ${latlng.lng.toFixed(5)})`,
      lat: latlng.lat,
      lng: latlng.lng,
      source: 'map_pin',
    };
    if (pickTarget === 'origin') setOrigin(picked);
    if (pickTarget === 'destination') setDestination(picked);
    setPickTarget(null);
  };

  const handleSwap = () => {
    setOrigin(destination);
    setDestination(origin);
  };

  const routes = routeData?.routes || [];
  const selectedRoute = routes[selectedIndex] || routes[0] || null;
  const flowSegments = live.data?.flow_segments || [];
  const liveIncidents = live.data?.live_incidents || [];
  const modelledIncidents = live.data?.modelled_incidents || [];
  const navigationProgress = useMemo(
    () =>
      isNavigating && gps.position
        ? getRouteProgress(gps.position, selectedRoute?.geometry)
        : null,
    [gps.position, isNavigating, selectedRoute]
  );
  const activeStepIndex = navigationProgress
    ? getActiveStepIndex(selectedRoute?.steps, navigationProgress.distanceAlongKm)
    : -1;
  const activeStep = activeStepIndex >= 0 ? selectedRoute?.steps?.[activeStepIndex] : null;
  const isOffRoute =
    navigationProgress &&
    navigationProgress.distanceFromRouteM > Math.max(75, (gps.position?.accuracyM || 0) * 2);
  const hasArrived =
    navigationProgress &&
    selectedRoute?.geometry?.length > 0 &&
    distanceBetweenPointsMeters(
      gps.position,
      {
        lat: selectedRoute.geometry[selectedRoute.geometry.length - 1][0],
        lng: selectedRoute.geometry[selectedRoute.geometry.length - 1][1],
      }
    ) < 30;

  const fitPositions = useMemo(() => {
    if (selectedRoute?.geometry?.length >= 2) return selectedRoute.geometry;
    const pts = [];
    if (origin) pts.push([origin.lat, origin.lng]);
    if (destination) pts.push([destination.lat, destination.lng]);
    return pts;
  }, [selectedRoute, origin, destination]);

  return (
    <div className="relative h-[calc(100vh-56px)] w-full">
      <OsmMapBase center={HYDERABAD_CENTER} zoom={12} className="h-full w-full" preferCanvas>
        <MapClickHandler onClick={handleMapClick} />
        <FitBounds positions={fitPositions} />
        {gps.tracking && gps.position && (
          <RecenterMap center={[gps.position.lat, gps.position.lng]} zoom={14} />
        )}

        {/* Optional live TomTom flow corridor overlay */}
        {showTrafficFlow && mode !== 'walk' &&
          flowSegments.map((seg) => (
            <Polyline
              key={`flow-${seg.id}`}
              positions={seg.coordinates}
              pathOptions={{ color: seg.color, weight: 3.5, opacity: 0.55 }}
            >
              <Tooltip sticky>
                <span className="font-sans text-[12px]">
                  {seg.name}: {seg.current_speed_kmh} / {seg.free_flow_speed_kmh} km/h (LIVE)
                </span>
              </Tooltip>
            </Polyline>
          ))}

        {/* Unselected alternative routes */}
        {showAlternatives &&
          routes.map((route, idx) => {
            if (idx === selectedIndex) return null;
            return (
              <Polyline
                key={route.id}
                positions={route.geometry}
                pathOptions={{ color: '#64748B', weight: 4.5, opacity: 0.78 }}
                eventHandlers={{ click: () => setSelectedIndex(idx) }}
              >
                <Tooltip sticky>
                  {route.label}: {formatDurationMinutes(route.duration_min)} ·{' '}
                  {formatDistanceKm(route.distance_km)}
                </Tooltip>
              </Polyline>
            );
          })}

        {/* Selected route with segment congestion overlay */}
        {selectedRoute && (
          <>
            <Polyline
              positions={selectedRoute.geometry}
              pathOptions={{ color: '#1A73E8', weight: showTrafficFlow && mode !== 'walk' ? 8.5 : 5.5, opacity: 0.92 }}
            />
            {showTrafficFlow && mode !== 'walk' &&
              selectedRoute.segments.map((seg, idx) => (
                <Polyline
                  key={`${selectedRoute.id}-seg-${idx}`}
                  positions={seg.coordinates}
                  pathOptions={{ color: seg.color, weight: 4.5, opacity: 0.95 }}
                >
                  <Tooltip sticky>
                    <span className="font-sans text-[12px]">
                      {seg.road_name || 'Route segment'} · {seg.state} ({seg.source})
                    </span>
                  </Tooltip>
                </Polyline>
              ))}
          </>
        )}

        {origin && (
          <CircleMarker
            center={[origin.lat, origin.lng]}
            radius={7}
            pathOptions={{ color: '#FFFFFF', weight: 2, fillColor: '#1A73E8', fillOpacity: 1 }}
          >
            <Tooltip>Origin: {origin.short_name}</Tooltip>
          </CircleMarker>
        )}

        {destination && (
          <CircleMarker
            center={[destination.lat, destination.lng]}
            radius={7}
            pathOptions={{ color: '#FFFFFF', weight: 2, fillColor: '#1F2937', fillOpacity: 1 }}
          >
            <Tooltip>Destination: {destination.short_name}</Tooltip>
          </CircleMarker>
        )}

        {gps.position && (
          <CircleMarker
            center={[gps.position.lat, gps.position.lng]}
            radius={6}
            pathOptions={{ color: '#FFFFFF', weight: 2, fillColor: '#0F766E', fillOpacity: 1 }}
          >
            <Tooltip>GPS position (±{Math.round(gps.position.accuracyM || 0)} m)</Tooltip>
          </CircleMarker>
        )}

        {showIncidents &&
          liveIncidents.slice(0, 40).map((inc) => (
            <IncidentMarker
              key={`live-${inc.id}`}
              incident={{
                id: inc.id,
                lat: inc.lat,
                lng: inc.lng,
                label: `[LIVE] ${inc.category}: ${inc.label}`,
                road_name: inc.road_name,
                capacity_multiplier: inc.is_closure ? 0 : 0.5,
              }}
            />
          ))}

        {showIncidents &&
          modelledIncidents.map((inc) => (
            <IncidentMarker key={`mod-${inc.id}`} incident={inc} />
          ))}
      </OsmMapBase>

      {/* Top-left floating route controls panel */}
      <div className="absolute top-3 left-3 z-[1000] max-h-[calc(100%-24px)] w-[348px] max-w-[calc(100vw-24px)] overflow-y-auto rounded-panel border border-border bg-surface shadow-sm">
        <div className="flex items-center justify-between gap-2 border-b border-border px-3.5 py-2.5">
          <div className="min-w-0">
            <h1 className="text-[15px] font-semibold leading-tight text-ink">Route Planner</h1>
            <p className="truncate text-[11px] text-muted">
              {mode === 'walk'
                ? 'Pedestrian routing; vehicle traffic delays are not applied'
                : routeData?.live_traffic_applied
                ? 'TomTom live traffic-aware routing'
                : 'Uses TomTom live traffic when available'}
            </p>
          </div>
          <button
            type="button"
            aria-label={controlsOpen ? 'Collapse route controls' : 'Expand route controls'}
            onClick={() => setControlsOpen((o) => !o)}
            className="shrink-0 rounded-control border border-border p-1 text-muted hover:bg-page hover:text-ink"
          >
            {controlsOpen ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>
        </div>

        {controlsOpen && (
          <form onSubmit={handleFindRoutes} className="space-y-3 p-3.5">
            <div className="space-y-2.5">
              <PlaceSearchInput
                label="Origin"
                placeholder="Search hub or address..."
                value={origin}
                onSelect={setOrigin}
                onClear={() => setOrigin(null)}
              />

              {/* Spaced controls — fixes previous concatenated "Pin originPin dest" defect */}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={useLiveLocationAsOrigin}
                    aria-label="Use live location as origin"
                    title="Use your device's live location as the route origin"
                    className="inline-flex items-center gap-1 rounded-control border border-border bg-surface px-2 py-1 text-[11px] font-medium text-muted hover:bg-page hover:text-ink whitespace-nowrap"
                  >
                    <Crosshair size={11} />
                    {gpsOriginPending ? 'Getting location…' : 'Live location'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setPickTarget((t) => (t === 'origin' ? null : 'origin'))}
                    className={`inline-flex items-center gap-1 rounded-control border px-2 py-1 text-[11px] font-medium whitespace-nowrap ${
                      pickTarget === 'origin'
                        ? 'border-accent bg-accent-soft text-accent'
                        : 'border-border bg-surface text-muted hover:bg-page hover:text-ink'
                    }`}
                  >
                    <MapPin size={11} />
                    {pickTarget === 'origin' ? 'Click map…' : 'Origin pin'}
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setPickTarget((t) => (t === 'destination' ? null : 'destination'))
                    }
                    className={`inline-flex items-center gap-1 rounded-control border px-2 py-1 text-[11px] font-medium whitespace-nowrap ${
                      pickTarget === 'destination'
                        ? 'border-accent bg-accent-soft text-accent'
                        : 'border-border bg-surface text-muted hover:bg-page hover:text-ink'
                    }`}
                  >
                    <MapPin size={11} />
                    {pickTarget === 'destination' ? 'Click map…' : 'Dest pin'}
                  </button>
                </div>

                <button
                  type="button"
                  onClick={handleSwap}
                  aria-label="Swap origin and destination"
                  className="inline-flex items-center gap-1 rounded-control border border-border bg-surface px-2 py-1 text-[11px] font-medium text-muted hover:bg-page hover:text-ink whitespace-nowrap"
                >
                  <ArrowUpDown size={11} />
                  <span>Swap</span>
                </button>
              </div>

              <PlaceSearchInput
                label="Destination"
                placeholder="Search hub or address..."
                value={destination}
                onSelect={setDestination}
                onClear={() => setDestination(null)}
              />
            </div>

            <div>
              <span className="mb-1 block text-[12px] font-medium text-muted">Vehicle mode</span>
              <div className="grid grid-cols-4 gap-2">
                {VEHICLE_MODES.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => {
                      setMode(m.id);
                      if (m.id === 'walk') setPreferLocalGraph(false);
                    }}
                    disabled={isNavigating}
                    aria-pressed={mode === m.id}
                    className={`rounded-control border py-1.5 text-[12px] font-medium transition-colors ${
                      mode === m.id
                        ? 'border-accent bg-accent-soft text-accent'
                        : 'border-border bg-surface text-muted hover:bg-page hover:text-ink'
                    } disabled:cursor-not-allowed disabled:opacity-50`}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label
                htmlFor="planner-priority-select"
                className="mb-1 block text-[12px] font-medium text-muted"
              >
                Optimization priority
              </label>
              <select
                id="planner-priority-select"
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                disabled={isNavigating}
                className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] text-ink disabled:cursor-not-allowed disabled:opacity-50"
              >
                {PRIORITY_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <label className="flex items-center gap-2 text-[12px] text-muted">
              <input
                type="checkbox"
                checked={preferLocalGraph}
                onChange={(e) => setPreferLocalGraph(e.target.checked)}
                disabled={mode === 'walk' || isNavigating}
                className="rounded border-border accent-accent"
              />
              Use local Hyderabad graph only (offline){mode === 'walk' ? ' — unavailable for Walk' : ''}
            </label>

            {/* Distinct spaced action buttons — fixes previous concatenated "Find routesGPS" defect */}
            <div className="flex items-center gap-2.5 pt-0.5">
              <button
                type="submit"
                disabled={loading}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-control bg-accent px-3 py-2 text-[13px] font-medium text-white hover:bg-accent-hover disabled:opacity-60 whitespace-nowrap"
              >
                <Navigation size={14} />
                <span>{loading ? 'Routing…' : 'Find routes'}</span>
              </button>
              <button
                type="button"
                onClick={gps.tracking ? gps.stop : gps.start}
                aria-pressed={gps.tracking}
                className={`inline-flex shrink-0 items-center justify-center gap-1.5 rounded-control border px-3 py-2 text-[12px] font-medium whitespace-nowrap ${
                  gps.tracking
                    ? 'border-[#0F766E] bg-[#F0FDFA] text-[#0F766E] dark:bg-[#042F2E] dark:text-[#2DD4BF]'
                    : 'border-border bg-surface text-ink hover:bg-page'
                }`}
              >
                <Crosshair size={14} />
                <span>{gps.tracking ? 'Stop GPS' : 'GPS'}</span>
              </button>
            </div>

            {/* Map layer toggles */}
            <div className="border-t border-border pt-2.5">
              <p className="mb-1.5 text-[11px] font-medium text-muted">Map layers</p>
              <div className="grid grid-cols-2 gap-1.5 text-[12px] text-ink">
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={showTrafficFlow}
                    onChange={(e) => setShowTrafficFlow(e.target.checked)}
                    disabled={mode === 'walk'}
                    className="accent-accent"
                  />
                  Traffic flow{mode === 'walk' ? ' (vehicle data)' : ''}
                </label>
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={showIncidents}
                    onChange={(e) => setShowIncidents(e.target.checked)}
                    className="accent-accent"
                  />
                  Incidents
                </label>
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={showAlternatives}
                    onChange={(e) => setShowAlternatives(e.target.checked)}
                    className="accent-accent"
                  />
                  Alternatives
                </label>
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={stepsOpen}
                    onChange={(e) => setStepsOpen(e.target.checked)}
                    className="accent-accent"
                  />
                  Directions
                </label>
              </div>
            </div>

            {gps.error && <p role="alert" className="text-[12px] text-[#B91C1C] dark:text-[#F87171]">GPS: {gps.error}</p>}
            {error && (
              <p
                role="alert"
                className="rounded-control border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-1.5 text-[12px] text-[#B91C1C] dark:border-[#991B1B] dark:bg-[#450A0A] dark:text-[#FCA5A5]"
              >
                {error}
              </p>
            )}
          </form>
        )}
      </div>

      {/* Top-right floating comparison, explainability & turn-by-turn panel */}
      {routeData && routes.length > 0 && (
        <div className="absolute top-3 right-3 z-[1000] max-h-[calc(100%-24px)] w-[380px] max-w-[calc(100vw-24px)] overflow-y-auto rounded-panel border border-border bg-surface shadow-sm">
          <div className="flex items-center justify-between gap-2 border-b border-border px-3.5 py-2.5">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <p className="text-[13px] font-semibold text-ink">
                  {routes.length} {routes.length === 1 ? 'route' : 'routes'}
                </p>
                <SourceTag source={routeData.live_traffic_applied ? 'LIVE' : 'MODELLED'} />
              </div>
              <p className="truncate text-[11px] text-muted">{routeData.attribution}</p>
            </div>
            <button
              type="button"
              aria-label={resultsOpen ? 'Collapse route comparison' : 'Expand route comparison'}
              onClick={() => setResultsOpen((o) => !o)}
              className="rounded-control border border-border p-1 text-muted hover:bg-page hover:text-ink"
            >
              {resultsOpen ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
            </button>
          </div>

          {resultsOpen && (
            <div className="space-y-3 p-3.5">
              <div className="flex flex-wrap items-center gap-2">
                <DataBadge tone="accent">{selectedRoute?.provider}</DataBadge>
                <DataBadge>{selectedRoute?.costing_used}</DataBadge>
                <span className="text-[11px] text-muted">
                  Score: <strong className="text-ink">{selectedRoute?.optimization_score}/100</strong>
                </span>
              </div>

              {selectedRoute?.selection_reason && (
                <div className="rounded-control border border-accent-border bg-accent-soft px-3 py-2 text-[12px] text-ink">
                  <p className="font-semibold text-accent mb-0.5">
                    {selectedRoute.recommended ? 'Why this route was recommended' : 'Route comparison'}
                  </p>
                  <p className="leading-snug">{selectedRoute.selection_reason}</p>
                </div>
              )}

              {selectedRoute?.costing_note && (
                <p className="text-[11px] text-muted">{selectedRoute.costing_note}</p>
              )}

              {selectedRoute?.warnings?.length > 0 && (
                <div className="rounded-control border border-[#FDE68A] bg-[#FFFBEB] px-2.5 py-1.5 text-[11px] text-[#92400E] dark:border-[#854D0E] dark:bg-[#422006]/60 dark:text-[#FDE68A]">
                  {selectedRoute.warnings.join(' ')}
                </div>
              )}

              <div className="overflow-x-auto rounded-control border border-border">
                <table className="w-full text-left text-[12px]">
                  <thead className="border-b border-border bg-surface-muted text-[11px] font-medium text-muted">
                    <tr>
                      <th className="px-2.5 py-1.5">Route</th>
                      <th className="px-2 py-1.5">ETA</th>
                      <th className="px-2 py-1.5">Delay</th>
                      <th className="px-2 py-1.5">Dist</th>
                      <th className="px-2 py-1.5">Inc.</th>
                      <th className="px-2 py-1.5">CO₂</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {routes.map((r, idx) => {
                      const active = idx === selectedIndex;
                      return (
                        <tr
                          key={r.id}
                          onClick={() => {
                            if (!isNavigating) setSelectedIndex(idx);
                          }}
                          className={`${isNavigating ? 'cursor-default' : 'cursor-pointer'} ${
                            active ? 'bg-accent-soft' : 'hover:bg-page'
                          }`}
                        >
                          <td className="px-2.5 py-2 font-medium text-ink">
                            {r.recommended ? 'Best' : `Alt ${idx}`}
                          </td>
                          <td className="px-2 py-2 tabular-nums">
                            {formatDurationMinutes(r.duration_min)}
                          </td>
                          <td className="px-2 py-2 tabular-nums text-muted">
                            +{r.delay_min.toFixed(1)}m
                          </td>
                          <td className="px-2 py-2 tabular-nums">
                            {r.distance_km.toFixed(1)} km
                          </td>
                          <td className="px-2 py-2 tabular-nums text-muted">
                            {r.incident_exposure_count}
                          </td>
                          <td className="px-2 py-2 tabular-nums text-muted">
                            {formatCo2Kg(r.co2_kg)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <section
                aria-label="Turn-by-turn navigation"
                className="rounded-control border border-border bg-surface-muted p-3"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                      {isNavigating ? 'Navigation active' : 'Ready to navigate'}
                    </p>
                    <p className="mt-1 text-[13px] font-medium leading-snug text-ink">
                      {!isNavigating
                        ? 'Start navigation to follow this route with GPS.'
                        : !gps.position
                          ? 'Waiting for GPS location…'
                          : hasArrived
                            ? 'You have arrived at your destination.'
                            : isOffRoute
                              ? 'You are away from the highlighted route. Return to it to continue guidance.'
                              : activeStep?.instruction || 'Continue along the highlighted route.'}
                    </p>
                    {isNavigating && gps.position && navigationProgress && !hasArrived && (
                      <p className="mt-1 text-[11px] text-muted">
                        {formatDistanceKm(
                          Math.max(0, selectedRoute.distance_km - navigationProgress.distanceAlongKm)
                        )}{' '}
                        remaining · GPS ±{Math.round(gps.position.accuracyM || 0)} m
                      </p>
                    )}
                    {isNavigating && gps.error && (
                      <p role="alert" className="mt-1 text-[11px] text-[#B91C1C] dark:text-[#F87171]">
                        GPS unavailable: {gps.error}
                      </p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={handleToggleNavigation}
                    aria-pressed={isNavigating}
                    className={`inline-flex shrink-0 items-center justify-center gap-1.5 rounded-control px-3 py-2 text-[12px] font-semibold whitespace-nowrap ${
                      isNavigating
                        ? 'border border-[#B91C1C] bg-[#FEF2F2] text-[#B91C1C] dark:border-[#7F1D1D] dark:bg-[#450A0A] dark:text-[#FCA5A5]'
                        : 'bg-accent text-white hover:bg-accent-hover'
                    }`}
                  >
                    <Navigation size={14} />
                    {isNavigating ? 'End navigation' : 'Start Navigation'}
                  </button>
                </div>
              </section>

              <div className="border-t border-border pt-2.5">
                <button
                  type="button"
                  onClick={() => setStepsOpen((o) => !o)}
                  className="flex w-full items-center justify-between text-[12px] font-semibold text-ink"
                >
                  <span>Directions ({selectedRoute?.steps?.length || 0})</span>
                  {stepsOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </button>
                {stepsOpen && selectedRoute?.steps?.length > 0 && (
                  <ol className="mt-2 max-h-48 space-y-1.5 overflow-y-auto pr-1 text-[12px]">
                    {selectedRoute.steps.map((step, idx) => (
                      <li
                        key={idx}
                        aria-current={isNavigating && idx === activeStepIndex ? 'step' : undefined}
                        className={`flex items-start justify-between gap-2 border-b border-border/60 pb-1.5 last:border-b-0 ${
                          isNavigating && idx === activeStepIndex ? 'font-semibold text-accent' : ''
                        }`}
                      >
                        <span className="text-ink">
                          {idx + 1}. {step.instruction}
                        </span>
                        <span className="shrink-0 tabular-nums text-muted">
                          {step.distance_km.toFixed(2)} km
                        </span>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Bottom-left floating legend */}
      <div className="pointer-events-none absolute bottom-3 left-3 z-[1000] hidden flex-wrap items-center gap-3 rounded-control border border-border bg-surface/95 px-3 py-1.5 text-[12px] text-ink shadow-sm md:flex">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-1 w-4 rounded bg-accent" /> Selected
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-1 w-4 rounded bg-chart-slate" /> Alt
        </span>
        {CONGESTION_BANDS.map((band) => (
          <span key={band.id} className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: band.color }}
            />
            {band.label}
          </span>
        ))}
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-flex h-3.5 w-3.5 items-center justify-center rounded-full bg-status-severe text-[10px] font-bold text-white">
            !
          </span>
          Incident
        </span>
      </div>
    </div>
  );
}
