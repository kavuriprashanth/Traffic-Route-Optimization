/**
 * Backend API Client Service
 * Bridges React Frontend with the Python FastAPI Graph Optimization & Estimation Engine
 * (Separate from external Stadia/OSRM road-geometry routing).
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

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

  async checkHealth(): Promise<boolean> {
    try {
      const controller = new AbortController();
      const id = setTimeout(() => controller.abort(), 3000);
      const res = await fetch(`${this.baseUrl}/health`, { method: 'GET', signal: controller.signal });
      clearTimeout(id);
      return res.ok;
    } catch {
      return false;
    }
  }

  async getNetworkStatus(): Promise<any> {
    try {
      const res = await fetch(`${this.baseUrl}/traffic/network`);
      if (res.ok) return await res.json();
      return null;
    } catch {
      return null;
    }
  }

  async optimizeRoute(params: {
    origin: string;
    destination: string;
    algorithm?: string;
    weights?: {
      timeWeight: number;
      congestionWeight: number;
      distanceWeight: number;
      fuelWeight: number;
      emissionsWeight: number;
    };
  }): Promise<any> {
    try {
      const res = await fetch(`${this.baseUrl}/routes/optimize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
      });
      if (res.ok) return await res.json();
      return null;
    } catch {
      return null;
    }
  }

  async runBenchmark(params: {
    num_vehicles: number;
    max_steps?: number;
    pop_size?: number;
    seed?: number;
  }): Promise<BackendBenchmarkResponse | null> {
    try {
      const res = await fetch(`${this.baseUrl}/benchmark/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
      });
      if (res.ok) return await res.json();
      return null;
    } catch {
      return null;
    }
  }

  async estimateTravelTime(params: {
    distance: number;
    speed_limit: number;
    capacity: number;
    time_of_day: number;
    weather_factor: number;
  }): Promise<TravelTimeEstimateResponse | null> {
    try {
      const res = await fetch(`${this.baseUrl}/ml/predict`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
      });
      if (res.ok) return await res.json();
      return null;
    } catch {
      return null;
    }
  }
}

export const api = new ApiService();
