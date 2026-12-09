import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export const api = axios.create({
  baseURL: API_BASE_URL,
});

// Automatically attach JWT token from localStorage to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("dt_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// UC4: Download a saved simulation run as CSV from FastAPI StreamingResponse
export async function downloadSimulationCsv(runId: number, filename?: string): Promise<void> {
  const response = await api.get(`/api/simulations/${runId}/export`, {
    responseType: "blob",
  });
  const blobUrl = window.URL.createObjectURL(new Blob([response.data], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = blobUrl;
  link.setAttribute("download", filename || `simulation_run_${runId}.csv`);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

export interface SeasonalPoint {
  timestamp: string;
  outdoor_pm25: number;
  indoor_pm25: number;
  indoor_pm25_physics: number;
  indoor_pm25_a1: number;
  indoor_pm25_a3: number;
  io_ratio: number;
  io_ratio_a1: number;
  io_ratio_a3: number;
  temperature_c: number;
  relative_humidity_pct: number;
  wind_speed_ms: number;
}

export interface SeasonalAnalysisResponse {
  location: { id: number; name: string; timezone: string };
  station: { station_name: string; sensor_id: number; source: string };
  date_range: { start_date: string; end_date: string; record_count: number };
  is_validated: boolean;
  persisted: boolean;
  summary: {
    avg_outdoor_pm25: number;
    max_outdoor_pm25: number;
    avg_indoor_pm25: number;
    max_indoor_pm25: number;
    avg_io_ratio: number;
    peak_lag_hours: number;
    avg_indoor_pm25_a1: number;
    max_indoor_pm25_a1: number;
    avg_io_ratio_a1: number;
    peak_lag_hours_a1: number;
    avg_indoor_pm25_a3: number;
    max_indoor_pm25_a3: number;
    avg_io_ratio_a3: number;
    peak_lag_hours_a3: number;
    avg_temperature_c: number;
    avg_humidity_pct: number;
    avg_wind_speed_ms: number;
  };
  series: SeasonalPoint[];
}

// Researcher UC4: Stateless seasonal / historical date-range analysis (not saved to DB)
export async function runSeasonalAnalysis(payload: {
  location_id: number;
  start_date: string;
  end_date: string;
  initial_ratio?: number;
}): Promise<SeasonalAnalysisResponse> {
  const response = await api.post<SeasonalAnalysisResponse>("/api/predictions/seasonal", payload);
  return response.data;
}