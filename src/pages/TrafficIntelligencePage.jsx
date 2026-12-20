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
import StatusNotice from '../components/common/StatusNotice.jsx';
import OsmMapBase, { IncidentMarker } from '../components/map/OsmMapBase.jsx';
import {
  clearIncidents,
  createIncident,
  deleteIncident,
  fetchSimulation,
  updateSimulation,
} from '../api/client.js';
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

  // Local control drafts (kept synced with server response on update)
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
        setError(err.message || 'Unable to load simulated BPR traffic state.');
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
      if (!selectedLinkId && next.segments?.[0]?.link_id) {
        setSelectedLinkId(next.segments[0].link_id);
      }
    } catch (err) {
      setError(err.message || 'Failed to update simulation.');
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
  };

  const handleAddIncident = async (event) => {
    event.preventDefault();
    if (!selectedLinkId) {
      setIncFeedback('Select or click a road segment on the map first.');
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
      setIncFeedback('Incident applied to shared Hyderabad BPR graph.');
    } catch (err) {
      setError(err.message || 'Failed to add incident.');
    } finally {
      setUpdating(false);
    }
  };

  const handleDeleteIncident = async (incidentId) => {
    setUpdating(true);
    setError(null);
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
    setError(null);
    try {
      await clearIncidents('hyderabad');
      await refreshSnapshot();
    } catch (err) {
      setError(err.message || 'Failed to clear incidents.');
    } finally {
      setUpdating(false);
    }
  };

  const currentHourLabel = sim ? `${String(Math.floor(sim.hour)).padStart(2, '0')}:00` : '17:00';
  const weatherPreset = sim ? presetFromFactor(sim.weather_factor) : 'clear';

  return (
    <div className="space-y-4">
      <PageHeader
        title="Traffic Intelligence"
        subtitle="Congestion heatmap, incidents and trends. Source and model version always visible."
        badge="Simulated BPR model"
      />

      {error && (
        <StatusNotice tone="warning" title="Traffic simulation error">
          {error}
        </StatusNotice>
      )}

      {!error && loading && !sim && (
        <StatusNotice tone="neutral" title="Loading simulated BPR network">
          Fetching Hyderabad arterial segments, 24 h curve, and active incidents...
        </StatusNotice>
      )}

      {sim && (
        <>
          {/* Compact simulation controls bar */}
          <section
            aria-label="Simulation controls"
            className="flex flex-wrap items-end gap-4 rounded-panel border border-border bg-surface px-4 py-3"
          >
            <div className="min-w-[180px] flex-1">
              <div className="mb-1 flex items-center justify-between text-[12px]">
                <label htmlFor={hourInputId} className="font-medium text-muted">
                  Time of day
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

            <div className="w-[164px]">
              <label htmlFor={weatherInputId} className="mb-1 block text-[12px] font-medium text-muted">
                Weather
              </label>
              <select
                id={weatherInputId}
                value={weatherPreset}
                onChange={(e) => applySimUpdate({ weather_preset: e.target.value })}
                className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] text-ink"
              >
                {WEATHER_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="min-w-[150px]">
              <div className="mb-1 flex items-center justify-between text-[12px]">
                <label htmlFor={demandInputId} className="font-medium text-muted">
                  Demand scale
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

            <div className="flex flex-wrap items-center gap-1.5">
              {[
                { label: '09:00', h: 9.0 },
                { label: '13:30', h: 13.5 },
                { label: '17:30', h: 17.5 },
                { label: '02:00', h: 2.0 },
              ].map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  disabled={updating}
                  onClick={() => applySimUpdate({ hour: preset.h })}
                  className={`rounded-control border px-2 py-1 text-[12px] font-medium tabular-nums ${
                    Math.abs(sim.hour - preset.h) < 0.05
                      ? 'border-accent bg-accent-soft text-accent'
                      : 'border-border bg-surface text-muted hover:bg-page hover:text-ink'
                  }`}
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </section>

          {/* Concept-board 2-column layout: ~65% map left / ~35% stacked cards right */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <section className="relative overflow-hidden rounded-panel border border-border bg-surface lg:col-span-8">
              <div className="h-[540px] w-full lg:h-[640px]">
                <OsmMapBase center={HYDERABAD_CENTER} zoom={12} preferCanvas>
                  {sim.segments.map((seg) => (
                    <Polyline
                      key={seg.link_id}
                      positions={seg.coordinates}
                      pathOptions={{
                        color: seg.color,
                        weight:
                          seg.link_id === selectedLinkId
                            ? 6
                            : seg.has_incident
                              ? 5.5
                              : 3.5,
                        opacity: seg.link_id === selectedLinkId ? 1 : 0.85,
                      }}
                      eventHandlers={{
                        click: () => {
                          setSelectedLinkId(seg.link_id);
                          setIncFeedback(`Selected ${seg.road_name || seg.link_id} for incident placement.`);
                        },
                      }}
                    >
                      <LeafletTooltip sticky>
                        <div className="font-sans text-[12px]">
                          <p className="font-semibold">{seg.road_name || seg.link_id}</p>
                          <p>
                            V/C {seg.vc_ratio.toFixed(2)} ({seg.state}) · {seg.travel_time_min.toFixed(2)} min
                          </p>
                          <p className="text-muted">Click segment to target incident</p>
                        </div>
                      </LeafletTooltip>
                    </Polyline>
                  ))}
                  {sim.incidents.map((inc) => (
                    <IncidentMarker
                      key={inc.id}
                      incident={inc}
                      onClear={handleDeleteIncident}
                    />
                  ))}
                </OsmMapBase>
              </div>

              {/* Top-left floating pill matching concept board */}
              <div className="pointer-events-none absolute top-3 left-3 z-[1000] rounded-control border border-border bg-surface/95 px-2.5 py-1 text-[12px] font-medium text-muted shadow-sm">
                Simulated BPR model - not a live feed
              </div>

              {/* Bottom-left floating legend matching concept board */}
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

            {/* Right column stack matching concept board */}
            <div className="flex flex-col gap-4 lg:col-span-4">
              <Panel
                title="Congestion index, 24 h"
                action={
                  <span className="text-[12px] font-medium text-muted tabular-nums">
                    peak {sim.peak_hour}
                  </span>
                }
              >
                <div className="h-[155px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart
                      data={sim.trend_24h}
                      margin={{ top: 6, right: 8, bottom: 0, left: -24 }}
                    >
                      <CartesianGrid stroke="#E3E8EE" vertical={false} />
                      <XAxis
                        dataKey="label"
                        interval={5}
                        tick={{ fill: '#5B6675', fontSize: 11 }}
                        tickLine={false}
                        axisLine={{ stroke: '#E3E8EE' }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        tick={{ fill: '#5B6675', fontSize: 11 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <ReferenceLine x={currentHourLabel} stroke="#64748B" strokeDasharray="3 3" />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '6px',
                          border: '1px solid #E3E8EE',
                          fontSize: '12px',
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="congestion_index"
                        name="Congestion index"
                        stroke="#1A73E8"
                        strokeWidth={2}
                        dot={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </Panel>

              <Panel title="Road conditions" bodyClassName="p-0">
                <div className="max-h-[200px] overflow-y-auto">
                  <table className="w-full text-left text-[13px]">
                    <thead className="sticky top-0 border-b border-border bg-surface text-[12px] font-medium text-muted">
                      <tr>
                        <th className="px-4 py-2">Road</th>
                        <th className="px-2 py-2">State</th>
                        <th className="px-4 py-2 text-right">V/C</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {sim.worst_corridors.slice(0, 6).map((row) => (
                        <tr key={row.road} className="hover:bg-page/60">
                          <td className="max-w-[160px] truncate px-4 py-2 text-ink" title={row.road}>
                            {row.road}
                          </td>
                          <td className="px-2 py-2">
                            <DataBadge tone={row.state}>
                              {row.state.charAt(0).toUpperCase() + row.state.slice(1)}
                            </DataBadge>
                          </td>
                          <td className="px-4 py-2 text-right tabular-nums text-ink">
                            {row.vc_max.toFixed(2)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Panel>

              <Panel
                title="Incidents"
                action={
                  sim.incidents.length > 0 && (
                    <button
                      type="button"
                      onClick={handleClearAll}
                      disabled={updating}
                      className="text-[12px] font-medium text-[#B91C1C] hover:underline disabled:opacity-60"
                    >
                      Clear all
                    </button>
                  )
                }
              >
                {sim.incidents.length === 0 ? (
                  <p className="mb-3 text-[12px] text-muted">
                    No active incidents. Click any colored road segment on the map or pick one
                    below to inject a capacity reduction.
                  </p>
                ) : (
                  <ol className="mb-3 space-y-2 text-[13px]">
                    {sim.incidents.map((inc, idx) => (
                      <li
                        key={inc.id}
                        className="flex items-start justify-between gap-2 rounded-control border border-border bg-page/50 px-2.5 py-1.5"
                      >
                        <div className="min-w-0">
                          <p className="text-ink">
                            {idx + 1}. {inc.label}, capacity set to{' '}
                            {Math.round(inc.capacity_multiplier * 100)}%
                          </p>
                          <p className="truncate text-[11px] text-muted">
                            {inc.road_name || inc.link_id}
                          </p>
                        </div>
                        <button
                          type="button"
                          aria-label={`Clear incident ${inc.label}`}
                          onClick={() => handleDeleteIncident(inc.id)}
                          disabled={updating}
                          className="shrink-0 rounded p-1 text-muted hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
                        >
                          <Trash2 size={13} />
                        </button>
                      </li>
                    ))}
                  </ol>
                )}

                <form onSubmit={handleAddIncident} className="space-y-2 border-t border-border pt-3">
                  <div>
                    <label
                      htmlFor={linkSelectId}
                      className="mb-1 block text-[11px] font-medium text-muted"
                    >
                      Target segment (or click map)
                    </label>
                    <select
                      id={linkSelectId}
                      value={selectedLinkId}
                      onChange={(e) => setSelectedLinkId(e.target.value)}
                      className="w-full rounded-control border border-border bg-surface px-2 py-1.5 text-[12px] text-ink"
                    >
                      {selectedLinkId &&
                        !sim.segments.slice(0, 60).some((s) => s.link_id === selectedLinkId) && (
                          <option value={selectedLinkId}>
                            {(sim.segments.find((s) => s.link_id === selectedLinkId)?.road_name ||
                              selectedLinkId)}{' '}
                            ({selectedLinkId})
                          </option>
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
                      <label
                        htmlFor={incTypeId}
                        className="mb-1 block text-[11px] font-medium text-muted"
                      >
                        Type
                      </label>
                      <select
                        id={incTypeId}
                        value={incidentType}
                        onChange={(e) => {
                          const nextType = e.target.value;
                          setIncidentType(nextType);
                          const preset = INCIDENT_PRESETS.find((p) => p.id === nextType);
                          if (preset) {
                            setIncidentLabel(preset.label);
                            setCapacityPct(preset.defaultCap);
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
                      <label
                        htmlFor={incLabelId}
                        className="mb-1 block text-[11px] font-medium text-muted"
                      >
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

                  <div className="flex items-center justify-between gap-2">
                    <button
                      type="submit"
                      disabled={updating}
                      className="inline-flex items-center gap-1 rounded-control bg-accent px-3 py-1.5 text-[12px] font-medium text-white hover:bg-[#1558B0] disabled:opacity-60"
                    >
                      <Plus size={13} /> Add incident
                    </button>
                    <Link
                      to="/planner"
                      className="text-[12px] font-medium text-accent hover:underline"
                    >
                      Verify re-routing →
                    </Link>
                  </div>

                  {incFeedback && (
                    <p className="text-[11px] text-muted">{incFeedback}</p>
                  )}
                </form>
              </Panel>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
