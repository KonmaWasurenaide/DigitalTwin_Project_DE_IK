import React, { useState } from "react";
import { Activity, AlertTriangle, Download, RefreshCw } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, downloadSimulationCsv } from "@/lib/api";
import type { LivePredictionResponse, UserRole } from "@/types/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { SeasonalAnalysisPanel } from "@/components/SeasonalAnalysisPanel";

interface Props {
  locationId: number | null;
  role: UserRole;
  onRunSaved: () => void;
}

function getAqiStatus(pm25: number) {
  if (pm25 <= 12) return { label: "Good", className: "bg-emerald-100 text-emerald-800" };
  if (pm25 <= 35.4) return { label: "Moderate", className: "bg-amber-100 text-amber-800" };
  return { label: "Unhealthy", className: "bg-red-100 text-red-800" };
}

function formatShortTime(iso: string) {
  return iso.slice(5, 16).replace("T", " ");
}

export const LivePredictionTab: React.FC<Props> = ({ locationId, role, onRunSaved }) => {
  const [data, setData] = useState<LivePredictionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAllModels, setShowAllModels] = useState(role === "researcher");
  const [mode, setMode] = useState<"live" | "seasonal">("live");

  const runLivePrediction = async () => {
    if (!locationId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.post<LivePredictionResponse>("/api/predictions/live", {
        location_id: locationId,
        hours: 72,
        initial_ratio: 0.55,
      });
      setData(res.data);
      onRunSaved();
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to fetch live OpenAQ/Open-Meteo data.");
    } finally {
      setLoading(false);
    }
  };

  const chartData =
    data?.series.map((p) => ({
      ...p,
      timeLabel: formatShortTime(p.timestamp),
    })) || [];

  const latestHybrid = data?.latest?.hybrid_a3_indoor_pm25 ?? 0;
  const status = getAqiStatus(latestHybrid);

  return (
    <div className="space-y-4">
      {role === "researcher" && (
        <div className="inline-flex rounded-lg border bg-slate-100 p-1">
          <button
            type="button"
            onClick={() => setMode("live")}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
              mode === "live"
                ? "bg-white text-slate-900 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Live Prediction (72h)
          </button>
          <button
            type="button"
            onClick={() => setMode("seasonal")}
            className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
              mode === "seasonal"
                ? "bg-white text-indigo-700 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Seasonal / Date Range (UC4)
          </button>
        </div>
      )}

      {role === "researcher" && mode === "seasonal" ? (
        <SeasonalAnalysisPanel locationId={locationId} />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">Live Indoor PM2.5 Prediction (UC1)</h2>
          <p className="text-sm text-slate-500">
            Fetches live OpenAQ outdoor PM2.5 + Open-Meteo weather and executes the Hybrid Physics–AI pipeline.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {role === "researcher" && data && (
            <Button variant="outline" size="sm" onClick={() => setShowAllModels((v) => !v)}>
              {showAllModels ? "Hide Physics / A1" : "Compare All Models"}
            </Button>
          )}
          {data && (
            <Button
              variant="outline"
              onClick={() => downloadSimulationCsv(data.run_id, `live_run_${data.run_id}.csv`)}
            >
              <Download className="mr-1.5 h-4 w-4" /> Export CSV (UC4)
            </Button>
          )}
          <Button onClick={runLivePrediction} disabled={loading || !locationId}>
            <RefreshCw className={`mr-1.5 h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            {loading ? "Fetching APIs..." : "Run Live Prediction"}
          </Button>
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {data && data.latest && (
        <>
          <div className="flex items-center gap-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>
              <strong>Unvalidated Model Estimate:</strong> {data.disclaimer} (Station:{" "}
              <strong>{data.station.station_name}</strong>)
            </span>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Estimated Indoor PM2.5 (Hybrid A3)</CardDescription>
                <CardTitle className="flex items-center justify-between text-3xl">
                  <span>{data.latest.hybrid_a3_indoor_pm25.toFixed(2)} µg/m³</span>
                  <Badge className={status.className}>{status.label}</Badge>
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Latest local timestamp: {formatShortTime(data.latest.timestamp)}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Measured Outdoor PM2.5 (OpenAQ)</CardDescription>
                <CardTitle className="text-3xl">{data.latest.outdoor_pm25.toFixed(2)} µg/m³</CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                RH: {data.latest.rh}% | Wind: {data.latest.wind} m/s
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>1h Forecast Outdoor (A2) / Indoor (A3)</CardDescription>
                <CardTitle className="text-2xl">
                  {data.latest.forecast_outdoor_pm25?.toFixed(2) ?? "—"} /{" "}
                  {data.latest.forecast_hybrid_indoor_pm25?.toFixed(2) ?? "—"} µg/m³
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-slate-500">
                Saved as Simulation Run #{data.run_id}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Activity className="h-4 w-4 text-emerald-600" />
                Observed Outdoor vs. Estimated Indoor PM2.5 ({data.location.name})
              </CardTitle>
            </CardHeader>
            <CardContent className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="timeLabel" tick={{ fontSize: 11 }} minTickGap={25} />
                  <YAxis unit=" µg/m³" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="outdoor_pm25"
                    name="Observed Outdoor (OpenAQ)"
                    stroke="#64748b"
                    strokeDasharray="5 5"
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="forecast_outdoor_pm25"
                    name="1h Forecast Outdoor (A2)"
                    stroke="#2563eb"
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="hybrid_a3_indoor_pm25"
                    name="Estimated Indoor – Hybrid A3"
                    stroke="#059669"
                    strokeWidth={2.5}
                    dot={false}
                  />
                  {showAllModels && (
                    <>
                      <Line
                        type="monotone"
                        dataKey="physics_indoor_pm25"
                        name="Physics-Only Baseline"
                        stroke="#dc2626"
                        dot={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="ai_a1_indoor_pm25"
                        name="Direct AI (A1)"
                        stroke="#d97706"
                        dot={false}
                      />
                    </>
                  )}
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </>
      )}
        </>
      )}
    </div>
  );
};