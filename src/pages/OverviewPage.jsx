import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Polyline } from 'react-leaflet';
import { RefreshCw } from 'lucide-react';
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
import StatusNotice from '../components/common/StatusNotice.jsx';
import OsmMapBase, { IncidentMarker } from '../components/map/OsmMapBase.jsx';
import { fetchAnalyticsSummary, fetchRuns, fetchSimulation } from '../api/client.js';
import { CONGESTION_BANDS, HONEST_LABELS, HYDERABAD_CENTER } from '../lib/constants.js';
import { formatDistanceKm, formatDurationMinutes, formatRatio } from '../lib/formatters.js';
import { formatClockHour, formatTimestampShort } from '../lib/dataHelpers.js';

export default function OverviewPage() {
  const [sim, setSim] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [runs, setRuns] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [simRes, analyticsRes, runsRes] = await Promise.all([
        fetchSimulation({
          network_id: 'hyderabad',
          include_segments: true,
          max_segments: 260,
        }),
        fetchAnalyticsSummary(),
        fetchRuns(8),
      ]);
      setSim(simRes);
      setAnalytics(analyticsRes);
      setRuns(runsRes);
    } catch (err) {
      setError(err.message || 'Unable to reach Meridian API.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchSimulation({
        network_id: 'hyderabad',
        include_segments: true,
        max_segments: 260,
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
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const hourlyData = sim
    ? sim.trend_24h.map((pt) => ({
        label: pt.label,
        congestionIndex: pt.congestion_index,
        requests: analytics?.requests_by_hour?.[pt.hour]?.count || 0,
      }))
    : [];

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
  const totalStored =
    (analytics?.total_route_requests || 0) + (analytics?.total_benchmark_runs || 0);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Overview"
        subtitle="Corridor conditions, hourly simulated demand, and recent session activity."
        badge={HONEST_LABELS.trafficModel}
        action={
          <button
            type="button"
            onClick={loadData}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-control border border-border bg-surface px-3 py-1.5 text-[12px] font-medium text-ink hover:bg-page disabled:opacity-60"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
            Refresh
          </button>
        }
      />

      {error && (
        <StatusNotice tone="warning" title="Backend API unreachable">
          {error}. Start the FastAPI service on port 8000 to view simulated BPR metrics, corridor
          segments, and stored run history. No placeholder figures are shown while offline.
        </StatusNotice>
      )}

      {!error && loading && !sim && (
        <StatusNotice tone="neutral" title="Loading live API snapshot">
          Fetching simulated BPR traffic state and SQLite run history from `/api/v1`...
        </StatusNotice>
      )}

      {sim && (
        <>
          <section aria-label="Key metrics" className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label="Mean V/C Ratio"
              value={formatRatio(sim.mean_vc, 2)}
              caption={`Simulated at ${formatClockHour(sim.hour)} · peak ${sim.peak_hour}`}
              formula="Mean across all Hyderabad links of volume / effective_capacity"
            />
            <KpiCard
              label="Congestion Index"
              value={`${sim.congestion_index.toFixed(1)}`}
              caption={`0–100 scale · ${sim.link_count.toLocaleString()} links`}
              formula="min(100, mean_vc * 100) from simulated BPR state"
            />
            <KpiCard
              label="Active Incidents"
              value={String(sim.incidents.length)}
              caption={`Weather capacity ${Math.round(sim.weather_factor * 100)}%`}
              formula="Active capacity-reducing events registered via /api/v1/incidents"
            />
            <KpiCard
              label="Stored Runs"
              value={String(totalStored)}
              caption={`${analytics?.total_route_requests || 0} routes · ${analytics?.total_benchmark_runs || 0} benchmarks`}
              formula="Persisted rows in SQLite run_store"
            />
          </section>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <Panel
              title="Hyderabad corridor preview"
              className="lg:col-span-7 overflow-hidden"
              bodyClassName="p-0"
              action={
                <div className="flex items-center gap-3 text-[12px] font-medium">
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
                <OsmMapBase center={HYDERABAD_CENTER} zoom={12}>
                  {sim.segments.map((seg) => (
                    <Polyline
                      key={seg.link_id}
                      positions={seg.coordinates}
                      pathOptions={{
                        color: seg.color,
                        weight: seg.has_incident ? 5 : 3.5,
                        opacity: 0.85,
                      }}
                    />
                  ))}
                  {sim.incidents.map((inc) => (
                    <IncidentMarker key={inc.id} incident={inc} />
                  ))}
                </OsmMapBase>

                <div className="pointer-events-none absolute top-3 left-3 z-[1000] rounded-control border border-border bg-surface/95 px-2.5 py-1 text-[12px] font-medium text-muted shadow-sm">
                  Simulated BPR model — top {sim.segments.length} arterial segments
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
                title="Activity by hour (simulated index)"
                action={
                  <span className="text-[12px] font-medium text-muted">
                    peak {sim.peak_hour}
                  </span>
                }
              >
                <div className="h-[156px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={hourlyData} margin={{ top: 6, right: 8, bottom: 0, left: -18 }}>
                      <CartesianGrid stroke="#E3E8EE" strokeDasharray="3 3" vertical={false} />
                      <XAxis
                        dataKey="label"
                        tick={{ fill: '#5B6675', fontSize: 11 }}
                        interval={5}
                        tickLine={false}
                        axisLine={{ stroke: '#E3E8EE' }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        tick={{ fill: '#5B6675', fontSize: 11 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip
                        contentStyle={{
                          borderRadius: '6px',
                          border: '1px solid #E3E8EE',
                          fontSize: '12px',
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="congestionIndex"
                        name="Congestion index"
                        stroke="#1A73E8"
                        strokeWidth={2}
                        dot={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
                <p className="mt-2 text-[12px] text-muted">
                  Bimodal simulated curve. Stored route requests total:{' '}
                  <span className="font-medium text-ink">
                    {analytics?.total_route_requests || 0}
                  </span>
                  .
                </p>
              </Panel>

              <Panel title="Traffic-condition split">
                <div className="h-[132px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={splitData}
                      layout="vertical"
                      margin={{ top: 0, right: 12, bottom: 0, left: 8 }}
                    >
                      <CartesianGrid stroke="#E3E8EE" strokeDasharray="3 3" horizontal={false} />
                      <XAxis
                        type="number"
                        domain={[0, 100]}
                        tickFormatter={(v) => `${v}%`}
                        tick={{ fill: '#5B6675', fontSize: 11 }}
                        tickLine={false}
                        axisLine={{ stroke: '#E3E8EE' }}
                      />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={66}
                        tick={{ fill: '#1F2937', fontSize: 12 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip
                        formatter={(value, _name, item) => [
                          `${value}% (${item.payload.count.toLocaleString()} links)`,
                          item.payload.name,
                        ]}
                        contentStyle={{
                          borderRadius: '6px',
                          border: '1px solid #E3E8EE',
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
                    <thead className="border-b border-border text-[12px] font-medium text-muted">
                      <tr>
                        <th className="px-4 py-2.5">Trip</th>
                        <th className="px-3 py-2.5">Mode</th>
                        <th className="px-3 py-2.5">Duration</th>
                        <th className="px-3 py-2.5">Distance</th>
                        <th className="px-4 py-2.5">Provider</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {recentRoutes.map((req) => (
                        <tr key={req.id} className="hover:bg-page/60">
                          <td className="px-4 py-2.5">
                            <span className="font-medium text-ink">
                              {req.origin_label || `${req.origin_lat.toFixed(3)}, ${req.origin_lng.toFixed(3)}`}
                            </span>
                            <span className="text-muted"> → </span>
                            <span className="text-ink">
                              {req.destination_label || `${req.dest_lat.toFixed(3)}, ${req.dest_lng.toFixed(3)}`}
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
                    <thead className="border-b border-border text-[12px] font-medium text-muted">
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
        </>
      )}
    </div>
  );
}
