/**
 * Shared Meridian navigation, label, and status constants.
 * Pure ESM so both the Vite client and Node tests can import this module directly.
 */

export const NAV_ITEMS = [
  { path: '/', label: 'Overview', phase: 'Phase 4' },
  { path: '/planner', label: 'Route Planner', phase: 'Phase 4' },
  { path: '/traffic', label: 'Traffic Intelligence', phase: 'Phase 5' },
  { path: '/compare', label: 'Algorithm Comparison', phase: 'Phase 6' },
  { path: '/benchmark', label: 'Benchmark Arena', phase: 'Phase 6' },
  { path: '/analytics', label: 'Analytics', phase: 'Phase 6' },
];

export const VEHICLE_MODES = [
  { id: 'car', label: 'Car', costing: 'auto' },
  { id: 'motorcycle', label: 'Motorcycle', costing: 'motorcycle' },
  { id: 'truck', label: 'Truck', costing: 'truck' },
  { id: 'walk', label: 'Walk', costing: 'pedestrian' },
];

export const HONEST_LABELS = {
  trafficModel: 'Simulated BPR model — not a live feed',
  quantumNote: 'Quantum-inspired (classical CPU)',
  osmAttribution: '© OpenStreetMap contributors',
  osmTileUrl: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
};

export const HYDERABAD_CENTER = [17.4326, 78.4272];

export const CONGESTION_BANDS = [
  { id: 'free', label: 'Free', maxVc: 0.5, color: '#16A34A' },
  { id: 'moderate', label: 'Moderate', maxVc: 0.8, color: '#D97706' },
  { id: 'heavy', label: 'Heavy', maxVc: 1.0, color: '#EA580C' },
  { id: 'severe', label: 'Severe', maxVc: Infinity, color: '#DC2626' },
];
