import { useId, useState } from 'react';
import { Download, Play } from 'lucide-react';
import {
  CartesianGrid,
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
import DataBadge from '../components/common/DataBadge.jsx';
import StatusNotice from '../components/common/StatusNotice.jsx';
import SchematicNetworkDiagram from '../components/lab/SchematicNetworkDiagram.jsx';
import { runBenchmark } from '../api/client.js';
import { useTheme } from '../hooks/themeContext.js';
import { HONEST_LABELS } from '../lib/constants.js';
import { buildCsv } from '../lib/dataHelpers.js';
import { downloadCsv, downloadJson } from '../lib/download.js';
import {
  NETWORK_OPTIONS,
  SOLVER_COLOR_MAP,
  SOLVER_OPTIONS,
  mergeConvergenceSeries,
} from '../lib/labConstants.js';

export default function BenchmarkArenaPage() {
  const { chartColors } = useTheme();
  const netId = useId();
  const fleetId = useId();
  const scaleId = useId();
  const kId = useId();
  const seedId = useId();
  const repeatsId = useId();
  const popId = useId();
  const genId = useId();
  const quboStepsId = useId();

  const [networkId, setNetworkId] = useState('sioux_falls');
  const [selectedSolvers, setSelectedSolvers] = useState(
    SOLVER_OPTIONS.map((s) => s.id)
  );
  const [fleetSize, setFleetSize] = useState(30);
  const [demandScale, setDemandScale] = useState(1.2);
  const [kPaths, setKPaths] = useState(4);
  const [seed, setSeed] = useState(42);
  const [repeats, setRepeats] = useState(3);
  const [popSize, setPopSize] = useState(16);
  const [maxGenerations, setMaxGenerations] = useState(25);
  const [quboSteps, setQuboSteps] = useState(350);

  const [result, setResult] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);

  const toggleSolver = (solverId) => {
    setSelectedSolvers((prev) =>
      prev.includes(solverId)
        ? prev.length > 1
          ? prev.filter((id) => id !== solverId)
          : prev
        : [...prev, solverId]
    );
  };

  const handleRun = async (event) => {
    event.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const res = await runBenchmark({
        network_id: networkId,
        solvers: selectedSolvers,
        fleet_size: Number(fleetSize),
        demand_scale: Number(demandScale),
        k_paths: Number(kPaths),
        seed: Number(seed),
        repeats: Number(repeats),
        pop_size: Number(popSize),
        max_generations: Number(maxGenerations),
        qubo_steps: Number(quboSteps),
        qubo_reads: 2,
      });
      setResult(res);
    } catch (err) {
      setError(err.message || 'Benchmark execution failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleExportJson = () => {
    if (!result) return;
    downloadJson(
      `meridian-benchmark-${result.network_id}-seed${result.seed}.json`,
      result
    );
  };

  const handleExportCsv = () => {
    if (!result) return;
    const headers = [
      'rank',
      'algorithm',
      'execution_mode',
      'repeats',
      'tstt_mean',
      'tstt_ci95',
      'gap_mean_pct',
      'gap_ci95_pct',
      'max_vc_mean',
      'runtime_mean_ms',
      'runtime_ci95_ms',
      'valid_route_pct',
    ];
    const rows = result.leaderboard.map((row, idx) => [
      idx + 1,
      row.algorithm,
      row.execution_mode,
      row.repeats,
      row.tstt_mean,
      row.tstt_ci95,
      row.gap_mean_pct,
      row.gap_ci95_pct,
      row.max_vc_mean,
      row.runtime_mean_ms,
      row.runtime_ci95_ms,
      row.valid_route_pct,
    ]);
    downloadCsv(
      `meridian-benchmark-${result.network_id}-seed${result.seed}.csv`,
      buildCsv(headers, rows)
    );
  };

  const convergenceData = result ? mergeConvergenceSeries(result.convergence) : [];
  const bound = result?.reference_bound?.so_lower_bound_tstt || 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Benchmark Arena"
        subtitle="Seed-reproducible multi-repeat experiments with 95% Student-t confidence intervals and exports."
        badge={HONEST_LABELS.quantumNote}
        action={
          result && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleExportJson}
                className="inline-flex items-center gap-1.5 rounded-control border border-border bg-surface px-2.5 py-1.5 text-[12px] font-medium text-ink hover:bg-page"
              >
                <Download size={13} /> JSON
              </button>
              <button
                type="button"
                onClick={handleExportCsv}
                className="inline-flex items-center gap-1.5 rounded-control border border-border bg-surface px-2.5 py-1.5 text-[12px] font-medium text-ink hover:bg-page"
              >
                <Download size={13} /> CSV
              </button>
            </div>
          )
        }
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Panel title="Experiment setup" className="lg:col-span-4">
          <form onSubmit={handleRun} className="space-y-3">
            <div>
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

            <fieldset>
              <legend className="mb-1.5 text-[12px] font-medium text-muted">
                Solvers (all run on classical CPU)
              </legend>
              <div className="flex flex-wrap gap-1.5">
                {SOLVER_OPTIONS.map((s) => {
                  const active = selectedSolvers.includes(s.id);
                  return (
                    <button
                      key={s.id}
                      type="button"
                      aria-pressed={active}
                      onClick={() => toggleSolver(s.id)}
                      className={`inline-flex items-center gap-1.5 rounded-control border px-2.5 py-1 text-[12px] font-medium ${
                        active
                          ? 'border-accent bg-accent-soft text-accent'
                          : 'border-border bg-surface text-muted hover:text-ink'
                      }`}
                    >
                      <span
                        className="inline-block h-2 w-2 rounded-sm"
                        style={{ backgroundColor: s.color }}
                      />
                      {s.label}
                    </button>
                  );
                })}
              </div>
            </fieldset>

            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label htmlFor={fleetId} className="mb-1 block text-[12px] font-medium text-muted">
                  Fleet size
                </label>
                <input
                  id={fleetId}
                  type="number"
                  min={2}
                  max={120}
                  value={fleetSize}
                  onChange={(e) => setFleetSize(e.target.value)}
                  className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums"
                />
              </div>
              <div>
                <label htmlFor={scaleId} className="mb-1 block text-[12px] font-medium text-muted">
                  Demand scale
                </label>
                <input
                  id={scaleId}
                  type="number"
                  min={0.1}
                  max={5.0}
                  step={0.1}
                  value={demandScale}
                  onChange={(e) => setDemandScale(e.target.value)}
                  className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums"
                />
              </div>
              <div>
                <label htmlFor={seedId} className="mb-1 block text-[12px] font-medium text-muted">
                  Base seed
                </label>
                <input
                  id={seedId}
                  type="number"
                  min={0}
                  value={seed}
                  onChange={(e) => setSeed(e.target.value)}
                  className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums"
                />
              </div>
              <div>
                <label htmlFor={repeatsId} className="mb-1 block text-[12px] font-medium text-muted">
                  Repeats (1–10)
                </label>
                <input
                  id={repeatsId}
                  type="number"
                  min={1}
                  max={10}
                  value={repeats}
                  onChange={(e) => setRepeats(e.target.value)}
                  className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums"
                />
              </div>
              <div>
                <label htmlFor={kId} className="mb-1 block text-[12px] font-medium text-muted">
                  Yen k
                </label>
                <input
                  id={kId}
                  type="number"
                  min={1}
                  max={8}
                  value={kPaths}
                  onChange={(e) => setKPaths(e.target.value)}
                  className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums"
                />
              </div>
              <div>
                <label htmlFor={popId} className="mb-1 block text-[12px] font-medium text-muted">
                  Pop size
                </label>
                <input
                  id={popId}
                  type="number"
                  min={4}
                  max={80}
                  value={popSize}
                  onChange={(e) => setPopSize(e.target.value)}
                  className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums"
                />
              </div>
              <div>
                <label htmlFor={genId} className="mb-1 block text-[12px] font-medium text-muted">
                  Generations
                </label>
                <input
                  id={genId}
                  type="number"
                  min={1}
                  max={150}
                  value={maxGenerations}
                  onChange={(e) => setMaxGenerations(e.target.value)}
                  className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums"
                />
              </div>
              <div>
                <label htmlFor={quboStepsId} className="mb-1 block text-[12px] font-medium text-muted">
                  QUBO steps
                </label>
                <input
                  id={quboStepsId}
                  type="number"
                  min={20}
                  max={3000}
                  value={quboSteps}
                  onChange={(e) => setQuboSteps(e.target.value)}
                  className="w-full rounded-control border border-border bg-surface px-2.5 py-1.5 text-[13px] tabular-nums"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={running}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-control bg-accent px-3 py-2 text-[13px] font-medium text-white hover:bg-[#1558B0] disabled:opacity-60"
            >
              <Play size={14} />
              {running ? 'Running benchmark...' : 'Run benchmark'}
            </button>

            <p className="text-[11px] leading-relaxed text-muted">
              Same seed yields identical output. Repeats use seeds <code>seed + r</code>.
              All completed runs persist to SQLite for Analytics.
            </p>
          </form>
        </Panel>

        <div className="space-y-4 lg:col-span-8">
          {error && (
            <StatusNotice tone="warning" title="Benchmark error">
              {error}
            </StatusNotice>
          )}

          {!result && networkId === 'sioux_falls' && (
            <Panel title="Selected network preview">
              <SchematicNetworkDiagram networkId="sioux_falls" />
            </Panel>
          )}

          {!result && networkId === 'hyderabad' && (
            <StatusNotice tone="neutral" title="Hyderabad WGS84 arterial graph selected">
              Experiments execute directly on the prebuilt 5,493-node Hyderabad graph shared with
              Route Planner and Traffic Intelligence. Click <strong>Run benchmark</strong> to start.
            </StatusNotice>
          )}

          {result && (
            <>
              <Panel
                title={`Leaderboard — run #${result.run_id ?? '—'} (seed ${result.seed}, ${result.repeats}×)`}
                bodyClassName="p-0"
                action={
                  <DataBadge tone={result.coordinate_system === 'schematic' ? 'neutral' : 'accent'}>
                    FW-SO LB: {bound.toLocaleString(undefined, { maximumFractionDigits: 1 })}
                  </DataBadge>
                }
              >
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-[13px]">
                    <thead className="border-b border-border bg-surface-muted text-[12px] font-medium text-muted">
                      <tr>
                        <th className="px-4 py-2.5">#</th>
                        <th className="px-3 py-2.5">Solver</th>
                        <th className="px-3 py-2.5 text-right">Mean TSTT (±95% CI)</th>
                        <th className="px-3 py-2.5 text-right">Gap to Bound (±CI)</th>
                        <th className="px-3 py-2.5 text-right">Max V/C</th>
                        <th className="px-4 py-2.5 text-right">Runtime (ms)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {result.leaderboard.map((row, idx) => (
                        <tr key={row.algorithm} className="hover:bg-page/60">
                          <td className="px-4 py-2.5 font-medium tabular-nums text-muted">
                            {idx + 1}
                          </td>
                          <td className="px-3 py-2.5 font-medium text-ink">
                            {row.algorithm}
                          </td>
                          <td className="px-3 py-2.5 text-right tabular-nums text-ink">
                            {row.tstt_mean.toLocaleString(undefined, { maximumFractionDigits: 1 })}
                            {row.repeats > 1 && (
                              <span className="ml-1 text-[11px] text-muted">
                                ±{row.tstt_ci95.toLocaleString(undefined, { maximumFractionDigits: 1 })}
                              </span>
                            )}
                          </td>
                          <td className="px-3 py-2.5 text-right tabular-nums text-ink">
                            +{row.gap_mean_pct.toFixed(2)}%
                            {row.repeats > 1 && (
                              <span className="ml-1 text-[11px] text-muted">
                                ±{row.gap_ci95_pct.toFixed(2)}%
                              </span>
                            )}
                          </td>
                          <td className="px-3 py-2.5 text-right tabular-nums text-ink">
                            {row.max_vc_mean.toFixed(2)}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums text-ink">
                            {row.runtime_mean_ms.toFixed(2)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Panel>

              <Panel title="Convergence (repeat 1)">
                <div className="h-[220px] w-full">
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
                        <ReferenceLine y={bound} stroke="#16A34A" strokeDasharray="4 4" />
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

              {result.qubo_size && (
                <Panel title="QUBO matrix dimensions">
                  <div className="grid grid-cols-2 gap-3 text-[13px] sm:grid-cols-4">
                    <div>
                      <p className="text-[11px] text-muted">Variables</p>
                      <p className="font-semibold tabular-nums">{result.qubo_size.num_variables}</p>
                    </div>
                    <div>
                      <p className="text-[11px] text-muted">Linear terms</p>
                      <p className="font-semibold tabular-nums">{result.qubo_size.num_linear}</p>
                    </div>
                    <div>
                      <p className="text-[11px] text-muted">Quadratic terms</p>
                      <p className="font-semibold tabular-nums">{result.qubo_size.num_quadratic}</p>
                    </div>
                    <div>
                      <p className="text-[11px] text-muted">Density</p>
                      <p className="font-semibold tabular-nums">{result.qubo_size.density}</p>
                    </div>
                  </div>
                </Panel>
              )}

              <Panel title="Run log" bodyClassName="p-0">
                <div className="max-h-[220px] overflow-y-auto">
                  <table className="w-full text-left text-[12px]">
                    <thead className="sticky top-0 border-b border-border bg-surface-muted font-medium text-muted">
                      <tr>
                        <th className="px-4 py-2">Repeat</th>
                        <th className="px-3 py-2">Seed</th>
                        <th className="px-3 py-2">Solver</th>
                        <th className="px-3 py-2 text-right">TSTT</th>
                        <th className="px-3 py-2 text-right">Gap %</th>
                        <th className="px-4 py-2 text-right">Runtime (ms)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {result.repeat_log.flatMap((entry) =>
                        Object.entries(entry.solvers).map(([algo, metrics]) => (
                          <tr key={`${entry.repeat}-${algo}`}>
                            <td className="px-4 py-1.5 tabular-nums text-muted">#{entry.repeat}</td>
                            <td className="px-3 py-1.5 tabular-nums text-muted">{entry.seed}</td>
                            <td className="px-3 py-1.5 font-medium text-ink">{algo}</td>
                            <td className="px-3 py-1.5 text-right tabular-nums">
                              {metrics.tstt.toLocaleString(undefined, { maximumFractionDigits: 1 })}
                            </td>
                            <td className="px-3 py-1.5 text-right tabular-nums">
                              +{metrics.gap_to_bound_pct.toFixed(2)}%
                            </td>
                            <td className="px-4 py-1.5 text-right tabular-nums">
                              {metrics.runtime_ms.toFixed(2)}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </Panel>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
