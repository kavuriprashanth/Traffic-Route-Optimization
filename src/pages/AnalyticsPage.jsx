import { useCallback, useEffect, useState } from 'react';
import { Download, RefreshCw } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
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
import { fetchAnalyticsSummary } from '../api/client.js';
import { useTheme } from '../hooks/themeContext.js';
import { buildCsv, formatCo2Kg } from '../lib/dataHelpers.js';
import { downloadCsv, downloadJson } from '../lib/download.js';
import { SOLVER_COLOR_MAP } from '../lib/labConstants.js';

export default function AnalyticsPage() {
  const { chartColors } = useTheme();
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAnalyticsSummary();
      setSummary(data);
    } catch (err) {
      setError(err.message || 'Unable to load analytics summary.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchAnalyticsSummary()
      .then((data) => {
        if (!active) return;
        setSummary(data);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || 'Unable to load analytics summary.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleExportCsv = () => {
    if (!summary) return;
    const headers = ['algorithm', 'runs', 'mean_gap_to_bound_pct', 'mean_runtime_ms'];
    const rows = summary.solver_summary.map((s) => [
      s.algorithm,
      s.runs,
      s.mean_gap_to_bound_pct,
      s.mean_runtime_ms,
    ]);
    downloadCsv('meridian-analytics-solvers.csv', buildCsv(headers, rows));
  };

  const providerRows = summary
    ? Object.entries(summary.provider_breakdown || {}).map(([name, count]) => ({
        name,
        count,
      }))
    : [];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Analytics"
        subtitle="Aggregates strictly from stored SQLite runs and simulated demand, with every formula documented."
        badge="Stored runs · Simulated BPR"
        action={
          <div className="flex items-center gap-2">
            {summary && (
              <>
                <button
                  type="button"
                  onClick={() => downloadJson('meridian-analytics.json', summary)}
                  className="inline-flex items-center gap-1 rounded-control border border-border bg-surface px-2.5 py-1.5 text-[12px] font-medium text-ink hover:bg-page"
                >
                  <Download size={13} /> JSON
                </button>
                <button
                  type="button"
                  onClick={handleExportCsv}
                  className="inline-flex items-center gap-1 rounded-control border border-border bg-surface px-2.5 py-1.5 text-[12px] font-medium text-ink hover:bg-page"
                >
                  <Download size={13} /> CSV
                </button>
              </>
            )}
            <button
              type="button"
              onClick={refresh}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-control border border-border bg-surface px-2.5 py-1.5 text-[12px] font-medium text-ink hover:bg-page disabled:opacity-60"
            >
              <RefreshCw size={13} className={loading ? 'animate-spin' : ''} />
              Refresh
            </button>
          </div>
        }
      />

      {error && (
        <StatusNotice tone="warning" title="Analytics unavailable">
          {error}
        </StatusNotice>
      )}

      {!error && loading && !summary && (
        <StatusNotice tone="neutral" title="Loading aggregates">
          Querying `/api/v1/analytics/summary`...
        </StatusNotice>
      )}

      {summary && (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label="Benchmark Runs"
              value={String(summary.total_benchmark_runs)}
              caption="Stored in SQLite"
              formula="COUNT(*) from benchmark_runs"
            />
            <KpiCard
              label="Route Requests"
              value={String(summary.total_route_requests)}
              caption="Stored in SQLite"
              formula="COUNT(*) from route_requests"
            />
            <KpiCard
              label="Total Routed Distance"
              value={`${summary.route_totals.distance_km.toFixed(1)} km`}
              caption={`Avg delay ${summary.route_totals.avg_delay_min.toFixed(1)} min`}
              formula="SUM(distance_km) across stored route_requests"
            />
            <KpiCard
              label="Total Estimated CO₂"
              value={formatCo2Kg(summary.route_totals.co2_kg)}
              caption="Illustrative emission factor"
              formula={summary.formulas?.co2_kg}
            />
          </section>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <Panel title="Mean gap to Frank-Wolfe SO bound (%)" className="lg:col-span-7">
              {summary.solver_summary.length === 0 ? (
                <p className="py-8 text-[13px] text-muted">
                  No stored benchmark runs yet. Run an experiment in Algorithm Comparison or
                  Benchmark Arena to populate solver aggregates.
                </p>
              ) : (
                <div className="h-[240px] w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={summary.solver_summary}
                      margin={{ top: 8, right: 12, bottom: 0, left: -12 }}
                    >
                      <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" vertical={false} />
                      <XAxis
                        dataKey="algorithm"
                        tick={{ fill: chartColors.tick, fontSize: 11 }}
                        tickLine={false}
                        axisLine={{ stroke: chartColors.grid }}
                      />
                      <YAxis
                        tickFormatter={(v) => `${v}%`}
                        tick={{ fill: chartColors.tick, fontSize: 11 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip
                        formatter={(val) => [`+${Number(val).toFixed(2)}%`, 'Mean gap to bound']}
                        contentStyle={{
                          backgroundColor: chartColors.tooltipBg,
                          borderRadius: '6px',
                          border: `1px solid ${chartColors.tooltipBorder}`,
                          color: chartColors.tooltipText,
                          fontSize: '12px',
                        }}
                      />
                      <Bar dataKey="mean_gap_to_bound_pct" radius={[4, 4, 0, 0]} barSize={36}>
                        {summary.solver_summary.map((row) => (
                          <Cell
                            key={row.algorithm}
                            fill={SOLVER_COLOR_MAP[row.algorithm] || '#64748B'}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Panel>

            <Panel title="Recorded route requests by hour" className="lg:col-span-5">
              <div className="h-[240px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={summary.requests_by_hour}
                    margin={{ top: 8, right: 8, bottom: 0, left: -24 }}
                  >
                    <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="hour"
                      interval={3}
                      tickFormatter={(h) => `${h}:00`}
                      tick={{ fill: chartColors.tick, fontSize: 11 }}
                      tickLine={false}
                      axisLine={{ stroke: chartColors.grid }}
                    />
                    <YAxis
                      allowDecimals={false}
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
                    <Bar dataKey="count" name="Requests" fill="#64748B" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Panel title="Solver aggregate table" bodyClassName="p-0">
              {summary.solver_summary.length === 0 ? (
                <p className="px-4 py-5 text-[13px] text-muted">No solver records yet.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-[13px]">
                    <thead className="border-b border-border bg-surface-muted text-[12px] font-medium text-muted">
                      <tr>
                        <th className="px-4 py-2">Solver</th>
                        <th className="px-3 py-2 text-right">Runs</th>
                        <th className="px-3 py-2 text-right">Mean Gap %</th>
                        <th className="px-4 py-2 text-right">Mean Runtime (ms)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {summary.solver_summary.map((row) => (
                        <tr key={row.algorithm}>
                          <td className="px-4 py-2 font-medium text-ink">{row.algorithm}</td>
                          <td className="px-3 py-2 text-right tabular-nums text-muted">{row.runs}</td>
                          <td className="px-3 py-2 text-right tabular-nums">
                            +{row.mean_gap_to_bound_pct.toFixed(2)}%
                          </td>
                          <td className="px-4 py-2 text-right tabular-nums">
                            {row.mean_runtime_ms.toFixed(2)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel title="Routing provider breakdown">
              {providerRows.length === 0 ? (
                <p className="text-[13px] text-muted">No routed trips recorded yet.</p>
              ) : (
                <ul className="space-y-2">
                  {providerRows.map((p) => (
                    <li
                      key={p.name}
                      className="flex items-center justify-between border-b border-border pb-2 text-[13px] last:border-b-0 last:pb-0"
                    >
                      <DataBadge>{p.name}</DataBadge>
                      <span className="font-semibold tabular-nums text-ink">{p.count}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>

          <Panel title="Metric formulas (reproducibility reference)">
            <dl className="grid grid-cols-1 gap-3 text-[13px] md:grid-cols-2">
              {Object.entries(summary.formulas || {}).map(([key, formula]) => (
                <div key={key} className="rounded-control border border-border bg-page/60 px-3 py-2">
                  <dt className="text-[12px] font-semibold text-ink">{key}</dt>
                  <dd className="mt-0.5 font-mono text-[12px] text-muted">{formula}</dd>
                </div>
              ))}
              <div className="rounded-control border border-border bg-page/60 px-3 py-2">
                <dt className="text-[12px] font-semibold text-ink">tstt</dt>
                <dd className="mt-0.5 font-mono text-[12px] text-muted">
                  sum_e (v_e * t_e(v_e)) over all loaded links
                </dd>
              </div>
              <div className="rounded-control border border-border bg-page/60 px-3 py-2">
                <dt className="text-[12px] font-semibold text-ink">cost_index</dt>
                <dd className="mt-0.5 font-mono text-[12px] text-muted">
                  (TSTT_solver / LB_FW_SO) * 100 (100 = certified lower bound)
                </dd>
              </div>
            </dl>
          </Panel>
        </>
      )}
    </div>
  );
}
