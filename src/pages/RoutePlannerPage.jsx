import { useCallback, useEffect, useMemo, useState } from 'react';
import { CircleMarker, Polyline, Tooltip } from 'react-leaflet';
import { ArrowUpDown, ChevronDown, ChevronUp, Crosshair, Navigation } from 'lucide-react';
import OsmMapBase, {
  FitBounds,
  IncidentMarker,
  MapClickHandler,
  RecenterMap,
} from '../components/map/OsmMapBase.jsx';
import PlaceSearchInput from '../components/planner/PlaceSearchInput.jsx';
import DataBadge from '../components/common/DataBadge.jsx';
import {
  computeAlternatives,
  fetchIncidents,
  fetchSimulation,
} from '../api/client.js';
import { useGpsTracker } from '../hooks/useGpsTracker.js';
import { CONGESTION_BANDS, HYDERABAD_CENTER, VEHICLE_MODES } from '../lib/constants.js';
import { formatDistanceKm, formatDurationMinutes } from '../lib/formatters.js';
import { formatClockHour, formatCo2Kg } from '../lib/dataHelpers.js';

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
  const [origin, setOrigin] = useState(DEFAULT_ORIGIN);
  const [destination, setDestination] = useState(DEFAULT_DEST);
  const [mode, setMode] = useState('car');
  const [preferLocalGraph, setPreferLocalGraph] = useState(false);
  const [showCongestion, setShowCongestion] = useState(true);
  const [pickTarget, setPickTarget] = useState(null);
  const [controlsOpen, setControlsOpen] = useState(true);
  const [resultsOpen, setResultsOpen] = useState(true);
  const [stepsOpen, setStepsOpen] = useState(false);

  const [routeData, setRouteData] = useState(null);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [incidents, setIncidents] = useState([]);
  const [simInfo, setSimInfo] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const gps = useGpsTracker();

  const loadContext = useCallback(async () => {
    try {
      const [incRes, simRes] = await Promise.all([
        fetchIncidents('hyderabad'),
        fetchSimulation({ network_id: 'hyderabad' }),
      ]);
      setIncidents(incRes.incidents || []);
      setSimInfo(simRes);
    } catch {
      // Context fetch is non-fatal; explicit error appears on routing call.
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchIncidents('hyderabad'),
      fetchSimulation({ network_id: 'hyderabad' }),
    ])
      .then(([incRes, simRes]) => {
        if (!active) return;
        setIncidents(incRes.incidents || []);
        setSimInfo(simRes);
      })
      .catch(() => {
        // Non-fatal on initial load; routing call displays explicit errors.
      });
    return () => {
      active = false;
    };
  }, []);

  const handleFindRoutes = async (event) => {
    if (event) event.preventDefault();
    if (!origin || !destination) {
      setError('Select both an origin and a destination.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await computeAlternatives({
        origin: { lat: origin.lat, lng: origin.lng },
        destination: { lat: destination.lat, lng: destination.lng },
        origin_label: origin.short_name || origin.name,
        destination_label: destination.short_name || destination.name,
        mode,
        max_alternatives: 2,
        prefer_local_graph: preferLocalGraph,
      });
      setRouteData(res);
      setSelectedIndex(0);
      setResultsOpen(true);
      loadContext();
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

  const fitPositions = useMemo(() => {
    if (selectedRoute?.geometry?.length >= 2) return selectedRoute.geometry;
    const pts = [];
    if (origin) pts.push([origin.lat, origin.lng]);
    if (destination) pts.push([destination.lat, destination.lng]);
    return pts;
  }, [selectedRoute, origin, destination]);

  return (
    <div className="relative h-[calc(100vh-53px)] w-full md:h-screen">
      <OsmMapBase center={HYDERABAD_CENTER} zoom={12} className="h-full w-full">
        <MapClickHandler onClick={handleMapClick} />
        <FitBounds positions={fitPositions} />
        {gps.tracking && gps.position && (
          <RecenterMap center={[gps.position.lat, gps.position.lng]} zoom={14} />
        )}

        {/* Unselected alternative routes (grey) */}
        {routes.map((route, idx) => {
          if (idx === selectedIndex) return null;
          return (
            <Polyline
              key={route.id}
              positions={route.geometry}
              pathOptions={{ color: '#64748B', weight: 4.5, opacity: 0.72 }}
              eventHandlers={{ click: () => setSelectedIndex(idx) }}
            >
              <Tooltip sticky>
                {route.label}: {formatDurationMinutes(route.duration_min)} ·{' '}
                {formatDistanceKm(route.distance_km)}
              </Tooltip>
            </Polyline>
          );
        })}

        {/* Selected route (blue casing + optional BPR segment congestion) */}
        {selectedRoute && (
          <>
            <Polyline
              positions={selectedRoute.geometry}
              pathOptions={{ color: '#1A73E8', weight: showCongestion ? 8 : 5.5, opacity: 0.9 }}
            />
            {showCongestion &&
              selectedRoute.segments.map((seg, idx) => (
                <Polyline
                  key={`${selectedRoute.id}-seg-${idx}`}
                  positions={seg.coordinates}
                  pathOptions={{ color: seg.color, weight: 4.5, opacity: 0.95 }}
                >
                  <Tooltip sticky>
                    <span className="font-sans text-[12px]">
                      {seg.road_name || 'Road segment'} · V/C {seg.vc_ratio.toFixed(2)} (
                      {seg.state}, simulated BPR)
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

        {incidents.map((inc) => (
          <IncidentMarker key={inc.id} incident={inc} />
        ))}
      </OsmMapBase>

      {/* Top-left floating route search panel */}
      <div className="absolute top-3 left-3 z-[1000] w-[336px] max-w-[calc(100vw-24px)] rounded-panel border border-border bg-surface shadow-sm">
        <div className="flex items-center justify-between border-b border-border px-3.5 py-2.5">
          <div>
            <h1 className="text-[15px] font-semibold leading-tight text-ink">Route Planner</h1>
            <p className="text-[11px] text-muted">
              Simulated BPR
              {simInfo
                ? ` · ${formatClockHour(simInfo.hour)} · weather ${Math.round(simInfo.weather_factor * 100)}%`
                : ''}
            </p>
          </div>
          <button
            type="button"
            aria-label={controlsOpen ? 'Collapse route controls' : 'Expand route controls'}
            onClick={() => setControlsOpen((o) => !o)}
            className="rounded-control border border-border p-1 text-muted hover:bg-page hover:text-ink"
          >
            {controlsOpen ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>
        </div>

        {controlsOpen && (
          <form onSubmit={handleFindRoutes} className="space-y-3 p-3.5">
            <div className="space-y-2">
              <PlaceSearchInput
                label="Origin"
                placeholder="Search hub or place..."
                value={origin}
                onSelect={setOrigin}
                onClear={() => setOrigin(null)}
              />
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setPickTarget((t) => (t === 'origin' ? null : 'origin'))}
                    className={`rounded-control border px-2 py-0.5 text-[11px] font-medium ${
                      pickTarget === 'origin'
                        ? 'border-accent bg-accent-soft text-accent'
                        : 'border-border text-muted hover:text-ink'
                    }`}
                  >
                    {pickTarget === 'origin' ? 'Click map for origin' : 'Pin origin'}
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setPickTarget((t) => (t === 'destination' ? null : 'destination'))
                    }
                    className={`rounded-control border px-2 py-0.5 text-[11px] font-medium ${
                      pickTarget === 'destination'
                        ? 'border-accent bg-accent-soft text-accent'
                        : 'border-border text-muted hover:text-ink'
                    }`}
                  >
                    {pickTarget === 'destination' ? 'Click map for dest' : 'Pin dest'}
                  </button>
                </div>
                <button
                  type="button"
                  onClick={handleSwap}
                  aria-label="Swap origin and destination"
                  className="inline-flex items-center gap-1 rounded-control border border-border px-2 py-0.5 text-[11px] font-medium text-muted hover:bg-page hover:text-ink"
                >
                  <ArrowUpDown size={12} /> Swap
                </button>
              </div>
              <PlaceSearchInput
                label="Destination"
                placeholder="Search hub or place..."
                value={destination}
                onSelect={setDestination}
                onClear={() => setDestination(null)}
              />
            </div>

            <div>
              <span className="mb-1 block text-[12px] font-medium text-muted">Vehicle mode</span>
              <div className="grid grid-cols-3 gap-1.5">
                {VEHICLE_MODES.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setMode(m.id)}
                    aria-pressed={mode === m.id}
                    className={`rounded-control border py-1.5 text-[12px] font-medium transition-colors ${
                      mode === m.id
                        ? 'border-accent bg-accent-soft text-accent'
                        : 'border-border bg-surface text-muted hover:bg-page hover:text-ink'
                    }`}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            </div>

            <label className="flex items-center gap-2 text-[12px] text-muted">
              <input
                type="checkbox"
                checked={preferLocalGraph}
                onChange={(e) => setPreferLocalGraph(e.target.checked)}
                className="rounded border-border accent-accent"
              />
              Use local Hyderabad graph only (offline)
            </label>

            <div className="flex items-center gap-2">
              <button
                type="submit"
                disabled={loading}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-control bg-accent px-3 py-2 text-[13px] font-medium text-white hover:bg-[#1558B0] disabled:opacity-60"
              >
                <Navigation size={14} />
                {loading ? 'Routing...' : 'Find routes'}
              </button>
              <button
                type="button"
                onClick={gps.tracking ? gps.stop : gps.start}
                aria-pressed={gps.tracking}
                className={`inline-flex items-center gap-1 rounded-control border px-2.5 py-2 text-[12px] font-medium ${
                  gps.tracking
                    ? 'border-[#0F766E] bg-[#F0FDFA] text-[#0F766E]'
                    : 'border-border bg-surface text-muted hover:bg-page hover:text-ink'
                }`}
              >
                <Crosshair size={14} />
                {gps.tracking ? 'Stop GPS' : 'GPS'}
              </button>
            </div>

            {gps.error && <p className="text-[12px] text-[#B91C1C]">GPS: {gps.error}</p>}
            {error && (
              <p role="alert" className="rounded-control border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-1.5 text-[12px] text-[#B91C1C]">
                {error}
              </p>
            )}
          </form>
        )}
      </div>

      {/* Top-right floating comparison & turn-by-turn panel */}
      {routeData && routes.length > 0 && (
        <div className="absolute top-3 right-3 z-[1000] max-h-[calc(100%-24px)] w-[370px] max-w-[calc(100vw-24px)] overflow-y-auto rounded-panel border border-border bg-surface shadow-sm">
          <div className="flex items-center justify-between border-b border-border px-3.5 py-2.5">
            <div className="min-w-0">
              <p className="text-[13px] font-semibold text-ink">
                {routes.length} {routes.length === 1 ? 'route' : 'routes'} found
              </p>
              <p className="truncate text-[11px] text-muted">
                Source: {routeData.primary_provider} · simulated BPR
              </p>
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
              <div className="flex items-center justify-between gap-2">
                <DataBadge tone="accent">{selectedRoute?.provider}</DataBadge>
                <label className="flex items-center gap-1.5 text-[12px] text-muted">
                  <input
                    type="checkbox"
                    checked={showCongestion}
                    onChange={(e) => setShowCongestion(e.target.checked)}
                    className="accent-accent"
                  />
                  BPR colors
                </label>
              </div>

              {selectedRoute?.warnings?.length > 0 && (
                <div className="rounded-control border border-[#FDE68A] bg-[#FFFBEB] px-2.5 py-1.5 text-[11px] text-[#92400E]">
                  {selectedRoute.warnings[0]}
                </div>
              )}

              <div className="overflow-x-auto rounded-control border border-border">
                <table className="w-full text-left text-[12px]">
                  <thead className="border-b border-border bg-page text-[11px] font-medium text-muted">
                    <tr>
                      <th className="px-2.5 py-1.5">Route</th>
                      <th className="px-2 py-1.5">Time</th>
                      <th className="px-2 py-1.5">Delay</th>
                      <th className="px-2 py-1.5">Dist</th>
                      <th className="px-2 py-1.5">CO₂</th>
                      <th className="px-2 py-1.5">Ovrlp</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {routes.map((r, idx) => {
                      const active = idx === selectedIndex;
                      return (
                        <tr
                          key={r.id}
                          onClick={() => setSelectedIndex(idx)}
                          className={`cursor-pointer ${
                            active ? 'bg-accent-soft' : 'hover:bg-page'
                          }`}
                        >
                          <td className="px-2.5 py-2 font-medium text-ink">
                            {idx === 0 ? 'Primary' : `Alt ${idx}`}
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
                            {formatCo2Kg(r.co2_kg)}
                          </td>
                          <td className="px-2 py-2 tabular-nums text-muted">
                            {idx === 0 ? '—' : `${Math.round(r.overlap_with_primary_pct)}%`}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="border-t border-border pt-2.5">
                <button
                  type="button"
                  onClick={() => setStepsOpen((o) => !o)}
                  className="flex w-full items-center justify-between text-[12px] font-semibold text-ink"
                >
                  <span>Turn-by-turn directions ({selectedRoute?.steps?.length || 0})</span>
                  {stepsOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                </button>
                {stepsOpen && selectedRoute?.steps?.length > 0 && (
                  <ol className="mt-2 max-h-48 space-y-1.5 overflow-y-auto pr-1 text-[12px]">
                    {selectedRoute.steps.map((step, idx) => (
                      <li
                        key={idx}
                        className="flex items-start justify-between gap-2 border-b border-border/60 pb-1.5 last:border-b-0"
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
      <div className="pointer-events-none absolute bottom-3 left-3 z-[1000] hidden flex-wrap items-center gap-3 rounded-control border border-border bg-surface/95 px-3 py-1.5 text-[12px] text-ink shadow-sm sm:flex">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-1 w-4 rounded bg-accent" /> Selected
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-1 w-4 rounded bg-chart-slate" /> Alternative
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
