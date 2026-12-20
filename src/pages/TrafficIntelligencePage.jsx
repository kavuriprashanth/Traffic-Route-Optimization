import { useEffect, useId, useState } from 'react';
import { Link } from 'react-router-dom';
import { Polyline, Tooltip as LeafletTooltip } from 'react-leaflet';
import { Plus, Trash2 } from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import PageHeader from '../components/layout/PageHeader.jsx';
import Panel from '../components/common/Panel.jsx';
import DataBadge from '../components/common/DataBadge.jsx';
import SourceTag from '../components/common/SourceTag.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';
import OsmMapBase, { IncidentMarker } from '../components/map/OsmMapBase.jsx';
import {
  clearIncidents,
  createIncident,
  deleteIncident,
  fetchSimulation,
  updateSimulation,
} from '../api/client.js';
import { useLiveTraffic } from '../hooks/liveTrafficContext.js';
import { useTheme } from '../hooks/themeContext.js';
import { CONGESTION_BANDS, HYDERABAD_CENTER } from '../lib/constants.js';
import { formatClockHour } from '../lib/dataHelpers.js';

const MAX_MAP_SEGMENTS = 900;

const WEATHER_OPTIONS = [
  { id: 'clear', label: 'Clear (100%)' },
  { id: 'rain', label: 'Rain (80%)' },
  { id: 'heavy_rain', label: 'Heavy rain (65%)' },
  { id: 'fog', label: 'Fog (75%)' },
];

const INCIDENT_PRESETS = [
  { id: 'lane_closure', label: 'Lane closure', defaultCap: 30 },
  { id: 'disabled_vehicle', label: 'Disabled vehicle', defaultCap: 55 },
  { id: 'signal_fault', label: 'Signal fault', defaultCap: 45 },
  { id: 'roadwork', label: 'Roadwork', defaultCap: 40 },
];

function presetFromFactor(factor) {
  if (factor >= 0.95) return 'clear';
  if (Math.abs(factor - 0.8) < 0.05) return 'rain';
  if (Math.abs(factor - 0.75) < 0.05) return 'fog';
  return 'heavy_rain';
}

