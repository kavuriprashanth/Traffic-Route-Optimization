import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Polyline, Tooltip as LeafletTooltip } from 'react-leaflet';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import PageHeader from '../components/layout/PageHeader.jsx';
import Panel from '../components/common/Panel.jsx';
import KpiCard from '../components/common/KpiCard.jsx';
import DataBadge from '../components/common/DataBadge.jsx';
import SourceTag from '../components/common/SourceTag.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';
import OsmMapBase, { IncidentMarker } from '../components/map/OsmMapBase.jsx';
import { fetchAnalyticsSummary, fetchRuns, fetchSimulation } from '../api/client.js';
import { useLiveTraffic } from '../hooks/liveTrafficContext.js';
import { useTheme } from '../hooks/themeContext.js';
import { CONGESTION_BANDS, HYDERABAD_CENTER } from '../lib/constants.js';
import { formatDistanceKm, formatDurationMinutes } from '../lib/formatters.js';
import { formatTimestampShort } from '../lib/dataHelpers.js';

export default function OverviewPage() {
  const { chartColors } = useTheme();
  const live = useLiveTraffic();

  const [sim, setSim] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [runs, setRuns] = useState(null);
  const [error, setError] = useState(null);

  const loadLocal = useCallback(async () => {
    try {
      const [simRes, analyticsRes, runsRes] = await Promise.all([
        fetchSimulation({
          network_id: 'hyderabad',
          include_segments: true,
          max_segments: 220,
        }),
        fetchAnalyticsSummary(),
        fetchRuns(8),
      ]);
      setSim(simRes);
      setAnalytics(analyticsRes);
      setRuns(runsRes);
      setError(null);
    } catch (err) {
      setError(err.message || 'Unable to reach Meridian API.');
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchSimulation({
        network_id: 'hyderabad',
        include_segments: true,
        max_segments: 220,
      }),
      fetchAnalyticsSummary(),
      fetchRuns(8),
    ])
      .then(([simRes, analyticsRes, runsRes]) => {
        if (!active) return;
        setSim(simRes);
        setAnalytics(analyticsRes);
        setRuns(runsRes);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || 'Unable to reach Meridian API.');
      });
    return () => {
      active = false;
    };
  }, []);

  const liveData = live.data;
  const kpis = liveData?.kpis;
  const sources = liveData?.sources || {};
  const hasLiveFlow = (liveData?.flow_segments?.length || 0) > 0;
  const isStale = Boolean(liveData?.stale);
  const speedTag = isStale ? 'STALE' : sources.avg_observed_speed_kmh || 'UNAVAILABLE';
  const congTag = isStale ? 'STALE' : sources.congestion_index || 'UNAVAILABLE';
  const incTag = isStale ? 'STALE' : sources.live_incident_count || 'UNAVAILABLE';

  const trendData = (liveData?.trend_history || []).length > 0
    ? liveData.trend_history.map((pt) => ({
        label: new Date(pt.recorded_at).toLocaleTimeString(undefined, {
          hour: '2-digit',
          minute: '2-digit',
        }),
        speed: pt.avg_speed_kmh,
        congestion: pt.congestion_index,
      }))
    : (sim?.trend_24h || []).map((pt) => ({
        label: pt.label,
        congestion: pt.congestion_index,
      }));

  const trendIsLive = (liveData?.trend_history || []).length > 0;

  const splitData = sim
    ? sim.condition_split.map((row) => ({
        name: row.state.charAt(0).toUpperCase() + row.state.slice(1),
        pct: row.pct,
        count: row.count,
        color: row.color,
      }))
    : [];

  const recentRoutes = runs?.route_requests || [];
  const recentBenchmarks = runs?.benchmark_runs || [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Overview"
        subtitle="Real-time TomTom observations combined with Meridian's modelled BPR layer."
        badge={liveData?.attribution || '© OpenStreetMap contributors'}
        action={
          <button
            type="button"
            onClick={() => {
              live.refresh(true);
              loadLocal();
            }}
            className="rounded-control border border-border bg-surface px-3 py-1.5 text-[12px] font-medium text-ink hover:bg-page"
          >
            Sync all
          </button>
        }
      />

      {error && (
        <StatusNotice tone="warning" title="Backend API unreachable">
          {error}. Start the FastAPI backend to load live observations, modelled BPR corridors, and
          stored run history.
        </StatusNotice>
      )}

      {liveData?.message && (
        <StatusNotice
          tone={isStale ? 'warning' : 'neutral'}
          title={`Provider notice (${liveData.connection_state})`}
        >
          {liveData.message}
        </StatusNotice>
      )}

      <section
        aria-label="Key metrics"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
      >
        <KpiCard
          label="Avg Observed Speed"
          value={
            kpis?.avg_observed_speed_kmh != null
              ? `${kpis.avg_observed_speed_kmh.toFixed(1)} km/h`
              : 'Unavailable'
          }
          caption={
            kpis?.avg_free_flow_speed_kmh != null
              ? `Free-flow ${kpis.avg_free_flow_speed_kmh.toFixed(1)} km/h`
              : 'No provider speed feed'
          }
          source={speedTag}
          formula="Arithmetic mean of TomTom Flow currentSpeed across active Hyderabad probes"
        />
        <KpiCard
          label="Congestion Index"
          value={
            kpis?.congestion_index != null
              ? `${kpis.congestion_index.toFixed(1)} / 100`
              : sim
                ? `${sim.congestion_index.toFixed(1)} / 100`
                : '—'
          }
          caption={
            kpis?.congestion_index != null
              ? `Speed-derived · Est. V/C ${kpis.mean_estimated_vc ?? '—'}`
              : 'Modelled BPR fallback'
          }
          source={kpis?.congestion_index != null ? congTag : 'MODELLED'}
          formula="mean(max(0, 1 - currentSpeed / freeFlowSpeed)) * 100"
        />
        <KpiCard
          label="Active Incidents"
          value={
            kpis?.live_incident_count != null && sources.live_incident_count === 'LIVE'
              ? String(kpis.live_incident_count)
              : String(kpis?.modelled_incident_count ?? 0)
          }
          caption={`Modelled BPR incidents: ${kpis?.modelled_incident_count ?? 0}`}
          source={sources.live_incident_count === 'LIVE' ? incTag : 'MODELLED'}
          formula="Live incidents from TomTom Incidents API v5; modelled incidents from user CRUD"
        />
        <KpiCard
          label="Observed Segments"
          value={
            kpis?.observed_segments
              ? `${kpis.observed_segments} / ${kpis.total_probes}`
              : '0'
          }
          caption={`Traffic volume: UNAVAILABLE`}
          source={kpis?.observed_segments ? speedTag : 'UNAVAILABLE'}
          formula="Hyderabad arterial probes returning live TomTom Flow data; vehicle count is not provided"
        />
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Panel
          title={hasLiveFlow ? 'Hyderabad live flow preview' : 'Hyderabad corridor preview (BPR)'}
          className="overflow-hidden lg:col-span-7"
          bodyClassName="p-0"
          action={
            <div className="flex items-center gap-3 text-[12px] font-medium">
              <SourceTag source={hasLiveFlow ? speedTag : 'MODELLED'} />
              <Link to="/planner" className="text-accent hover:underline">
                Route Planner
              </Link>
              <Link to="/traffic" className="text-muted hover:text-ink hover:underline">
                Traffic Intelligence
              </Link>
            </div>
          }
        >
          <div className="relative h-[360px] w-full">
            <OsmMapBase center={HYDERABAD_CENTER} zoom={12} preferCanvas>
              {hasLiveFlow
                ? liveData.flow_segments.map((seg) => (
                    <Polyline
                      key={seg.id}
                      positions={seg.coordinates}
                      pathOptions={{ color: seg.color, weight: 5, opacity: 0.92 }}
                    >
                      <LeafletTooltip sticky>
                        <div className="font-sans text-[12px]">
                          <p className="font-semibold">{seg.name}</p>
                          <p>
                            {seg.current_speed_kmh} / {seg.free_flow_speed_kmh} km/h · Est. V/C{' '}
                            {seg.estimated_vc ?? '—'}
                          </p>
                        </div>
                      </LeafletTooltip>
                    </Polyline>
                  ))
                : (sim?.segments || []).map((seg) => (
                    <Polyline
                      key={seg.link_id}
                      positions={seg.coordinates}
                      pathOptions={{ color: seg.color, weight: 3.5, opacity: 0.85 }}
                    />
                  ))}
              {(liveData?.live_incidents || []).slice(0, 25).map((inc) => (
                <IncidentMarker
                  key={inc.id}
                  incident={{
                    id: inc.id,
                    lat: inc.lat,
                    lng: inc.lng,
                    label: `${inc.category}: ${inc.label}`,
                    road_name: inc.road_name,
                    capacity_multiplier: inc.is_closure ? 0 : 0.5,
                  }}
                />
              ))}
              {(liveData?.modelled_incidents || []).map((inc) => (
                <IncidentMarker key={inc.id} incident={inc} />
              ))}
            </OsmMapBase>

            <div className="pointer-events-none absolute top-3 left-3 z-[1000] rounded-control border border-border bg-surface/95 px-2.5 py-1 text-[12px] font-medium text-muted shadow-sm">
              {hasLiveFlow
                ? `TomTom live flow (${liveData.kpis.observed_segments} corridors) + top 25 incidents`
                : 'Modelled BPR preview — no live flow available'}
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
            </div>
          </div>
        </Panel>

        <div className="flex flex-col gap-4 lg:col-span-5">
          <Panel
            title={trendIsLive ? 'Recorded congestion trend' : 'Diurnal BPR curve (24 h)'}
            action={<SourceTag source={trendIsLive ? 'ESTIMATED' : 'MODELLED'} />}
          >
            <div className="h-[156px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData} margin={{ top: 6, right: 8, bottom: 0, left: -18 }}>
                  <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="label"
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
                    dataKey="congestion"
                    name="Congestion index"
                    stroke={chartColors.accent}
                    strokeWidth={2}
                    dot={trendIsLive}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 text-[12px] text-muted">
              {trendIsLive
                ? `Logged from ${liveData.trend_history.length} TomTom snapshot(s). Last update: ${formatTimestampShort(liveData.last_updated_utc)}.`
                : `Modelled diurnal peak ${sim?.peak_hour || '—'}. Stored runs: ${(analytics?.total_route_requests || 0) + (analytics?.total_benchmark_runs || 0)}.`}
            </p>
          </Panel>

          <Panel
            title="Network condition split (BPR)"
            action={<SourceTag source="MODELLED" />}
          >
            <div className="h-[132px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={splitData}
                  layout="vertical"
                  margin={{ top: 0, right: 12, bottom: 0, left: 8 }}
                >
                  <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" horizontal={false} />
                  <XAxis
                    type="number"
                    domain={[0, 100]}
                    tickFormatter={(v) => `${v}%`}
                    tick={{ fill: chartColors.tick, fontSize: 11 }}
                    tickLine={false}
                    axisLine={{ stroke: chartColors.grid }}
                  />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={68}
                    tick={{ fill: chartColors.tooltipText, fontSize: 12 }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <Tooltip
                    formatter={(value, _name, item) => [
                      `${value}% (${item.payload.count.toLocaleString()} links)`,
                      item.payload.name,
                    ]}
                    contentStyle={{
                      backgroundColor: chartColors.tooltipBg,
                      borderRadius: '6px',
                      border: `1px solid ${chartColors.tooltipBorder}`,
                      color: chartColors.tooltipText,
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="pct" radius={[0, 4, 4, 0]} barSize={16}>
                    {splitData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel
          title="Recent route requests"
          bodyClassName="p-0"
          action={
            <Link to="/planner" className="text-[12px] font-medium text-accent hover:underline">
              Plan route
            </Link>
          }
        >
          {recentRoutes.length === 0 ? (
            <p className="px-4 py-6 text-[13px] text-muted">
              No route requests stored yet. Run a query in Route Planner to populate this table.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="border-b border-border bg-surface-muted text-[12px] font-medium text-muted">
                  <tr>
                    <th className="px-4 py-2.5">Trip</th>
                    <th className="px-3 py-2.5">Mode</th>
                    <th className="px-3 py-2.5">ETA</th>
                    <th className="px-3 py-2.5">Distance</th>
                    <th className="px-4 py-2.5">Provider</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {recentRoutes.map((req) => (
                    <tr key={req.id} className="hover:bg-page/60">
                      <td className="px-4 py-2.5">
                        <span className="font-medium text-ink">
                          {req.origin_label ||
                            `${req.origin_lat.toFixed(3)}, ${req.origin_lng.toFixed(3)}`}
                        </span>
                        <span className="text-muted"> → </span>
                        <span className="text-ink">
                          {req.destination_label ||
                            `${req.dest_lat.toFixed(3)}, ${req.dest_lng.toFixed(3)}`}
                        </span>
                      </td>
                      <td className="px-3 py-2.5 capitalize text-muted">{req.mode}</td>
                      <td className="px-3 py-2.5 tabular-nums">
                        {formatDurationMinutes(req.duration_min)}
                      </td>
                      <td className="px-3 py-2.5 tabular-nums">
                        {formatDistanceKm(req.distance_km)}
                      </td>
                      <td className="px-4 py-2.5">
                        <DataBadge>{req.provider}</DataBadge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <Panel
          title="Recent benchmark runs"
          bodyClassName="p-0"
          action={
            <Link to="/benchmark" className="text-[12px] font-medium text-accent hover:underline">
              Open Lab
            </Link>
          }
        >
          {recentBenchmarks.length === 0 ? (
            <p className="px-4 py-6 text-[13px] text-muted">
              No benchmark runs stored yet. Runs executed in Benchmark Arena appear here.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="border-b border-border bg-surface-muted text-[12px] font-medium text-muted">
                  <tr>
                    <th className="px-4 py-2.5">Network</th>
                    <th className="px-3 py-2.5">Seed</th>
                    <th className="px-3 py-2.5">Fleet</th>
                    <th className="px-3 py-2.5">Repeats</th>
                    <th className="px-4 py-2.5">Recorded</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {recentBenchmarks.map((run) => (
                    <tr key={run.id} className="hover:bg-page/60">
                      <td className="px-4 py-2.5 font-medium text-ink">{run.network_id}</td>
                      <td className="px-3 py-2.5 tabular-nums text-muted">{run.seed}</td>
                      <td className="px-3 py-2.5 tabular-nums">{run.fleet_size}</td>
                      <td className="px-3 py-2.5 tabular-nums">{run.repeats}</td>
                      <td className="px-4 py-2.5 text-[12px] text-muted">
                        {formatTimestampShort(run.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
