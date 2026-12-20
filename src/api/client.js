/**
 * Meridian backend API client.
 * All third-party routing/geocoding API keys live on the backend only.
 */

import { buildApiUrl } from '../lib/formatters.js';

const DEFAULT_BASE_URL =
  typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE_URL
    ? import.meta.env.VITE_API_BASE_URL
    : '';

export async function apiRequest(path, options = {}, baseUrl = DEFAULT_BASE_URL) {
  const url = buildApiUrl(baseUrl, path);
  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? 15000;
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      method: options.method || 'GET',
      headers: {
        'Content-Type': 'application/json',
        ...(options.headers || {}),
      },
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal || controller.signal,
    });

    const contentType = response.headers.get('content-type') || '';
    const payload = contentType.includes('application/json')
      ? await response.json()
      : await response.text();

    if (!response.ok) {
      const detail =
        typeof payload === 'object' && payload?.detail
          ? typeof payload.detail === 'string'
            ? payload.detail
            : JSON.stringify(payload.detail)
          : `Request failed with status ${response.status}`;
      const err = new Error(detail);
      err.status = response.status;
      err.payload = payload;
      throw err;
    }

    return payload;
  } finally {
    clearTimeout(timer);
  }
}

function toQueryString(params = {}) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : '';
}

export function fetchHealth(baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/health', { timeoutMs: 4000 }, baseUrl);
}

export function fetchNetworks(baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/networks', {}, baseUrl);
}

export function fetchNetwork(networkId, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(`/api/v1/networks/${encodeURIComponent(networkId)}`, {}, baseUrl);
}

export function geocodePlaces(query, limit = 6, signal, baseUrl = DEFAULT_BASE_URL) {
  const qs = toQueryString({ q: query, limit });
  return apiRequest(`/api/v1/geocode${qs}`, { signal, timeoutMs: 10000 }, baseUrl);
}

export function computeRoutes(payload, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/route', { method: 'POST', body: payload, timeoutMs: 25000 }, baseUrl);
}

export function computeAlternatives(payload, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(
    '/api/v1/alternatives',
    { method: 'POST', body: payload, timeoutMs: 25000 },
    baseUrl
  );
}

export function fetchSimulation(params = {}, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(`/api/v1/simulate${toQueryString(params)}`, {}, baseUrl);
}

export function updateSimulation(body, params = {}, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(
    `/api/v1/simulate${toQueryString(params)}`,
    { method: 'POST', body },
    baseUrl
  );
}

export function fetchIncidents(networkId, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(`/api/v1/incidents${toQueryString({ network_id: networkId })}`, {}, baseUrl);
}

export function createIncident(body, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/incidents', { method: 'POST', body }, baseUrl);
}

export function deleteIncident(incidentId, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(`/api/v1/incidents/${encodeURIComponent(incidentId)}`, { method: 'DELETE' }, baseUrl);
}

export function clearIncidents(networkId, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(
    `/api/v1/incidents${toQueryString({ network_id: networkId })}`,
    { method: 'DELETE' },
    baseUrl
  );
}

export function runBenchmark(body, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(
    '/api/v1/benchmark',
    { method: 'POST', body, timeoutMs: 60000 },
    baseUrl
  );
}

export function runComparison(body, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(
    '/api/v1/compare',
    { method: 'POST', body, timeoutMs: 60000 },
    baseUrl
  );
}

export function fetchRuns(limit = 25, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(`/api/v1/runs${toQueryString({ limit })}`, {}, baseUrl);
}

export function fetchRunById(runId, baseUrl = DEFAULT_BASE_URL) {
  return apiRequest(`/api/v1/runs/${encodeURIComponent(runId)}`, {}, baseUrl);
}

export function fetchAnalyticsSummary(baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/analytics/summary', {}, baseUrl);
}

export function fetchLiveStatus(baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/live/status', { timeoutMs: 8000 }, baseUrl);
}

export function fetchLiveTraffic(baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/live/traffic', { timeoutMs: 20000 }, baseUrl);
}

export function refreshLiveTraffic(baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/live/refresh', { method: 'POST', timeoutMs: 25000 }, baseUrl);
}
