import test from 'node:test';
import assert from 'node:assert/strict';

import {
  NAV_ITEMS,
  VEHICLE_MODES,
  HONEST_LABELS,
} from '../src/lib/constants.js';
import { getActiveStepIndex, getRouteProgress } from '../src/lib/navigation.js';
import {
  classifyCongestion,
  formatDurationMinutes,
  formatDistanceKm,
  formatRatio,
  buildApiUrl,
} from '../src/lib/formatters.js';
import {
  formatClockHour,
  formatCo2Kg,
  buildCsv,
} from '../src/lib/dataHelpers.js';
import {
  SOLVER_OPTIONS,
  NETWORK_OPTIONS,
  mergeConvergenceSeries,
} from '../src/lib/labConstants.js';

test('navigation defines the six Meridian pages in order', () => {
  assert.deepEqual(
    NAV_ITEMS.map((item) => item.label),
    [
      'Overview',
      'Route Planner',
      'Traffic Intelligence',
      'Algorithm Comparison',
      'Benchmark Arena',
      'Analytics',
    ]
  );
});

test('vehicle modes map cleanly to backend Valhalla costing names', () => {
  assert.deepEqual(
    VEHICLE_MODES.map((m) => [m.id, m.costing]),
    [
      ['car', 'auto'],
      ['motorcycle', 'motorcycle'],
      ['truck', 'truck'],
      ['walk', 'pedestrian'],
    ]
  );
});

test('walking navigation progress projects GPS position onto route geometry', () => {
  const progress = getRouteProgress(
    { lat: 17.4401, lng: 78.3539 },
    [
      [17.4401, 78.3489],
      [17.4401, 78.3589],
    ]
  );

  assert.ok(progress);
  assert.ok(progress.distanceAlongKm > 0.5 && progress.distanceAlongKm < 0.6);
  assert.ok(progress.distanceFromRouteM < 1);
  assert.equal(getActiveStepIndex([{ distance_km: 0.4 }, { distance_km: 0.8 }], 0.5), 1);
  assert.equal(getActiveStepIndex([], 0.5), -1);
});

test('honesty labels clearly state simulated BPR and classical CPU execution', () => {
  assert.match(HONEST_LABELS.trafficModel, /simulated/i);
  assert.doesNotMatch(HONEST_LABELS.trafficModel, /^live traffic/i);
  assert.match(HONEST_LABELS.quantumNote, /classical cpu/i);
  assert.match(HONEST_LABELS.osmAttribution, /OpenStreetMap contributors/);
});

test('classifyCongestion assigns semantic bands and colors', () => {
  assert.equal(classifyCongestion(0.25).id, 'free');
  assert.equal(classifyCongestion(0.65).id, 'moderate');
  assert.equal(classifyCongestion(0.9).id, 'heavy');
  assert.equal(classifyCongestion(1.15).id, 'severe');
  assert.equal(classifyCongestion(NaN).id, 'unknown');
  assert.equal(classifyCongestion(-0.1).id, 'unknown');
});

test('formatters handle valid values and invalid inputs honestly', () => {
  assert.equal(formatDurationMinutes(0.5), '30 s');
  assert.equal(formatDurationMinutes(12.34), '12.3 min');
  assert.equal(formatDurationMinutes(75), '1 h 15 min');
  assert.equal(formatDurationMinutes(NaN), '—');

  assert.equal(formatDistanceKm(4.256), '4.26 km');
  assert.equal(formatDistanceKm(-1), '—');

  assert.equal(formatRatio(0.9412, 2), '0.94');
  assert.equal(formatRatio(Infinity), '—');

  assert.equal(buildApiUrl('http://localhost:8000/', '/api/v1/health'), 'http://localhost:8000/api/v1/health');
  assert.equal(buildApiUrl('', 'api/v1/health'), '/api/v1/health');
});

test('dataHelpers formats clock hours, CO2, and escapes CSV cells', () => {
  assert.equal(formatClockHour(17.5), '17:30');
  assert.equal(formatClockHour(9.0), '09:00');
  assert.equal(formatClockHour(NaN), '—');

  assert.equal(formatCo2Kg(2.456), '2.46 kg');
  assert.equal(formatCo2Kg(-0.1), '—');

  const csv = buildCsv(['Name', 'Note'], [['Route 1', 'Has, "quotes"']]);
  assert.equal(csv, 'Name,Note\nRoute 1,"Has, ""quotes"""');
});

test('labConstants exposes honest network coordinate systems and merges convergence series', () => {
  assert.equal(SOLVER_OPTIONS.length, 5);
  assert.equal(
    NETWORK_OPTIONS.find((n) => n.id === 'sioux_falls')?.coordinateSystem,
    'schematic'
  );
  assert.equal(
    NETWORK_OPTIONS.find((n) => n.id === 'hyderabad')?.coordinateSystem,
    'wgs84'
  );
  const merged = mergeConvergenceSeries({
    CGA: [{ step: 0, best_tstt: 200 }, { step: 2, best_tstt: 150 }],
    QIGA: [{ step: 0, best_tstt: 200 }, { step: 1, best_tstt: 170 }],
  });
  assert.deepEqual(merged, [
    { step: 0, CGA: 200, QIGA: 200 },
    { step: 1, QIGA: 170 },
    { step: 2, CGA: 150 },
  ]);
});
