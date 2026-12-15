import React from 'react';
import { BarChart3 } from 'lucide-react';
import { RouteResult } from '../models/route';

interface AlgorithmComparisonPageProps {
  liveRoutes?: RouteResult[];
}

export default function AlgorithmComparisonPage({ liveRoutes = [] }: AlgorithmComparisonPageProps) {

  const algorithmData = [
    {
      key: 'QIGA',
      name: 'Quantum-Inspired Genetic Algorithm (QIGA)',
      tag: 'Pareto Optimal',
      color: '#00D9FF',
      timeMin: 22.4,
      distanceKm: 14.8,
      congestionIndex: 0.28,
      fuelLiters: 1.15,
      co2Kg: 2.65,
      execLatencyMs: 14,
      paretoScore: 94.2,
      pros: 'Avoids severe bottlenecks; balances multi-objective fitness; fast quantum gate rotation exploration',
      cons: 'Slightly longer physical distance (+0.6 km) to circumvent high-congestion corridors'
    },
    {
      key: 'ASTAR',
      name: 'A* Heuristic Graph Search',
      tag: 'Distance Heuristic',
      color: '#38bdf8',
      timeMin: 26.8,
      distanceKm: 14.2,
      congestionIndex: 0.52,
      fuelLiters: 1.32,
      co2Kg: 3.04,
      execLatencyMs: 6,
      paretoScore: 82.5,
      pros: 'Fastest compute time; guarantees optimal Euclidean distance heuristic',
      cons: 'Susceptible to bottlenecks; single-metric objective unless composite heuristics applied'
    },
    {
      key: 'DIJKSTRA',
      name: 'Classical Dijkstra Shortest Path',
      tag: 'Shortest Distance',
      color: '#9270FF',
      timeMin: 31.5,
      distanceKm: 13.9,
      congestionIndex: 0.76,
      fuelLiters: 1.55,
      co2Kg: 3.56,
      execLatencyMs: 9,
      paretoScore: 71.0,
      pros: 'Mathematical guarantee of absolute shortest geometric path length',
      cons: 'Severely penalizes user during rush hour by routing through congested arterial junctions'
    },
    {
      key: 'QUBO',
      name: 'QUBO Simulated Quantum Annealing',
      tag: 'Energy Minimization',
      color: '#FFB547',
      timeMin: 23.9,
      distanceKm: 15.1,
      congestionIndex: 0.34,
      fuelLiters: 1.21,
      co2Kg: 2.78,
      execLatencyMs: 28,
      paretoScore: 89.1,
      pros: 'Maps traffic flow to Ising spin hamiltonian; effective combinatorial ground-state search',
      cons: 'Higher CPU overhead for thermal annealing schedule convergence'
    }
  ];

  return (
    <div className="platform-page-scroll">
    <div style={{ maxWidth: '1360px', margin: '0 auto', color: '#F1F5F9' }}>
      <div style={{ marginBottom: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', marginBottom: '0.25rem' }}>
          <BarChart3 size={20} color="#00D9FF" />
          <h1 style={{ fontSize: '1.3rem', fontWeight: 700, margin: 0, color: '#F1F5F9' }}>
            Route &amp; Algorithm Comparison
          </h1>
        </div>
        <p style={{ fontSize: '0.82rem', color: '#94A3B8', margin: 0 }}>
          Live computed route trade-offs and theoretical evaluation across Quantum-Inspired, Heuristic, and Classical solvers.
        </p>
      </div>

      {liveRoutes.length > 0 && (
        <div style={{
          background: '#0C1929',
          borderRadius: '12px',
          border: '1px solid rgba(0, 217, 255, 0.24)',
          padding: '1.1rem 1.25rem',
          marginBottom: '1.5rem'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
            <h2 style={{ fontSize: '0.95rem', fontWeight: 600, margin: 0, color: '#00D9FF' }}>
              Active Route Optimization Results
            </h2>
            <span className="simulated-badge">LIVE SESSION</span>
          </div>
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
        </div>
      )}

      <div style={{ 
        display: 'grid', 
        gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', 
        gap: '1rem', 
        marginBottom: '1.5rem' 
      }}>
        {algorithmData.map(alg => (
          <div
            key={alg.key}
            style={{
              background: '#0C1929',
              border: '1px solid rgba(148, 163, 184, 0.16)',
              borderRadius: '12px',
              padding: '1.15rem',
              position: 'relative',
              overflow: 'hidden'
            }}
          >
            <div style={{
              position: 'absolute',
              top: 0,
              left: 0,
              right: 0,
              height: '4px',
              background: alg.color
            }} />

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
              <div>
                <span style={{
                  fontSize: '0.65rem',
                  fontWeight: 700,
                  textTransform: 'uppercase',
                  color: alg.color,
                  background: `${alg.color}22`,
                  padding: '0.2rem 0.5rem',
                  borderRadius: '4px'
                }}>
                  {alg.tag}
                </span>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: '0.5rem 0 0 0', color: '#fff' }}>
                  {alg.name}
                </h3>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: '1.25rem', fontWeight: 800, color: alg.color }}>
                  {alg.paretoScore}
                </div>
                <div style={{ fontSize: '0.65rem', color: '#64748b' }}>Score / 100</div>
              </div>
            </div>

            {/* Metrics Breakdown */}
            <div style={{
              display: 'grid',
              gridTemplateColumns: '1fr 1fr',
              gap: '0.5rem',
              margin: '1rem 0',
              background: 'rgba(15, 23, 42, 0.6)',
              padding: '0.75rem',
              borderRadius: '8px',
              fontSize: '0.75rem'
            }}>
              <div>
                <span style={{ color: '#94a3b8' }}>Travel Time:</span>
                <strong style={{ display: 'block', color: '#f8fafc', fontSize: '0.9rem' }}>{alg.timeMin} min</strong>
              </div>
              <div>
                <span style={{ color: '#94a3b8' }}>Distance:</span>
                <strong style={{ display: 'block', color: '#f8fafc', fontSize: '0.9rem' }}>{alg.distanceKm} km</strong>
              </div>
              <div>
                <span style={{ color: '#94a3b8' }}>Congestion Index:</span>
                <strong style={{ display: 'block', color: alg.congestionIndex > 0.6 ? '#ef4444' : '#10b981', fontSize: '0.9rem' }}>
                  {Math.round(alg.congestionIndex * 100)}%
                </strong>
              </div>
              <div>
                <span style={{ color: '#94a3b8' }}>Exec Latency:</span>
                <strong style={{ display: 'block', color: '#f8fafc', fontSize: '0.9rem' }}>{alg.execLatencyMs} ms</strong>
              </div>
            </div>

            {/* Environmental Impact */}
            <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginBottom: '0.75rem' }}>
              <div>Fuel: <span style={{ color: '#f1f5f9' }}>{alg.fuelLiters} L</span> • CO₂: <span style={{ color: '#f1f5f9' }}>{alg.co2Kg} kg</span></div>
            </div>

            {/* Qualitative Notes */}
            <div style={{ fontSize: '0.75rem', lineHeight: 1.4, borderTop: '1px solid #334155', paddingTop: '0.5rem' }}>
              <div style={{ color: '#10b981', marginBottom: '0.25rem' }}><strong>Advantage:</strong> {alg.pros}</div>
              <div style={{ color: '#94a3b8' }}><strong>Trade-off:</strong> {alg.cons}</div>
            </div>
          </div>
        ))}
      </div>

      <div style={{
        background: '#0C1929',
        borderRadius: '12px',
        border: '1px solid rgba(148, 163, 184, 0.16)',
        padding: '1.25rem'
      }}>
        <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: '0 0 1rem 0', color: '#f8fafc' }}>
          Detailed Algorithmic Trade-Off Matrix
        </h3>

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem', textAlign: 'left' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid #334155', color: '#94a3b8' }}>
                <th style={{ padding: '0.75rem 0.5rem' }}>Algorithm</th>
                <th style={{ padding: '0.75rem 0.5rem' }}>Paradigm</th>
                <th style={{ padding: '0.75rem 0.5rem' }}>Objective Function</th>
                <th style={{ padding: '0.75rem 0.5rem' }}>Time Complexity</th>
                <th style={{ padding: '0.75rem 0.5rem' }}>Congestion Resilience</th>
                <th style={{ padding: '0.75rem 0.5rem' }}>Multi-Objective</th>
              </tr>
            </thead>
            <tbody>
              <tr style={{ borderBottom: '1px solid #334155', color: '#f1f5f9' }}>
                <td style={{ padding: '0.75rem 0.5rem', fontWeight: 600, color: '#06b6d4' }}>QIGA</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>Quantum-Inspired Probabilistic</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>Pareto Fitness (Time, Congestion, Fuel, CO₂)</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>O(G × P × N)</td>
                <td style={{ padding: '0.75rem 0.5rem', color: '#10b981' }}>High (Dynamic Detours)</td>
                <td style={{ padding: '0.75rem 0.5rem', color: '#10b981' }}>Native Pareto Frontier</td>
              </tr>
              <tr style={{ borderBottom: '1px solid #334155', color: '#f1f5f9' }}>
                <td style={{ padding: '0.75rem 0.5rem', fontWeight: 600, color: '#38bdf8' }}>A* Heuristic</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>Greedy Best-First Graph Search</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>f(n) = g(n) + h(n) Euclidean</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>O(E + V log V)</td>
                <td style={{ padding: '0.75rem 0.5rem', color: '#f59e0b' }}>Moderate</td>
                <td style={{ padding: '0.75rem 0.5rem', color: '#ef4444' }}>Single Metric Composite</td>
              </tr>
              <tr style={{ borderBottom: '1px solid #334155', color: '#f1f5f9' }}>
                <td style={{ padding: '0.75rem 0.5rem', fontWeight: 600, color: '#a855f7' }}>Dijkstra</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>Exact Shortest Path</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>min Σ Distance</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>O(E + V log V)</td>
                <td style={{ padding: '0.75rem 0.5rem', color: '#ef4444' }}>Low (Ignores Bottlenecks)</td>
                <td style={{ padding: '0.75rem 0.5rem', color: '#ef4444' }}>Single Metric (Distance)</td>
              </tr>
              <tr style={{ color: '#f1f5f9' }}>
                <td style={{ padding: '0.75rem 0.5rem', fontWeight: 600, color: '#f59e0b' }}>QUBO Annealing</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>Ising Hamiltonian Spin System</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>min x^T Q x + Energy Penalty</td>
                <td style={{ padding: '0.75rem 0.5rem' }}>O(T_steps × N^2)</td>
                <td style={{ padding: '0.75rem 0.5rem', color: '#10b981' }}>High</td>
                <td style={{ padding: '0.75rem 0.5rem', color: '#10b981' }}>Supported via Multi-Term Q</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
    </div>
  );
}
