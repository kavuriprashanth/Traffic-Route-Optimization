import React, { useState } from 'react';
import { BarChart3, Fuel, Leaf, TrendingDown, Scale, Activity } from 'lucide-react';
import { RouteResult } from '../models/route';
import { TrafficService } from '../services/traffic';
import { HYDERABAD_ROAD_EDGES } from '../data/static/hyderabadGeoData';
import { api, BackendBenchmarkResponse } from '../services/api';

interface AnalyticsPageProps {
  liveRoutes?: RouteResult[];
  trafficModel?: TrafficService;
}

export default function AnalyticsPage({ liveRoutes = [], trafficModel }: AnalyticsPageProps) {
  const [backendData, setBackendData] = useState<BackendBenchmarkResponse | null>(null);
  const [loadingBackend, setLoadingBackend] = useState(false);
  const [backendError, setBackendError] = useState<string | null>(null);

  // Compute genuine session metrics from liveRoutes when available
  const fastest = liveRoutes.find(r => r.algorithm === 'FASTEST') || liveRoutes[0];
  const eco = liveRoutes.find(r => r.algorithm === 'LOWER_EMISSIONS') || liveRoutes[liveRoutes.length - 1];
  const shortest = liveRoutes.find(r => r.algorithm === 'SHORTEST');

  const hasSessionRoutes = Boolean(fastest && eco);
  const baselineTime = shortest ? shortest.travelTimeMins : fastest?.travelTimeMins || 0;
  const timeDeltaPct = hasSessionRoutes && baselineTime > 0
    ? Math.round(((fastest!.travelTimeMins - baselineTime) / baselineTime) * 1000) / 10
    : null;

  const maxFuel = liveRoutes.length > 0 ? Math.max(...liveRoutes.map(r => r.fuelLitres)) : 0;
  const minFuel = liveRoutes.length > 0 ? Math.min(...liveRoutes.map(r => r.fuelLitres)) : 0;
  const fuelSavingsPct = maxFuel > 0 ? Math.round(((maxFuel - minFuel) / maxFuel) * 1000) / 10 : null;

  const maxCo2 = liveRoutes.length > 0 ? Math.max(...liveRoutes.map(r => r.co2Kg)) : 0;
  const minCo2 = liveRoutes.length > 0 ? Math.min(...liveRoutes.map(r => r.co2Kg)) : 0;
  const co2SavingsPct = maxCo2 > 0 ? Math.round(((maxCo2 - minCo2) / maxCo2) * 1000) / 10 : null;

  // Compute simulated network congestion stats from active TrafficService
  let avgVc = 0;
  let incidentCount = 0;
  if (trafficModel) {
    let sumVc = 0;
    HYDERABAD_ROAD_EDGES.forEach(edge => {
      const m = trafficModel.getEdgeMetrics(edge);
      sumVc += m.vcRatio;
      if (m.isIncident) incidentCount++;
    });
    avgVc = Math.round((sumVc / Math.max(HYDERABAD_ROAD_EDGES.length, 1)) * 100) / 100;
  }

  // Optional live backend Sioux Falls benchmark comparison (TSTT ratio, not true Wardrop PoA)
  const handleRunBackendBenchmark = async () => {
    setLoadingBackend(true);
    setBackendError(null);
    const res = await api.runBenchmarkSafe({ num_vehicles: 130, max_steps: 25, pop_size: 15, seed: 42 });
    if (res.ok) {
      setBackendData(res.data);
    } else {
      setBackendError(`[${res.error.kind.toUpperCase()}] ${res.error.message}`);
    }
    setLoadingBackend(false);
  };

  const dijkstraBench = backendData?.results.find(r => r.algorithm === 'DIJKSTRA');
  const qgaBench = backendData?.results.find(r => r.algorithm === 'QGA');
  const tsttRatio = (dijkstraBench && qgaBench && qgaBench.metrics.tstt > 0)
    ? (dijkstraBench.metrics.tstt / qgaBench.metrics.tstt).toFixed(2)
    : null;

  return (
    <div style={{ padding: '1.5rem', maxWidth: '1360px', margin: '0 auto', color: '#F1F5F9' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.25rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
            <BarChart3 size={20} color="#18C98B" />
            <h1 style={{ fontSize: '1.3rem', fontWeight: 700, margin: 0, color: '#F1F5F9' }}>
              System Analytics &amp; Measured Efficiency
            </h1>
          </div>
          <p style={{ fontSize: '0.82rem', color: '#94A3B8', margin: 0 }}>
            Computed from your active Route Optimization session, BPR network state, and Python Sioux Falls benchmark runs.
          </p>
        </div>

        <button type="button" className="btn btn-sm btn-primary" onClick={handleRunBackendBenchmark} disabled={loadingBackend}>
          <Activity size={14} />
          <span>{loadingBackend ? 'Running 130-Vehicle Benchmark...' : 'Run Benchmark Comparison (130 Vehicles)'}</span>
        </button>
      </div>

      {/* Live Session KPI Cards */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
        gap: '1rem',
        marginBottom: '1.5rem'
      }}>
        <div style={{ background: '#0C1929', border: '1px solid rgba(148, 163, 184, 0.14)', borderRadius: '12px', padding: '1.1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.72rem', color: '#94A3B8', textTransform: 'uppercase', fontWeight: 600 }}>Fastest vs Shortest Time</span>
            <TrendingDown size={17} color="#18C98B" />
          </div>
          <div className="mono" style={{ fontSize: '1.55rem', fontWeight: 700, color: '#18C98B' }}>
            {timeDeltaPct !== null ? `${timeDeltaPct > 0 ? '+' : ''}${timeDeltaPct}%` : '—'}
          </div>
          <div style={{ fontSize: '0.73rem', color: '#64748B', marginTop: '0.25rem' }}>
            {hasSessionRoutes ? `${fastest!.travelTimeMins}m vs ${baselineTime}m` : 'Run a route in Route Optimization'}
          </div>
        </div>

        <div style={{ background: '#0C1929', border: '1px solid rgba(148, 163, 184, 0.14)', borderRadius: '12px', padding: '1.1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.72rem', color: '#94A3B8', textTransform: 'uppercase', fontWeight: 600 }}>Session Fuel Spread</span>
            <Fuel size={17} color="#00D9FF" />
          </div>
          <div className="mono" style={{ fontSize: '1.55rem', fontWeight: 700, color: '#00D9FF' }}>
            {fuelSavingsPct !== null ? `-${fuelSavingsPct}%` : '—'}
          </div>
          <div style={{ fontSize: '0.73rem', color: '#64748B', marginTop: '0.25rem' }}>
            {hasSessionRoutes ? `Best ${minFuel} L vs Worst ${maxFuel} L` : 'No session routes yet'}
          </div>
        </div>

        <div style={{ background: '#0C1929', border: '1px solid rgba(148, 163, 184, 0.14)', borderRadius: '12px', padding: '1.1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.72rem', color: '#94A3B8', textTransform: 'uppercase', fontWeight: 600 }}>Session CO₂ Spread</span>
            <Leaf size={17} color="#9270FF" />
          </div>
          <div className="mono" style={{ fontSize: '1.55rem', fontWeight: 700, color: '#9270FF' }}>
            {co2SavingsPct !== null ? `-${co2SavingsPct}%` : '—'}
          </div>
          <div style={{ fontSize: '0.73rem', color: '#64748B', marginTop: '0.25rem' }}>
            {hasSessionRoutes ? `Best ${minCo2} kg vs Worst ${maxCo2} kg` : 'No session routes yet'}
          </div>
        </div>

        <div style={{ background: '#0C1929', border: '1px solid rgba(148, 163, 184, 0.14)', borderRadius: '12px', padding: '1.1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
            <span style={{ fontSize: '0.72rem', color: '#94A3B8', textTransform: 'uppercase', fontWeight: 600 }}>
              {tsttRatio ? 'Benchmark TSTT Ratio' : 'Simulated Corridor Avg V/C'}
            </span>
            <Scale size={17} color="#FFB547" />
          </div>
          <div className="mono" style={{ fontSize: '1.55rem', fontWeight: 700, color: '#FFB547' }}>
            {tsttRatio ?? avgVc.toFixed(2)}
          </div>
          <div style={{ fontSize: '0.73rem', color: '#64748B', marginTop: '0.25rem' }}>
            {tsttRatio
              ? `Dijkstra ${dijkstraBench!.metrics.tstt} vs QGA ${qgaBench!.metrics.tstt} veh-min`
              : `${HYDERABAD_ROAD_EDGES.length} Hyderabad links · ${incidentCount} incidents`}
          </div>
        </div>
      </div>

      {/* Measured Backend Comparison Breakdown */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '1.25rem' }}>
        <div style={{ background: '#0C1929', borderRadius: '12px', border: '1px solid rgba(148, 163, 184, 0.14)', padding: '1.25rem' }}>
          <h2 style={{ fontSize: '1rem', fontWeight: 600, margin: '0 0 0.5rem 0', color: '#FFB547', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Scale size={17} />
            <span>Benchmark Total Travel Time Comparison</span>
          </h2>
          <p style={{ fontSize: '0.76rem', color: '#94A3B8', marginBottom: '0.85rem', lineHeight: 1.45 }}>
            Direct Total System Travel Time (TSTT) comparison on Sioux Falls between free-flow Dijkstra baseline and heuristic solvers. Note: this is a heuristic solver benchmark, not formal Wardrop Equilibrium PoA.
          </p>
          <div style={{ background: '#07111F', padding: '0.7rem', borderRadius: '8px', fontFamily: 'var(--font-mono)', fontSize: '0.82rem', color: '#FFB547', marginBottom: '1rem', border: '1px solid rgba(148,163,184,0.12)' }}>
            TSTT Ratio = TSTT(Dijkstra Baseline) / TSTT(Benchmark Solver)
          </div>

          {backendError && (
            <div style={{
              marginBottom: '0.75rem',
              padding: '0.6rem 0.75rem',
              borderRadius: '8px',
              background: 'rgba(255, 82, 99, 0.12)',
              border: '1px solid rgba(255, 82, 99, 0.35)',
              color: '#FCA5A5',
              fontSize: '0.75rem'
            }}>
              {backendError}
            </div>
          )}

          {backendData ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', fontSize: '0.78rem' }}>
              {backendData.results.map(r => {
                const maxTstt = Math.max(...backendData.results.map(x => x.metrics.tstt), 1);
                const pct = Math.min(100, Math.round((r.metrics.tstt / maxTstt) * 100));
                return (
                  <div key={r.algorithm}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                      <span>{r.name}</span>
                      <span className="mono" style={{ color: '#00D9FF' }}>{r.metrics.tstt} veh-min ({r.tsttDeltaPct})</span>
                    </div>
                    <div style={{ width: '100%', height: '7px', background: '#07111F', borderRadius: '4px' }}>
                      <div style={{ width: `${pct}%`, height: '100%', background: r.algorithm === 'QGA' ? '#18C98B' : r.algorithm === 'QUBO' ? '#9270FF' : '#FFB547', borderRadius: '4px' }} />
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div style={{ fontSize: '0.78rem', color: '#94A3B8' }}>
              Click <strong>Run Benchmark Comparison</strong> above to execute a live 130-vehicle comparison against the Python FastAPI engine (`POST /benchmark/run`).
            </div>
          )}
        </div>

        <div style={{ background: '#0C1929', borderRadius: '12px', border: '1px solid rgba(148, 163, 184, 0.14)', padding: '1.25rem' }}>
          <h2 style={{ fontSize: '1rem', fontWeight: 600, margin: '0 0 0.5rem 0', color: '#18C98B', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Leaf size={17} />
            <span>Active Session Environmental Breakdown</span>
          </h2>
          {liveRoutes.length > 0 ? (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginTop: '0.75rem' }}>
              {liveRoutes.map(r => (
                <div key={r.algorithm} style={{ background: '#07111F', padding: '0.75rem', borderRadius: '8px', border: '1px solid rgba(148,163,184,0.12)' }}>
                  <div style={{ fontSize: '0.72rem', color: '#94A3B8' }}>{r.algorithmName}</div>
                  <div className="mono" style={{ fontSize: '1.05rem', fontWeight: 700, color: '#00D9FF', margin: '0.2rem 0' }}>
                    {r.fuelLitres} L / {r.co2Kg} kg
                  </div>
                  <div style={{ fontSize: '0.68rem', color: '#64748B' }}>{r.travelTimeMins} min · {r.distanceKm} km</div>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ fontSize: '0.78rem', color: '#94A3B8', marginTop: '0.75rem' }}>
              Compute a route on the Route Optimization map to compare real fuel and CO₂ estimates across candidate routes.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
