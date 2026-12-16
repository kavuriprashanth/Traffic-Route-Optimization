/**
 * Backend API Client Service
 * Bridges React Frontend with the Python FastAPI Graph Optimization & Estimation Engine
 * (Separate from external Stadia/OSRM road-geometry routing).
 * Returns structured error taxonomies so callers distinguish invalid input, no route,
 * timeout, network failure, provider failure, and backend exceptions.
 */

const API_BASE_URL = (import.meta as any).env?.VITE_API_BASE_URL || 'http://localhost:8000';

export type ApiErrorKind =
  | 'invalid_input'
  | 'no_route'
  | 'timeout'
  | 'network_failure'
  | 'backend_exception'
  | 'provider_failure';

export interface ApiErrorInfo {
  kind: ApiErrorKind;
  status?: number;
  message: string;
}

export type ApiCallResult<T> =
  | { ok: true; data: T; error?: never }
  | { ok: false; data?: never; error: ApiErrorInfo };

export interface BackendBenchmarkResult {
  algorithm: string;
  name: string;
  type: string;
  isQuantumInspired?: boolean;
  metrics: {
    tstt: number;
    avg_travel_time: number;
    total_distance_km?: number;
    max_vc: number;
    severe_bottlenecks: number;
    co2_kg: number;
    delay_mins: number;
    valid_route_pct?: number;
  };
  tsttDeltaPct: string;
  runtimeMs: number;
}

export interface BackendBenchmarkResponse {
  network: string;
  fleet_vehicles: number;
  timestamp: number;
  results: BackendBenchmarkResult[];
}

export interface TravelTimeEstimateResponse {
  distance_km: number;
  free_flow_mins: number;
  predicted_travel_time_mins: number;
  predicted_speed_kmh: number;
  congestion_index: number;
  is_peak: boolean;
  estimation_method?: string;
}

export class ApiService {
  private baseUrl: string;

  constructor(baseUrl: string = API_BASE_URL) {
    this.baseUrl = baseUrl;
  }

  private async requestJson<T>(
    path: string,
    init: RequestInit = {},
    timeoutMs: number = 15000
  ): Promise<ApiCallResult<T>> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const res = await fetch(`${this.baseUrl}${path}`, {
        ...init,
        signal: controller.signal
      });
      clearTimeout(timer);

      if (res.ok) {
        const data = (await res.json()) as T;
        return { ok: true, data };
      }

      let detail = `HTTP ${res.status} ${res.statusText}`;
      try {
        const errBody = await res.json();
        if (typeof errBody?.detail === 'string') {
          detail = errBody.detail;
        } else if (Array.isArray(errBody?.detail) && errBody.detail[0]?.msg) {
          detail = errBody.detail.map((d: any) => d.msg).join('; ');
        }
      } catch (parseErr) {
        console.warn('Could not parse backend JSON error response:', parseErr);
      }

      const lower = detail.toLowerCase();
      let kind: ApiErrorKind = 'backend_exception';
      if (lower.includes('could not find') || lower.includes('no_path') || lower.includes('disconnected')) {
        kind = 'no_route';
      } else if (res.status === 400 || res.status === 404 || res.status === 422) {
        kind = 'invalid_input';
      } else if (res.status === 502 || res.status === 503 || res.status === 504) {
        kind = 'provider_failure';
      }

      return { ok: false, error: { kind, status: res.status, message: detail } };
    } catch (err: any) {
      clearTimeout(timer);
      if (err?.name === 'AbortError') {
        return {
          ok: false,
          error: { kind: 'timeout', message: `Backend request to ${path} timed out after ${Math.round(timeoutMs / 1000)}s.` }
        };
      }
      return {
        ok: false,
        error: {
          kind: 'network_failure',
          message: err?.message || `Network failure connecting to ${this.baseUrl}${path}.`
        }
      };
    }
  }

  async checkHealth(): Promise<boolean> {
    const res = await this.requestJson<{ status?: string }>('/health', { method: 'GET' }, 3000);
    return res.ok;
  }

  async getNetworkStatusSafe(): Promise<ApiCallResult<any>> {
    return this.requestJson<any>('/traffic/network', { method: 'GET' }, 8000);
  }

  async optimizeRouteSafe(params: {
    origin: string;
    destination: string;
    algorithm?: string;
    seed?: number;
    weights?: {
      timeWeight: number;
      congestionWeight: number;
      distanceWeight: number;
      fuelWeight: number;
      emissionsWeight: number;
    };
  }): Promise<ApiCallResult<any>> {
    return this.requestJson<any>(
      '/routes/optimize',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
      },
      15000
    );
  }

  async runBenchmarkSafe(params: {
    num_vehicles: number;
    max_steps?: number;
    pop_size?: number;
    seed?: number;
  }): Promise<ApiCallResult<BackendBenchmarkResponse>> {
    return this.requestJson<BackendBenchmarkResponse>(
      '/benchmark/run',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
      },
      25000
    );
  }

  async estimateTravelTimeSafe(params: {
    distance: number;
    speed_limit: number;
    capacity: number;
    time_of_day: number;
    weather_factor: number;
  }): Promise<ApiCallResult<TravelTimeEstimateResponse>> {
    return this.requestJson<TravelTimeEstimateResponse>(
      '/ml/predict',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
      },
      8000
    );
  }

  async getNetworkStatus(): Promise<any> {
    const res = await this.getNetworkStatusSafe();
    return res.ok ? res.data : null;
  }

  async optimizeRoute(params: Parameters<ApiService['optimizeRouteSafe']>[0]): Promise<any> {
    const res = await this.optimizeRouteSafe(params);
    return res.ok ? res.data : null;
  }

  async runBenchmark(params: Parameters<ApiService['runBenchmarkSafe']>[0]): Promise<BackendBenchmarkResponse | null> {
    const res = await this.runBenchmarkSafe(params);
    return res.ok ? res.data : null;
  }

  async estimateTravelTime(params: Parameters<ApiService['estimateTravelTimeSafe']>[0]): Promise<TravelTimeEstimateResponse | null> {
    const res = await this.estimateTravelTimeSafe(params);
    return res.ok ? res.data : null;
  }
}

export const api = new ApiService();
