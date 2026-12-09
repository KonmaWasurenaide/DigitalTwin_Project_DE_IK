import { useState } from "react";
import { Calendar, Download, Loader2, Play, Snowflake, Sun, Leaf, Flower2 } from "lucide-react";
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
import { api } from "@/lib/api";

interface SeasonalPoint {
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

interface SeasonalAnalysisResponse {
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

interface SeasonalAnalysisPanelProps {
  locationId: number | null;
  locationName?: string;
}

const SEASON_PRESETS = [
  { id: "winter", label: "Winter", icon: Snowflake, start: "2026-01-10", end: "2026-01-24" },
  { id: "spring", label: "Spring", icon: Flower2, start: "2026-04-10", end: "2026-04-24" },
  { id: "summer", label: "Summer", icon: Sun, start: "2026-07-10", end: "2026-07-24" },
  { id: "autumn", label: "Autumn", icon: Leaf, start: "2026-10-10", end: "2026-10-24" },
];

export function SeasonalAnalysisPanel({
  locationId,
  locationName,
}: SeasonalAnalysisPanelProps) {
  const [startDate, setStartDate] = useState<string>("2026-01-10");
  const [endDate, setEndDate] = useState<string>("2026-01-24");
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<SeasonalAnalysisResponse | null>(null);

  const [showPhysics, setShowPhysics] = useState<boolean>(true);
  const [showA1, setShowA1] = useState<boolean>(true);
  const [showA3, setShowA3] = useState<boolean>(true);

  const handleRun = async () => {
    if (locationId === null) {
      setError("Válassz ki egy helyszínt az elemzés futtatása előtt.");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const base = api.defaults.baseURL || "";
      const endpoint = base.endsWith("/api")
        ? "/predictions/seasonal"
        : "/api/predictions/seasonal";

      const res = await api.post<SeasonalAnalysisResponse>(endpoint, {
        location_id: locationId,
        start_date: startDate,
        end_date: endDate,
        initial_ratio: 0.55,
      });
      setData(res.data);
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } }; message?: string };
      setError(
        axiosErr?.response?.data?.detail ||
          axiosErr?.message ||
          "Failed to run seasonal analysis."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadCsv = () => {
    if (!data) return;
    const headers = [
      "timestamp",
      "outdoor_pm25_ug_m3",
      "indoor_pm25_physics_ug_m3",
      "indoor_pm25_a1_ug_m3",
      "indoor_pm25_a3_ug_m3",
      "io_ratio_physics",
      "io_ratio_a1",
      "io_ratio_a3",
      "temperature_c",
      "relative_humidity_pct",
      "wind_speed_ms",
    ];
    const rows = data.series.map((p) =>
      [
        p.timestamp,
        p.outdoor_pm25,
        p.indoor_pm25_physics,
        p.indoor_pm25_a1,
        p.indoor_pm25_a3,
        p.io_ratio,
        p.io_ratio_a1,
        p.io_ratio_a3,
        p.temperature_c,
        p.relative_humidity_pct,
        p.wind_speed_ms,
      ].join(",")
    );
    const csvContent = [headers.join(","), ...rows].join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);

    const activeName = data.location?.name || locationName || "location";
    const safeName = activeName.replace(/[^a-zA-Z0-9_-]/g, "_");
    const a = document.createElement("a");
    a.href = url;
    a.download = `seasonal_impact_${safeName}_${data.date_range.start_date}_to_${data.date_range.end_date}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const displayLocation = data?.location?.name || locationName;

  return (
    <div className="space-y-6">
      <div className="rounded-xl border bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-lg font-semibold flex items-center gap-2">
              <Calendar className="h-5 w-5 text-indigo-600" />
              Seasonal &amp; Historical Date Range Analysis (Researcher UC4)
            </h3>
            <p className="text-sm text-slate-500">
              {displayLocation ? (
                <>
                  Helyszín: <span className="font-medium text-slate-700">{displayLocation}</span> —{" "}
                </>
              ) : null}
              Válassz évszakot vagy két dátumot. Az adatok nem mentődnek az adatbázisba, csak
              CSV-ként letölthetők.
            </p>
          </div>
          {data && (
            <button
              onClick={handleDownloadCsv}
              className="inline-flex items-center gap-2 rounded-lg border border-emerald-600 bg-emerald-50 px-3.5 py-2 text-sm font-medium text-emerald-700 hover:bg-emerald-100 transition"
            >
              <Download className="h-4 w-4" />
              Download CSV
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium uppercase tracking-wide text-slate-500 mr-1">
            Season presets:
          </span>
          {SEASON_PRESETS.map((s) => {
            const Icon = s.icon;
            const active = startDate === s.start && endDate === s.end;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => {
                  setStartDate(s.start);
                  setEndDate(s.end);
                }}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? "border-indigo-600 bg-indigo-50 text-indigo-700"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {s.label}
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-end gap-4">
          <div className="flex flex-col gap-1">
            <label className="text-xs font-medium text-slate-600">Start Date</label>
            <input
              type="date"
              value={startDate}
              max={endDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="flex flex-col gap-1">
            <label className="text-xs font-medium text-slate-600">End Date</label>
            <input
              type="date"
              value={endDate}
              min={startDate}
              max={new Date().toISOString().split("T")[0]}
              onChange={(e) => setEndDate(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <button
            onClick={handleRun}
            disabled={loading || locationId === null}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50 transition"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            {loading ? "Fetching & Simulating..." : "Run Seasonal Analysis"}
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}
      </div>

      {data && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Avg I/O Ratio (Hybrid A3)</div>
              <div className="mt-1 text-2xl font-bold text-emerald-600">
                {data.summary.avg_io_ratio_a3.toFixed(2)}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Direct A1:{" "}
                <span className="font-medium text-amber-600">
                  {data.summary.avg_io_ratio_a1.toFixed(2)}
                </span>
                {" · "}
                Physics:{" "}
                <span className="font-medium text-indigo-600">
                  {data.summary.avg_io_ratio.toFixed(2)}
                </span>
              </div>
            </div>

            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">
                Peak Lag Time (A3 / A1 / Phys)
              </div>
              <div className="mt-1 text-2xl font-bold text-slate-800">
                {data.summary.peak_lag_hours_a3} h{" "}
                <span className="text-sm font-normal text-slate-400">
                  / {data.summary.peak_lag_hours_a1} h / {data.summary.peak_lag_hours} h
                </span>
              </div>
              <div className="mt-1 text-xs text-slate-500">Cross-correlation infiltration delay</div>
            </div>

            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Avg PM2.5 (µg/m³)</div>
              <div className="mt-1 text-sm font-semibold text-slate-800 space-y-0.5">
                <div>
                  Outdoor: {data.summary.avg_outdoor_pm25} (peak {data.summary.max_outdoor_pm25})
                </div>
                <div className="text-xs font-normal text-slate-600">
                  A3: <strong className="text-emerald-700">{data.summary.avg_indoor_pm25_a3}</strong>
                  {" · "}
                  A1: <strong className="text-amber-700">{data.summary.avg_indoor_pm25_a1}</strong>
                  {" · "}
                  Phys: <strong className="text-indigo-700">{data.summary.avg_indoor_pm25}</strong>
                </div>
              </div>
            </div>

            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Seasonal Weather Avg</div>
              <div className="mt-1 text-lg font-bold text-slate-800">
                {data.summary.avg_temperature_c}°C · {data.summary.avg_humidity_pct}% RH
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Wind: {data.summary.avg_wind_speed_ms} m/s · {data.date_range.record_count} hrs
              </div>
            </div>
          </div>

          <div className="rounded-xl border bg-white p-5 shadow-sm">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h4 className="font-semibold text-slate-800">
                  Outdoor vs. Estimated Indoor PM2.5 ({data.date_range.start_date} –{" "}
                  {data.date_range.end_date})
                </h4>
                <p className="text-xs text-slate-500">
                  Source: {data.station.station_name} + Open-Meteo Archive · Models: Hybrid A3,
                  Direct AI A1 &amp; Calibrated Mass-Balance (Unvalidated Estimates)
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 text-xs">
                <button
                  type="button"
                  onClick={() => setShowA3((v) => !v)}
                  className={`rounded-full border px-2.5 py-1 font-medium transition ${
                    showA3
                      ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                      : "border-slate-200 bg-white text-slate-400"
                  }`}
                >
                  Hybrid A3
                </button>
                <button
                  type="button"
                  onClick={() => setShowA1((v) => !v)}
                  className={`rounded-full border px-2.5 py-1 font-medium transition ${
                    showA1
                      ? "border-amber-500 bg-amber-50 text-amber-700"
                      : "border-slate-200 bg-white text-slate-400"
                  }`}
                >
                  Direct AI A1
                </button>
                <button
                  type="button"
                  onClick={() => setShowPhysics((v) => !v)}
                  className={`rounded-full border px-2.5 py-1 font-medium transition ${
                    showPhysics
                      ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                      : "border-slate-200 bg-white text-slate-400"
                  }`}
                >
                  Physics (Mass-Balance)
                </button>
              </div>
            </div>

            <div className="h-80 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.series} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="timestamp" tick={{ fontSize: 11 }} minTickGap={35} />
                  <YAxis
                    tick={{ fontSize: 11 }}
                    label={{
                      value: "PM2.5 (µg/m³)",
                      angle: -90,
                      position: "insideLeft",
                      fontSize: 11,
                    }}
                  />
                  <Tooltip />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="outdoor_pm25"
                    name="Outdoor PM2.5 (µg/m³)"
                    stroke="#64748b"
                    strokeWidth={2}
                    dot={false}
                  />
                  {showA3 && (
                    <Line
                      type="monotone"
                      dataKey="indoor_pm25_a3"
                      name="Hybrid AI (A3) Indoor"
                      stroke="#059669"
                      strokeWidth={2.5}
                      dot={false}
                    />
                  )}
                  {showA1 && (
                    <Line
                      type="monotone"
                      dataKey="indoor_pm25_a1"
                      name="Direct AI (A1) Indoor"
                      stroke="#d97706"
                      strokeWidth={2}
                      dot={false}
                    />
                  )}
                  {showPhysics && (
                    <Line
                      type="monotone"
                      dataKey="indoor_pm25_physics"
                      name="Physics (Mass-Balance) Indoor"
                      stroke="#4f46e5"
                      strokeWidth={1.8}
                      strokeDasharray="5 4"
                      dot={false}
                    />
                  )}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  );
}