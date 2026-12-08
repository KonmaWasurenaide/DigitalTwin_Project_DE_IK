export type UserRole = "resident" | "researcher";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface GeocodeResult {
  name: string;
  country?: string;
  admin1?: string;
  latitude: number;
  longitude: number;
  timezone: string;
}

export interface LocationItem {
  id: number;
  name: string;
  latitude: number;
  longitude: number;
  timezone: string;
  is_default: boolean;
  created_at: string;
}

export interface LiveSeriesPoint {
  timestamp: string;
  outdoor_pm25: number;
  forecast_outdoor_pm25: number | null;
  rh: number;
  wind: number;
  physics_indoor_pm25: number;
  ai_a1_indoor_pm25: number;
  hybrid_a3_indoor_pm25: number;
  forecast_hybrid_indoor_pm25: number | null;
}

export interface LivePredictionResponse {
  run_id: number;
  location: { id: number; name: string; timezone: string };
  station: {
    station_name: string;
    sensor_id: number;
    latitude: number;
    longitude: number;
    timezone: string;
    record_count: number;
  };
  is_validated: boolean;
  disclaimer: string;
  assumptions: Record<string, number>;
  latest: LiveSeriesPoint | null;
  series: LiveSeriesPoint[];
}

export interface WhatIfPreset {
  name: string;
  k_base: number;
  c_w: number;
  c_h: number;
  alpha_source: number;
  beta_purifier: number;
}

export interface WhatIfSeriesPoint {
  timestamp: string;
  outdoor_pm25: number;
  baseline_indoor_pm25: number;
  scenario_indoor_pm25: number;
}

export interface WhatIfResponse {
  run_id: number;
  scenario_name: string;
  location: { id: number; name: string; timezone: string };
  station: { station_name: string; record_count: number };
  is_validated: boolean;
  parameters: Record<string, number>;
  summary: {
    baseline_mean: number;
    scenario_mean: number;
    baseline_peak: number;
    scenario_peak: number;
  };
  series: WhatIfSeriesPoint[];
}

export interface SimulationRunListItem {
  id: number;
  location_id: number | null;
  run_type: "live_prediction" | "what_if";
  scenario_name: string | null;
  station_name: string | null;
  parameters_json: Record<string, number>;
  summary_json: Record<string, unknown> | null;
  created_at: string;
}

export interface HistoricalMetricsResponse {
  calibrated_params: Record<string, number>;
  models: Record<
    string,
    {
      rmse: number;
      mae: number;
      r2: number;
      feature_importances?: Record<string, number>;
    }
  >;
}