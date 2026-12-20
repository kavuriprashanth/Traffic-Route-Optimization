import { useId, useState } from 'react';
import { Play } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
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
import KpiCard from '../components/common/KpiCard.jsx';
import DataBadge from '../components/common/DataBadge.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';
import SchematicNetworkDiagram from '../components/lab/SchematicNetworkDiagram.jsx';
import { runComparison } from '../api/client.js';
import { useTheme } from '../hooks/themeContext.js';
import { HONEST_LABELS } from '../lib/constants.js';
import {
  NETWORK_OPTIONS,
  SOLVER_COLOR_MAP,
  mergeConvergenceSeries,
} from '../lib/labConstants.js';

export default function AlgorithmComparisonPage() {
  const { chartColors } = useTheme();
  const netId = useId();
  const fleetId = useId();
  const scaleId = useId();
  const kId = useId();
  const seedId = useId();

  const [networkId, setNetworkId] = useState('sioux_falls');
  const [fleetSize, setFleetSize] = useState(30);
  const [demandScale, setDemandScale] = useState(1.0);
  const [kPaths, setKPaths] = useState(4);
  const [seed, setSeed] = useState(42);

  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);

  const handleRun = async (event) => {
    event.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const res = await runComparison({
        network_id: networkId,
        solvers: ['DIJKSTRA', 'ASTAR', 'CGA', 'QIGA', 'QUBO'],
        fleet_size: Number(fleetSize),
        demand_scale: Number(demandScale),
        k_paths: Number(kPaths),
        seed: Number(seed),
        repeats: 1,
        pop_size: 20,
        max_generations: 30,
        qubo_steps: 400,
        qubo_reads: 2,
      });
      setResult(res);
    } catch (err) {
      setError(err.message || 'Comparison request failed.');
    } finally {
      setRunning(false);
    }
  };

  const bound = result?.reference_bound?.so_lower_bound_tstt || 0;
  const convergenceData = result ? mergeConvergenceSeries(result.convergence) : [];
  const runtimeData = result
    ? result.leaderboard.map((row) => ({
        algorithm: row.algorithm,
        runtimeMs: row.runtime_mean_ms,
        color: SOLVER_COLOR_MAP[row.algorithm] || '#64748B',
      }))
    : [];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Algorithm Comparison"
        subtitle="Compare Dijkstra, A*, Classical GA, QIGA, and QUBO on one scenario against the Frank-Wolfe reference bound."
        badge={HONEST_LABELS.quantumNote}
      />

      <StatusNotice tone="warning" title="Quantum-inspired = classical CPU">
        QIGA (q-bit angle rotation) and QUBO (Metropolis simulated annealing) are classical
        algorithms executed on a normal CPU. No quantum hardware is used. If a metaheuristic loses
        to Dijkstra or Classical GA on a scenario, the raw result is shown unchanged.
      </StatusNotice>

      <Panel title="Scenario configuration">
        <form onSubmit={handleRun} className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="lg:col-span-2">
            <label htmlFor={netId} className="mb-1 block text-[12px] font-medium text-muted">
              Network
            </label>
            <select
              id={netId}
              value={networkId}
              onChange={(e) => setNetworkId(e.target.value)}
              className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] text-ink"
            >
              {NETWORK_OPTIONS.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor={fleetId} className="mb-1 block text-[12px] font-medium text-muted">
              Fleet size
            </label>
            <input
              id={fleetId}
              type="number"
              min={4}
              max={80}
              value={fleetSize}
              onChange={(e) => setFleetSize(e.target.value)}
              className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums text-ink"
            />
          </div>

          <div>
            <label htmlFor={scaleId} className="mb-1 block text-[12px] font-medium text-muted">
              Demand scale
            </label>
            <input
              id={scaleId}
              type="number"
              min={0.2}
              max={3.0}
              step={0.1}
              value={demandScale}
              onChange={(e) => setDemandScale(e.target.value)}
              className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums text-ink"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label htmlFor={kId} className="mb-1 block text-[12px] font-medium text-muted">
                Yen k
              </label>
              <input
                id={kId}
                type="number"
                min={1}
                max={6}
                value={kPaths}
                onChange={(e) => setKPaths(e.target.value)}
                className="w-full rounded-control border border-border bg-surface px-2 py-1.5 text-[13px] tabular-nums text-ink"
              />
            </div>
            <div>
              <label htmlFor={seedId} className="mb-1 block text-[12px] font-medium text-muted">
                Seed
              </label>
              <input
                id={seedId}
                type="number"
                min={0}
                value={seed}
                onChange={(e) => setSeed(e.target.value)}
                className="w-full rounded-control border border-border bg-surface px-2 py-1.5 text-[13px] tabular-nums text-ink"
              />
            </div>
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={running}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-control bg-accent px-3 py-2 text-[13px] font-medium text-white hover:bg-[#1558B0] disabled:opacity-60"
            >
              <Play size={14} />
              {running ? 'Running...' : 'Run comparison'}
            </button>
          </div>
        </form>
      </Panel>

      {error && (
        <StatusNotice tone="warning" title="Comparison failed">
          {error}
        </StatusNotice>
      )}

      {!result && !running && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <StatusNotice tone="neutral" title="No comparison run yet">
              Click <strong>Run comparison</strong> above to execute all five solvers on the shared
              backend engine and compute the Frank-Wolfe SO lower bound.
            </StatusNotice>
          </div>
          {networkId === 'sioux_falls' && (
            <Panel title="Sioux Falls TNTP layout" className="lg:col-span-5">
              <SchematicNetworkDiagram networkId="sioux_falls" />
            </Panel>
          )}
        </div>
      )}

      {result && (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label="FW-SO Lower Bound"
              value={result.reference_bound.so_lower_bound_tstt.toLocaleString(undefined, {
                maximumFractionDigits: 1,
              })}
              caption="Certified convex lower bound"
              formula="max_k [TSTT(v^k) + sum mc_e(v^k)(y_e^k - v_e^k)]"
            />
            <KpiCard
              label="FW-SO TSTT"
              value={result.reference_bound.so_tstt.toLocaleString(undefined, {
                maximumFractionDigits: 1,
              })}
              caption={`+${result.reference_bound.so_gap_pct.toFixed(2)}% vs LB`}
              formula="Frank-Wolfe System Optimum primal objective"
            />
            <KpiCard
              label="FW-UE TSTT"
              value={result.reference_bound.ue_tstt.toLocaleString(undefined, {
                maximumFractionDigits: 1,
              })}
              caption={`+${result.reference_bound.ue_gap_pct.toFixed(2)}% vs LB`}
              formula="Frank-Wolfe User Equilibrium (Wardrop 1st)"
            />
            <KpiCard
              label="QUBO Problem Size"
              value={
                result.qubo_size
                  ? `${result.qubo_size.num_variables} vars`
                  : '—'
              }
              caption={
                result.qubo_size
                  ? `${result.qubo_size.num_quadratic} quadratic · density ${result.qubo_size.density}`
                  : 'QUBO not selected'
              }
              formula="Binary variables x_{i,j} = sum of Yen candidate counts"
            />
          </section>

          <Panel
            title="Results table (sorted by TSTT)"
            bodyClassName="p-0"
            action={
              <DataBadge tone={result.coordinate_system === 'schematic' ? 'neutral' : 'accent'}>
                {result.network_id} · {result.coordinate_system}
              </DataBadge>
            }
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="border-b border-border bg-surface-muted text-[12px] font-medium text-muted">
                  <tr>
                    <th className="px-4 py-2.5">Solver</th>
                    <th className="px-3 py-2.5">Execution</th>
                    <th className="px-3 py-2.5 text-right">TSTT</th>
                    <th className="px-3 py-2.5 text-right">Cost Index</th>
                    <th className="px-3 py-2.5 text-right">Gap to Bound</th>
                    <th className="px-3 py-2.5 text-right">Max V/C</th>
                    <th className="px-4 py-2.5 text-right">Runtime (ms)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {result.leaderboard.map((row) => {
                    const costIndex = bound > 0 ? (row.tstt_mean / bound) * 100 : 100;
                    return (
                      <tr key={row.algorithm} className="hover:bg-page/60">
                        <td className="px-4 py-2.5">
                          <span className="inline-flex items-center gap-2 font-medium text-ink">
                            <span
                              className="inline-block h-2.5 w-2.5 rounded-sm"
                              style={{ backgroundColor: SOLVER_COLOR_MAP[row.algorithm] }}
                            />
                            {row.algorithm}
                          </span>
                          <p className="text-[11px] text-muted">{row.label}</p>
                        </td>
                        <td className="px-3 py-2.5">
                          <DataBadge>{row.execution_mode}</DataBadge>
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums text-ink">
                          {row.tstt_mean.toLocaleString(undefined, { maximumFractionDigits: 1 })}
                        </td>
                        <td
                          className="px-3 py-2.5 text-right tabular-nums text-ink"
                          title="Cost Index = (TSTT / FW-SO Lower Bound) × 100"
                        >
                          {costIndex.toFixed(2)}
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums text-ink">
                          +{row.gap_mean_pct.toFixed(2)}%
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums text-ink">
                          {row.max_vc_mean.toFixed(2)}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-ink">
                          {row.runtime_mean_ms.toFixed(2)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Panel>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <Panel title="Convergence (best TSTT per iteration)" className="lg:col-span-7">
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={convergenceData} margin={{ top: 8, right: 12, bottom: 0, left: 6 }}>
                    <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="step"
                      tick={{ fill: chartColors.tick, fontSize: 11 }}
                      tickLine={false}
                      axisLine={{ stroke: chartColors.grid }}
                    />
                    <YAxis
                      tick={{ fill: chartColors.tick, fontSize: 11 }}
                      tickLine={false}
                      axisLine={false}
                      width={70}
                      tickFormatter={(v) =>
                        v >= 1_000_000
                          ? `${(v / 1_000_000).toFixed(1)}M`
                          : v >= 1_000
                            ? `${(v / 1_000).toFixed(0)}k`
                            : String(v)
                      }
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
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    {bound > 0 && (
                      <ReferenceLine
                        y={bound}
                        stroke="#16A34A"
                        strokeDasharray="4 4"
                        label={{
                          value: 'FW-SO LB',
                          position: 'insideBottomRight',
                          fill: '#15803D',
                          fontSize: 11,
                        }}
                      />
                    )}
                    {result.solvers.map((algo) => (
                      <Line
                        key={algo}
                        type="monotone"
                        dataKey={algo}
                        stroke={SOLVER_COLOR_MAP[algo] || '#64748B'}
                        strokeWidth={2}
                        dot={false}
                        connectNulls
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Panel>

            <Panel title="Runtime (ms)" className="lg:col-span-5">
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={runtimeData} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
                    <CartesianGrid stroke={chartColors.grid} strokeDasharray="3 3" vertical={false} />
                    <XAxis
                      dataKey="algorithm"
                      tick={{ fill: chartColors.tick, fontSize: 11 }}
                      tickLine={false}
                      axisLine={{ stroke: chartColors.grid }}
                    />
                    <YAxis
                      tick={{ fill: chartColors.tick, fontSize: 11 }}
                      tickLine={false}
                      axisLine={false}
                    />
                    <Tooltip
                      formatter={(value) => [`${Number(value).toFixed(2)} ms`, 'Runtime']}
                      contentStyle={{
                        backgroundColor: chartColors.tooltipBg,
                        borderRadius: '6px',
                        border: `1px solid ${chartColors.tooltipBorder}`,
                        color: chartColors.tooltipText,
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="runtimeMs" radius={[4, 4, 0, 0]} barSize={32}>
                      {runtimeData.map((entry) => (
                        <Cell key={entry.algorithm} fill={entry.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
