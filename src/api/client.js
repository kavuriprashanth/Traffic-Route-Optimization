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
  const timeoutMs = options.timeoutMs ?? 8000;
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
          ? payload.detail
          : `Request failed with status ${response.status}`;
      const err = new Error(String(detail));
      err.status = response.status;
      err.payload = payload;
      throw err;
    }

    return payload;
  } finally {
    clearTimeout(timer);
  }
}

export function fetchHealth(baseUrl = DEFAULT_BASE_URL) {
  return apiRequest('/api/v1/health', { timeoutMs: 4000 }, baseUrl);
}
