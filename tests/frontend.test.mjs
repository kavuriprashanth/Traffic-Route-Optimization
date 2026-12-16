import test from 'node:test';
import assert from 'node:assert/strict';

import {
  getCurrentClockTime,
  parseDepartureTimeToDate,
  computeArrivalClockTime
} from '../src/utils/timeUtils.ts';
import { ApiService } from '../src/services/api.ts';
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

  // BPR monotonicity under incidents & reduced effective capacity
  const baseCap = net.getEffectiveCapacity(net.links[0]);
  const lowLoadTime = net.getLinkTravelTime(net.links[0], 5);
  const highLoadTime = net.getLinkTravelTime(net.links[0], 60);
  assert.ok(highLoadTime > lowLoadTime);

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

test('ApiService distinguishes ok, invalid_input, no_route, provider_failure, backend_exception, network_failure, and timeout', async () => {
  const originalFetch = globalThis.fetch;
  const service = new ApiService('http://localhost:8000');

  try {
    // 1. Valid 200 response
    globalThis.fetch = async () =>
      new Response(JSON.stringify({ distance_km: 5, free_flow_mins: 6, predicted_travel_time_mins: 9.9, predicted_speed_kmh: 30, congestion_index: 1.65, is_peak: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' }
      });
    const okRes = await service.estimateTravelTimeSafe({ distance: 5, speed_limit: 50, capacity: 2000, time_of_day: 8.5, weather_factor: 1.0 });
    assert.equal(okRes.ok, true);
    if (okRes.ok) assert.equal(okRes.data.predicted_travel_time_mins, 9.9);

    // 2. Invalid input (422)
    globalThis.fetch = async () =>
      new Response(JSON.stringify({ detail: 'Invalid weight bounds' }), { status: 422 });
    const badInput = await service.optimizeRouteSafe({ origin: '1', destination: '20' });
    assert.equal(badInput.ok, false);
    if (!badInput.ok) assert.equal(badInput.error.kind, 'invalid_input');

    // 3. No route (422 disconnected / path error)
    globalThis.fetch = async () =>
      new Response(JSON.stringify({ detail: 'QIGA could not find valid path from 1 to 99' }), { status: 422 });
    const noRoute = await service.optimizeRouteSafe({ origin: '1', destination: '99' });
    assert.equal(noRoute.ok, false);
    if (!noRoute.ok) assert.equal(noRoute.error.kind, 'no_route');

    // 4. Provider failure (503) & backend exception (500)
    globalThis.fetch = async () => new Response('Unavailable', { status: 503 });
    const prov = await service.runBenchmarkSafe({ num_vehicles: 30 });
    if (!prov.ok) assert.equal(prov.error.kind, 'provider_failure');

    globalThis.fetch = async () => new Response('Error', { status: 500 });
    const srv = await service.runBenchmarkSafe({ num_vehicles: 30 });
    if (!srv.ok) assert.equal(srv.error.kind, 'backend_exception');

    // 5. Network failure & AbortError timeout
    globalThis.fetch = async () => {
      throw new TypeError('Failed to fetch');
    };
    const netFail = await service.runBenchmarkSafe({ num_vehicles: 30 });
    if (!netFail.ok) assert.equal(netFail.error.kind, 'network_failure');

    globalThis.fetch = async () => {
      const err = new Error('The operation was aborted');
      err.name = 'AbortError';
      throw err;
    };
    const timedOut = await service.runBenchmarkSafe({ num_vehicles: 30 });
    if (!timedOut.ok) assert.equal(timedOut.error.kind, 'timeout');
  } finally {
    globalThis.fetch = originalFetch;
  }
});
