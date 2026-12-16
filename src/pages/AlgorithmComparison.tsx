import React, { useState } from 'react';
import { BarChart3, Play } from 'lucide-react';
import { RouteResult } from '../models/route';
import { api, BackendBenchmarkResponse } from '../services/api';

interface AlgorithmComparisonPageProps {
  liveRoutes?: RouteResult[];
}

export default function AlgorithmComparisonPage({ liveRoutes = [] }: AlgorithmComparisonPageProps) {
  const [backendBench, setBackendBench] = useState<BackendBenchmarkResponse | null>(null);
  const [benchLoading, setBenchLoading] = useState(false);
  const [benchError, setBenchError] = useState<string | null>(null);

  const handleRunBackendBenchmark = async () => {
    setBenchLoading(true);
    setBenchError(null);
    const res = await api.runBenchmark({ num_vehicles: 80, max_steps: 25, pop_size: 15, seed: 42 });
    if (res) {
      setBackendBench(res);
    } else {
      setBenchError('Python FastAPI backend offline. Start uvicorn on port 8000 to execute live graph benchmarks.');
    }
    setBenchLoading(false);
  };

  return (
    <div className="platform-page-scroll">
      <div style={{ maxWidth: '1360px', margin: '0 auto', color: '#F1F5F9' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.25rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', marginBottom: '0.25rem' }}>
              <BarChart3 size={20} color="#00D9FF" />
              <h1 style={{ fontSize: '1.3rem', fontWeight: 700, margin: 0, color: '#F1F5F9' }}>
                Route &amp; Algorithm Comparison
              </h1>
            </div>
            <p style={{ fontSize: '0.82rem', color: '#94A3B8', margin: 0 }}>
              Clearly separates external road-geometry routing (Stadia/OSRM) from Python graph benchmark execution (Sioux Falls) and theoretical characteristics.
            </p>
          </div>

          <button type="button" className="btn btn-sm btn-primary" onClick={handleRunBackendBenchmark} disabled={benchLoading}>
            <Play size={13} />
            <span>{benchLoading ? 'Running Graph Benchmark...' : 'Run Backend Graph Benchmark (80 Vehicles)'}</span>
          </button>
        </div>

        {/* 1. External Road Routing Session Results */}
        <div style={{
          background: '#0C1929',
          borderRadius: '12px',
          border: '1px solid rgba(0, 217, 255, 0.24)',
          padding: '1.1rem 1.25rem',
          marginBottom: '1.25rem'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h2 style={{ fontSize: '0.95rem', fontWeight: 600, margin: 0, color: '#00D9FF' }}>
              1. Active Road Routing Results (Stadia Maps / OSRM + Simulated BPR)
            </h2>
            <span className="simulated-badge">LIVE SESSION</span>
          </div>
          {liveRoutes.length > 0 ? (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem', textAlign: 'left' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid rgba(148, 163, 184, 0.16)', color: '#94A3B8' }}>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Route / Strategy</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>ETA</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Distance</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Peak V/C</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Fuel (est.)</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>CO₂ (est.)</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Score</th>
                  </tr>
                </thead>
                <tbody>
                  {liveRoutes.map((r) => (
                    <tr key={r.algorithm} style={{ borderBottom: '1px solid rgba(148, 163, 184, 0.08)', color: '#F1F5F9' }}>
                      <td style={{ padding: '0.6rem 0.5rem', fontWeight: 600 }}>{r.algorithmName || r.algorithm}</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem', color: '#00D9FF' }}>{r.travelTimeMins} min</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem' }}>{r.distanceKm} km</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem' }}>{(r.maxVcRatio ?? 0).toFixed(2)}</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem' }}>{r.fuelLitres} L</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem' }}>{r.co2Kg} kg</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem', color: '#18C98B', fontWeight: 600 }}>
                        {r.optimizationScore !== undefined ? r.optimizationScore.toFixed(2) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div style={{ fontSize: '0.8rem', color: '#94A3B8' }}>
              No active road route in this session yet. Calculate a route on the Route Optimization page to view measured road alternatives here.
            </div>
          )}
        </div>

        {/* 2. Measured Python Graph Benchmark Results */}
        <div style={{
          background: '#0C1929',
          borderRadius: '12px',
          border: '1px solid rgba(146, 112, 255, 0.28)',
          padding: '1.1rem 1.25rem',
          marginBottom: '1.25rem'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h2 style={{ fontSize: '0.95rem', fontWeight: 600, margin: 0, color: '#9270FF' }}>
              2. Measured Python Graph Benchmark (Sioux Falls 24-Node Network)
            </h2>
            <span className="simulated-badge">POST /benchmark/run</span>
          </div>
          {benchError && <div style={{ color: '#FFB547', fontSize: '0.78rem', marginBottom: '0.5rem' }}>{benchError}</div>}
          {backendBench ? (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem', textAlign: 'left' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid rgba(148, 163, 184, 0.16)', color: '#94A3B8' }}>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Solver</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Avg Travel Time</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Total TSTT</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Max V/C</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>CO₂ (est.)</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>Runtime</th>
                    <th style={{ padding: '0.6rem 0.5rem' }}>vs Dijkstra</th>
                  </tr>
                </thead>
                <tbody>
                  {backendBench.results.map((r) => (
                    <tr key={r.algorithm} style={{ borderBottom: '1px solid rgba(148, 163, 184, 0.08)', color: '#F1F5F9' }}>
                      <td style={{ padding: '0.6rem 0.5rem', fontWeight: 600 }}>{r.name}</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem' }}>{r.metrics.avg_travel_time} min</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem', color: '#00D9FF' }}>{r.metrics.tstt} veh-min</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem' }}>{r.metrics.max_vc}</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem' }}>{r.metrics.co2_kg} kg</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem' }}>{r.runtimeMs} ms</td>
                      <td className="mono" style={{ padding: '0.6rem 0.5rem', color: r.tsttDeltaPct.startsWith('-') ? '#18C98B' : '#FFB547', fontWeight: 600 }}>
                        {r.tsttDeltaPct}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div style={{ fontSize: '0.8rem', color: '#94A3B8' }}>
              Click <strong>Run Backend Graph Benchmark</strong> above to run Dijkstra, Classical GA, QUBO Annealing, and QGA on identical trips and congestion settings.
            </div>
          )}
        </div>

        {/* 3. Theoretical Algorithmic Characteristics */}
        <div style={{
          background: '#0C1929',
          borderRadius: '12px',
          border: '1px solid rgba(148, 163, 184, 0.16)',
          padding: '1.25rem'
        }}>
          <h3 style={{ fontSize: '0.98rem', fontWeight: 700, margin: '0 0 0.85rem 0', color: '#F1F5F9' }}>
            3. Theoretical Algorithmic Trade-Off Matrix (Reference)
          </h3>

          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem', textAlign: 'left' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid #334155', color: '#94A3B8' }}>
                  <th style={{ padding: '0.7rem 0.5rem' }}>Algorithm</th>
                  <th style={{ padding: '0.7rem 0.5rem' }}>Paradigm</th>
                  <th style={{ padding: '0.7rem 0.5rem' }}>Objective Function</th>
                  <th style={{ padding: '0.7rem 0.5rem' }}>Time Complexity</th>
                  <th style={{ padding: '0.7rem 0.5rem' }}>Congestion Resilience</th>
                  <th style={{ padding: '0.7rem 0.5rem' }}>Multi-Objective</th>
                </tr>
              </thead>
              <tbody>
                <tr style={{ borderBottom: '1px solid #334155', color: '#F1F5F9' }}>
                  <td style={{ padding: '0.7rem 0.5rem', fontWeight: 600, color: '#00D9FF' }}>QIGA (Quantum-Inspired)</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>Classical Probabilistic Q-bit Heuristic</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>Weighted Fitness (Time, Congestion, Fuel, CO₂)</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>O(G × P × N)</td>
                  <td style={{ padding: '0.7rem 0.5rem', color: '#18C98B' }}>High (Flow-aware)</td>
                  <td style={{ padding: '0.7rem 0.5rem', color: '#18C98B' }}>Scalarized Pareto</td>
                </tr>
                <tr style={{ borderBottom: '1px solid #334155', color: '#F1F5F9' }}>
                  <td style={{ padding: '0.7rem 0.5rem', fontWeight: 600, color: '#38BDF8' }}>A* Heuristic</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>Informed Best-First Graph Search</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>f(n) = g(n) + h(n) Admissible</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>O(E + V log V)</td>
                  <td style={{ padding: '0.7rem 0.5rem', color: '#FFB547' }}>Single-agent edge cost</td>
                  <td style={{ padding: '0.7rem 0.5rem', color: '#FF5263' }}>Single Metric</td>
                </tr>
                <tr style={{ borderBottom: '1px solid #334155', color: '#F1F5F9' }}>
                  <td style={{ padding: '0.7rem 0.5rem', fontWeight: 600, color: '#9270FF' }}>Dijkstra</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>Exact Single-Source Shortest Path</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>min Σ w(e)</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>O(E + V log V)</td>
                  <td style={{ padding: '0.7rem 0.5rem', color: '#FF5263' }}>Low under uncoordinated load</td>
                  <td style={{ padding: '0.7rem 0.5rem', color: '#FF5263' }}>Single Metric</td>
                </tr>
                <tr style={{ color: '#F1F5F9' }}>
                  <td style={{ padding: '0.7rem 0.5rem', fontWeight: 600, color: '#FFB547' }}>QUBO Annealing</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>Classical Simulated Annealing (Ising)</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>min TSTT + λ Σ max(0, V_e - C_e)²</td>
                  <td style={{ padding: '0.7rem 0.5rem' }}>O(T_steps × N)</td>
                  <td style={{ padding: '0.7rem 0.5rem', color: '#18C98B' }}>High</td>
                  <td style={{ padding: '0.7rem 0.5rem', color: '#18C98B' }}>Capacity Penalized</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
