import test from 'node:test';
import assert from 'node:assert/strict';

import {
  getCurrentClockTime,
  parseDepartureTimeToDate,
  computeArrivalClockTime
} from '../src/utils/timeUtils.ts';
import { TrafficNetwork } from '../src/models/trafficModel.js';
import { runDijkstra } from '../src/algorithms/dijkstra.js';
import { runQGA } from '../src/algorithms/qga.js';
import { runQUBOAnnealing } from '../src/algorithms/quboAnnealing.js';
import { runClassicalGA } from '../src/algorithms/classicalGa.js';

function createSampleNetwork() {
  return new TrafficNetwork({
    id: 'test-4-node',
    name: 'Test 4-Node Corridor',
    description: 'Unit test road graph',
    nodes: [
      { id: 1, label: 'Origin', x: 0, y: 0 },
      { id: 2, label: 'North', x: 1, y: 1 },
      { id: 3, label: 'South', x: 1, y: -1 },
      { id: 4, label: 'Dest', x: 2, y: 0 },
      { id: 5, label: 'Isolated', x: 3, y: 3 }
    ],
    links: [
      { id: '1-2', from: 1, to: 2, t0: 5, capacity: 40 },
      { id: '2-4', from: 2, to: 4, t0: 5, capacity: 40 },
      { id: '1-3', from: 1, to: 3, t0: 7, capacity: 60 },
      { id: '3-4', from: 3, to: 4, t0: 6, capacity: 60 }
    ]
  });
}

test('timeUtils formats current time and computes departure/arrival offsets accurately', () => {
  const fixedDate = new Date(2026, 0, 15, 8, 30, 0);
  const clock = getCurrentClockTime(fixedDate);
  assert.match(clock, /8:30/);

  const parsed = parseDepartureTimeToDate('09:15 AM');
  assert.equal(parsed.getHours(), 9);
  assert.equal(parsed.getMinutes(), 15);

  const arrival = computeArrivalClockTime('09:15 AM', 45);
  assert.match(arrival, /10:00/);
});

test('TrafficNetwork enumerates candidate paths and respects unreachable nodes and BPR incidents', () => {
  const net = createSampleNetwork();
  const paths = net.findCandidatePaths(1, 4, 4);
  assert.equal(paths.length, 2);
  assert.deepEqual(paths[0].nodes, [1, 2, 4]);
  assert.equal(paths[0].baseCost, 10);

  const unreachable = net.findCandidatePaths(1, 5, 4);
  assert.deepEqual(unreachable, []);

  // Incident reduces effective capacity and raises BPR travel time
  const baseCap = net.getEffectiveCapacity(net.links[0]);
  net.setIncident('1-2', 0.25, 'Blocked lane');
  const incCap = net.getEffectiveCapacity(net.links[0]);
  assert.ok(incCap < baseCap);
});

test('runDijkstra finds minimum free-flow path and avoids fabricated path for unreachable target', () => {
  const net = createSampleNetwork();
  const res = runDijkstra(net, [{ id: 0, origin: 1, dest: 4 }]);
  assert.equal(res.algorithm, 'DIJKSTRA');
  assert.deepEqual(res.routes[0].nodes, [1, 2, 4]);

  const broken = runDijkstra(net, [{ id: 0, origin: 1, dest: 5 }]);
  assert.deepEqual(broken.routes[0].nodes, []);
  assert.equal(broken.routes[0].baseCost, Infinity);
});

test('Classical GA, QUBO, and QGA produce finite metrics and convergence history', () => {
  const net = createSampleNetwork();
  const trips = Array.from({ length: 12 }, (_, idx) => ({ id: idx, origin: 1, dest: 4 }));

  const cga = runClassicalGA(net, trips, { popSize: 8, maxGenerations: 8 });
  const qubo = runQUBOAnnealing(net, trips, { maxSteps: 10 });
  const qga = runQGA(net, trips, { popSize: 8, maxGenerations: 8 });

  for (const res of [cga, qubo, qga]) {
    assert.ok(res && res.metrics);
    assert.ok(Number.isFinite(res.metrics.totalTravelTime) && res.metrics.totalTravelTime > 0);
    assert.ok(res.convergenceHistory.length > 0);
  }
});
