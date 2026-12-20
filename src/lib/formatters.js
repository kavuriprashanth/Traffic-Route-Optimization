/**
 * Deterministic formatting and congestion-classification helpers.
 * Pure ESM with no browser-only dependencies.
 */

import { CONGESTION_BANDS } from './constants.js';

export function classifyCongestion(vcRatio) {
  if (!Number.isFinite(vcRatio) || vcRatio < 0) {
    return { id: 'unknown', label: 'Unknown', color: '#64748B' };
  }
  const band = CONGESTION_BANDS.find((entry) => vcRatio < entry.maxVc);
  return band || CONGESTION_BANDS[CONGESTION_BANDS.length - 1];
}

export function formatDurationMinutes(minutes) {
  if (!Number.isFinite(minutes) || minutes < 0) return '—';
  if (minutes < 1) return `${Math.round(minutes * 60)} s`;
  if (minutes < 60) return `${minutes.toFixed(1)} min`;
  const hours = Math.floor(minutes / 60);
  const rem = Math.round(minutes % 60);
  return `${hours} h ${rem} min`;
}

export function formatDistanceKm(km) {
  if (!Number.isFinite(km) || km < 0) return '—';
  return `${km.toFixed(2)} km`;
}

export function formatRatio(value, digits = 2) {
  if (!Number.isFinite(value)) return '—';
  return value.toFixed(digits);
}

export function buildApiUrl(baseUrl, path) {
  const cleanBase = String(baseUrl || '').replace(/\/+$/, '');
  const cleanPath = String(path || '').startsWith('/') ? path : `/${path}`;
  return `${cleanBase}${cleanPath}`;
}