export default function TrafficIntelligencePage() {
  const { chartColors } = useTheme();
  const live = useLiveTraffic();

  const hourInputId = useId();
  const demandInputId = useId();
  const weatherInputId = useId();
  const linkSelectId = useId();
  const incTypeId = useId();
  const incLabelId = useId();
  const incCapId = useId();

  const [sim, setSim] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [error, setError] = useState(null);

  const [showLiveLayer, setShowLiveLayer] = useState(true);
  const [showBprLayer, setShowBprLayer] = useState(false);
  const [showLiveIncidents, setShowLiveIncidents] = useState(true);

  const [selectedLinkId, setSelectedLinkId] = useState('');
  const [incidentType, setIncidentType] = useState('lane_closure');
  const [incidentLabel, setIncidentLabel] = useState('Lane closure');
  const [capacityPct, setCapacityPct] = useState(30);
  const [incFeedback, setIncFeedback] = useState(null);

  useEffect(() => {
    let active = true;
    fetchSimulation({
      network_id: 'hyderabad',
      include_segments: true,
      max_segments: MAX_MAP_SEGMENTS,
    })
      .then((res) => {
        if (!active) return;
        setSim(res);
        setSelectedLinkId(res.segments?.[0]?.link_id || '');
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || 'Unable to load traffic simulation state.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const applySimUpdate = async (patch) => {
    setUpdating(true);
    setError(null);
    try {
      const next = await updateSimulation(patch, {
        network_id: 'hyderabad',
        include_segments: true,
        max_segments: MAX_MAP_SEGMENTS,
      });
      setSim(next);
    } catch (err) {
      setError(err.message || 'Failed to update BPR model.');
    } finally {
      setUpdating(false);
    }
  };

  const refreshSnapshot = async () => {
    const next = await fetchSimulation({
      network_id: 'hyderabad',
      include_segments: true,
      max_segments: MAX_MAP_SEGMENTS,
    });
    setSim(next);
    live.refresh(false);
  };

  const handleAddIncident = async (event) => {
    event.preventDefault();
    if (!selectedLinkId) {
      setIncFeedback('Select or click a BPR road segment first.');
      return;
    }
    setUpdating(true);
    setError(null);
    setIncFeedback(null);
    try {
      await createIncident({
        network_id: 'hyderabad',
        link_id: selectedLinkId,
        label: incidentLabel.trim() || 'Incident',
        incident_type: incidentType,
        capacity_multiplier: capacityPct / 100,
      });
      await refreshSnapshot();
      setIncFeedback('Modelled incident applied to shared Hyderabad BPR graph.');
    } catch (err) {
      setError(err.message || 'Failed to add incident.');
    } finally {
      setUpdating(false);
    }
  };

  const handleDeleteIncident = async (incidentId) => {
    setUpdating(true);
    try {
      await deleteIncident(incidentId);
      await refreshSnapshot();
    } catch (err) {
      setError(err.message || 'Failed to clear incident.');
    } finally {
      setUpdating(false);
    }
  };

  const handleClearAll = async () => {
    setUpdating(true);
    try {
      await clearIncidents('hyderabad');
      await refreshSnapshot();
    } catch (err) {
      setError(err.message || 'Failed to clear incidents.');
    } finally {
      setUpdating(false);
    }
  };

  const liveData = live.data;
  const flowSegments = liveData?.flow_segments || [];
  const liveIncidents = liveData?.live_incidents || [];
  const currentHourLabel = sim ? `${String(Math.floor(sim.hour)).padStart(2, '0')}:00` : '17:00';
  const weatherPreset = sim ? presetFromFactor(sim.weather_factor) : 'clear';
  const hasLive = flowSegments.length > 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Traffic Intelligence"
        subtitle="TomTom live flow speeds & incidents alongside the complementary modelled BPR layer."
        badge={hasLive ? 'LIVE TomTom + MODELLED BPR' : 'MODELLED BPR'}
      />

      {error && (
        <StatusNotice tone="warning" title="Traffic intelligence error">
          {error}
        </StatusNotice>
      )}

      {!error && loading && !sim && (
        <StatusNotice tone="neutral" title="Loading network layers">
          Fetching Hyderabad live probes and modelled BPR segments…
        </StatusNotice>
      )}

      {sim && (
        <>
          <section
            aria-label="Layer and BPR controls"
            className="flex flex-wrap items-end gap-4 rounded-panel border border-border bg-surface px-4 py-3"
          >
            <div className="space-y-1">
              <p className="text-[11px] font-medium text-muted">Layers</p>
              <div className="flex flex-wrap items-center gap-3 text-[12px] text-ink">
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={showLiveLayer}
                    onChange={(e) => setShowLiveLayer(e.target.checked)}
                    className="accent-accent"
                  />
                  Live flow
                </label>
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={showLiveIncidents}
                    onChange={(e) => setShowLiveIncidents(e.target.checked)}
                    className="accent-accent"
                  />
                  Live incidents ({liveIncidents.length})
                </label>
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={showBprLayer}
                    onChange={(e) => setShowBprLayer(e.target.checked)}
                    className="accent-accent"
                  />
                  BPR model overlay
                </label>
              </div>
            </div>

            <div className="min-w-[160px] flex-1">
              <div className="mb-1 flex items-center justify-between text-[12px]">
                <label htmlFor={hourInputId} className="font-medium text-muted">
                  BPR hour
                </label>
                <span className="font-semibold tabular-nums text-ink">
                  {formatClockHour(sim.hour)}
                </span>
              </div>
              <input
                id={hourInputId}
                type="range"
                min={0}
                max={23.5}
                step={0.5}
                value={sim.hour}
                onChange={(e) => applySimUpdate({ hour: Number(e.target.value) })}
                className="w-full accent-accent"
              />
            </div>

            <div className="w-[155px]">
              <label htmlFor={weatherInputId} className="mb-1 block text-[12px] font-medium text-muted">
                BPR weather (modelled)
              </label>
              <select
                id={weatherInputId}
                value={weatherPreset}
                onChange={(e) => applySimUpdate({ weather_preset: e.target.value })}
                className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[12px] text-ink"
              >
                {WEATHER_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="min-w-[130px]">
              <div className="mb-1 flex items-center justify-between text-[12px]">
                <label htmlFor={demandInputId} className="font-medium text-muted">
                  BPR demand
                </label>
                <span className="font-semibold tabular-nums text-ink">
                  {sim.demand_multiplier.toFixed(1)}×
                </span>
              </div>
              <input
                id={demandInputId}
                type="range"
                min={0.5}
                max={2.0}
                step={0.1}
                value={sim.demand_multiplier}
                onChange={(e) => applySimUpdate({ demand_multiplier: Number(e.target.value) })}
                className="w-full accent-accent"
              />
            </div>
          </section>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <section className="relative overflow-hidden rounded-panel border border-border bg-surface lg:col-span-8">
              <div className="h-[540px] w-full lg:h-[640px]">
                <OsmMapBase center={HYDERABAD_CENTER} zoom={12} preferCanvas>
                  {showBprLayer &&
                    sim.segments.map((seg) => (
                      <Polyline
                        key={seg.link_id}
                        positions={seg.coordinates}
                        pathOptions={{
                          color: seg.color,
                          weight: seg.link_id === selectedLinkId ? 5.5 : 3,
                          opacity: seg.link_id === selectedLinkId ? 1 : 0.65,
                        }}
                        eventHandlers={{
                          click: () => {
                            setSelectedLinkId(seg.link_id);
                            setIncFeedback(
                              `Selected ${seg.road_name || seg.link_id} for modelled incident.`
                            );
                          },
                        }}
                      >
                        <LeafletTooltip sticky>
                          <div className="font-sans text-[12px]">
                            <p className="font-semibold">{seg.road_name || seg.link_id}</p>
                            <p>
                              BPR V/C {seg.vc_ratio.toFixed(2)} ({seg.state}) · MODELLED
                            </p>
                          </div>
                        </LeafletTooltip>
                      </Polyline>
                    ))}

                  {showLiveLayer &&
                    flowSegments.map((seg) => (
                      <Polyline
                        key={`live-${seg.id}`}
                        positions={seg.coordinates}
                        pathOptions={{ color: seg.color, weight: 5.5, opacity: 0.92 }}
                      >
                        <LeafletTooltip sticky>
                          <div className="font-sans text-[12px]">
                            <p className="font-semibold">{seg.name}</p>
                            <p>
                              Speed {seg.current_speed_kmh} / {seg.free_flow_speed_kmh} km/h (LIVE)
                            </p>
                            <p>
                              Est. V/C: {seg.estimated_vc ?? '—'} (ESTIMATED) · Volume: UNAVAILABLE
                            </p>
                          </div>
                        </LeafletTooltip>
                      </Polyline>
                    ))}

                  {showLiveIncidents &&
                    liveIncidents.slice(0, 60).map((inc) => (
                      <IncidentMarker
                        key={`live-inc-${inc.id}`}
                        incident={{
                          id: inc.id,
                          lat: inc.lat,
                          lng: inc.lng,
                          label: `[LIVE] ${inc.category}: ${inc.label}`,
                          road_name: `${inc.road_name} (${Math.round(inc.delay_s / 60)} min delay)`,
                          capacity_multiplier: inc.is_closure ? 0 : 0.5,
                        }}
                      />
                    ))}

                  {sim.incidents.map((inc) => (
                    <IncidentMarker
                      key={`mod-${inc.id}`}
                      incident={inc}
                      onClear={handleDeleteIncident}
                    />
                  ))}
                </OsmMapBase>
              </div>

              <div className="pointer-events-none absolute top-3 left-3 z-[1000] rounded-control border border-border bg-surface/95 px-2.5 py-1 text-[12px] font-medium text-muted shadow-sm">
                {showLiveLayer && hasLive
                  ? `TomTom LIVE flow (${flowSegments.length} probes) · ${liveData.stale ? 'STALE CACHE' : 'Active'}`
                  : 'Modelled BPR layer — enable Live flow if TomTom key is set'}
              </div>

              <div className="pointer-events-none absolute bottom-3 left-3 z-[1000] flex flex-wrap items-center gap-3 rounded-control border border-border bg-surface/95 px-3 py-1.5 text-[12px] text-ink shadow-sm">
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
            </section>

            <div className="flex flex-col gap-4 lg:col-span-4">
              <Panel
                title="Live corridor speeds"
                bodyClassName="p-0"
                action={<SourceTag source={hasLive ? (liveData.stale ? 'STALE' : 'LIVE') : 'UNAVAILABLE'} />}
              >
                {flowSegments.length === 0 ? (
                  <p className="px-4 py-4 text-[12px] text-muted">
                    {liveData?.message || 'No live TomTom flow observations available.'}
                  </p>
                ) : (
                  <div className="max-h-[210px] overflow-y-auto">
                    <table className="w-full text-left text-[12px]">
                      <thead className="sticky top-0 border-b border-border bg-surface-muted font-medium text-muted">
                        <tr>
                          <th className="px-3 py-2">Corridor</th>
                          <th className="px-2 py-2 text-right">Speed</th>
                          <th className="px-2 py-2 text-right">FF</th>
                          <th className="px-3 py-2 text-right">Est. V/C</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border">
                        {flowSegments.map((seg) => (
                          <tr key={seg.id} className="hover:bg-page/60">
                            <td className="max-w-[130px] truncate px-3 py-1.5 text-ink" title={seg.name}>
                              {seg.name}
                            </td>
                            <td className="px-2 py-1.5 text-right tabular-nums text-ink">
                              {seg.current_speed_kmh}
                            </td>
                            <td className="px-2 py-1.5 text-right tabular-nums text-muted">
                              {seg.free_flow_speed_kmh}
                            </td>
                            <td className="px-3 py-1.5 text-right">
                              <DataBadge tone={seg.state}>
                                {seg.estimated_vc != null ? seg.estimated_vc.toFixed(2) : '—'}
                              </DataBadge>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Panel>

              <Panel
                title="BPR congestion index, 24 h"
                action={
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] text-muted tabular-nums">
                      peak {sim.peak_hour}
                    </span>
                    <SourceTag source="MODELLED" />
                  </div>
                }
              >
                <div className="h-[140px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart
                      data={sim.trend_24h}
                      margin={{ top: 6, right: 8, bottom: 0, left: -24 }}
                    >
                      <CartesianGrid stroke={chartColors.grid} vertical={false} />
                      <XAxis
                        dataKey="label"
                        interval={5}
                        tick={{ fill: chartColors.tick, fontSize: 11 }}
                        tickLine={false}
                        axisLine={{ stroke: chartColors.grid }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        tick={{ fill: chartColors.tick, fontSize: 11 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <ReferenceLine x={currentHourLabel} stroke="#64748B" strokeDasharray="3 3" />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: chartColors.tooltipBg,
                          borderRadius: '6px',
                          border: `1px solid ${chartColors.tooltipBorder}`,
                          color: chartColors.tooltipText,
                          fontSize: '12px',
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="congestion_index"
                        name="BPR index"
                        stroke={chartColors.accent}
                        strokeWidth={2}
                        dot={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </Panel>

              <Panel
                title="Modelled incidents (BPR)"
                action={
                  <div className="flex items-center gap-2">
                    <SourceTag source="MODELLED" />
                    {sim.incidents.length > 0 && (
                      <button
                        type="button"
                        onClick={handleClearAll}
                        disabled={updating}
                        className="text-[12px] font-medium text-[#B91C1C] hover:underline dark:text-[#F87171]"
                      >
                        Clear all
                      </button>
                    )}
                  </div>
                }
              >
                {sim.incidents.length > 0 && (
                  <ol className="mb-3 space-y-1.5 text-[12px]">
                    {sim.incidents.map((inc, idx) => (
                      <li
                        key={inc.id}
                        className="flex items-start justify-between gap-2 rounded-control border border-border bg-page/60 px-2.5 py-1.5"
                      >
                        <div className="min-w-0">
                          <p className="text-ink">
                            {idx + 1}. {inc.label} ({Math.round(inc.capacity_multiplier * 100)}% cap)
                          </p>
                          <p className="truncate text-[11px] text-muted">{inc.road_name}</p>
                        </div>
                        <button
                          type="button"
                          aria-label={`Clear incident ${inc.label}`}
                          onClick={() => handleDeleteIncident(inc.id)}
                          disabled={updating}
                          className="shrink-0 rounded p-1 text-muted hover:text-[#B91C1C]"
                        >
                          <Trash2 size={13} />
                        </button>
                      </li>
                    ))}
                  </ol>
                )}

                <form onSubmit={handleAddIncident} className="space-y-2">
                  <div>
                    <label htmlFor={linkSelectId} className="mb-1 block text-[11px] font-medium text-muted">
                      Segment
                    </label>
                    <select
                      id={linkSelectId}
                      value={selectedLinkId}
                      onChange={(e) => setSelectedLinkId(e.target.value)}
                      className="w-full rounded-control border border-border bg-surface px-2 py-1.5 text-[12px] text-ink"
                    >
                      {selectedLinkId &&
                        !sim.segments.slice(0, 60).some((s) => s.link_id === selectedLinkId) && (
                          <option value={selectedLinkId}>{selectedLinkId}</option>
                        )}
                      {sim.segments.slice(0, 60).map((seg) => (
                        <option key={seg.link_id} value={seg.link_id}>
                          {(seg.road_name || seg.highway || seg.link_id)} ({seg.link_id})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label htmlFor={incTypeId} className="mb-1 block text-[11px] font-medium text-muted">
                        Type
                      </label>
                      <select
                        id={incTypeId}
                        value={incidentType}
                        onChange={(e) => {
                          const next = e.target.value;
                          setIncidentType(next);
                          const p = INCIDENT_PRESETS.find((x) => x.id === next);
                          if (p) {
                            setIncidentLabel(p.label);
                            setCapacityPct(p.defaultCap);
                          }
                        }}
                        className="w-full rounded-control border border-border bg-surface px-2 py-1.5 text-[12px] text-ink"
                      >
                        {INCIDENT_PRESETS.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.label}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label htmlFor={incLabelId} className="mb-1 block text-[11px] font-medium text-muted">
                        Label
                      </label>
                      <input
                        id={incLabelId}
                        type="text"
                        value={incidentLabel}
                        onChange={(e) => setIncidentLabel(e.target.value)}
                        className="w-full rounded-control border border-border bg-surface px-2 py-1.5 text-[12px] text-ink"
                      />
                    </div>
                  </div>

                  <div>
                    <div className="mb-0.5 flex items-center justify-between text-[11px]">
                      <label htmlFor={incCapId} className="font-medium text-muted">
                        Remaining capacity
                      </label>
                      <span className="font-semibold tabular-nums text-ink">{capacityPct}%</span>
                    </div>
                    <input
                      id={incCapId}
                      type="range"
                      min={0}
                      max={95}
                      step={5}
                      value={capacityPct}
                      onChange={(e) => setCapacityPct(Number(e.target.value))}
                      className="w-full accent-accent"
                    />
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-1">
                    <button
                      type="submit"
                      disabled={updating}
                      className="inline-flex items-center gap-1.5 rounded-control bg-accent px-3 py-1.5 text-[12px] font-medium text-white hover:bg-accent-hover disabled:opacity-60"
                    >
                      <Plus size={13} />
                      <span>Add incident</span>
                    </button>
                    <Link to="/planner" className="text-[12px] font-medium text-accent hover:underline">
                      Open Planner →
                    </Link>
                  </div>
                  {incFeedback && <p className="text-[11px] text-muted">{incFeedback}</p>}
                </form>
              </Panel>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
