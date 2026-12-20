/**
 * Shared constants for Algorithm Comparison and Benchmark Arena (Lab mode).
 * Pure ESM so Node tests can import this directly.
 */

export const SOLVER_OPTIONS = [
  { id: 'DIJKSTRA', label: 'Dijkstra', color: '#64748B', isQuantumInspired: false },
  { id: 'ASTAR', label: 'A*', color: '#0F766E', isQuantumInspired: false },
  { id: 'CGA', label: 'Classical GA', color: '#1A73E8', isQuantumInspired: false },
  { id: 'QIGA', label: 'QIGA', color: '#D97706', isQuantumInspired: true },
  { id: 'QUBO', label: 'QUBO SA', color: '#EA580C', isQuantumInspired: true },
];

export const SOLVER_COLOR_MAP = Object.fromEntries(
  SOLVER_OPTIONS.map((s) => [s.id, s.color])
);

export const NETWORK_OPTIONS = [
  {
    id: 'sioux_falls',
    label: 'Sioux Falls TNTP (schematic, 24 nodes / 76 links)',
    coordinateSystem: 'schematic',
  },
  {
    id: 'hyderabad',
    label: 'Hyderabad Arterial (WGS84, 5,493 nodes / 10,712 links)',
    coordinateSystem: 'wgs84',
  },
];

export function mergeConvergenceSeries(convergenceMap = {}) {
  const stepMap = new Map();
  for (const [algo, points] of Object.entries(convergenceMap)) {
    for (const pt of points || []) {
      const step = Number(pt.step);
      if (!stepMap.has(step)) stepMap.set(step, { step });
      stepMap.get(step)[algo] = Number(pt.best_tstt);
    }
  }
  return Array.from(stepMap.values()).sort((a, b) => a.step - b.step);
}
