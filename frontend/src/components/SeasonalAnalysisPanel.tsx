import React, { useState } from "react";
import { Calendar, Download, Flower2, Leaf, Loader2, Play, Snowflake, Sun } from "lucide-react";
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
import { runSeasonalAnalysis, type SeasonalAnalysisResponse } from "@/lib/api";

interface SeasonalAnalysisPanelProps {
  locationId: number | null;
}

const SEASON_PRESETS = [
  { id: "winter", label: "Winter", icon: Snowflake, start: "2026-01-10", end: "2026-01-24" },
  { id: "spring", label: "Spring", icon: Flower2, start: "2026-04-10", end: "2026-04-24" },
  { id: "summer", label: "Summer", icon: Sun, start: "2026-07-10", end: "2026-07-24" },
  { id: "autumn", label: "Autumn", icon: Leaf, start: "2026-10-10", end: "2026-10-24" },
];

export const SeasonalAnalysisPanel: React.FC<SeasonalAnalysisPanelProps> = ({ locationId }) => {
  const [startDate, setStartDate] = useState<string>("2026-01-10");
  const [endDate, setEndDate] = useState<string>("2026-01-24");
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<SeasonalAnalysisResponse | null>(null);

  const handleRun = async () => {
    if (!locationId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await runSeasonalAnalysis({
        location_id: locationId,
        start_date: startDate,
        end_date: endDate,
        initial_ratio: 0.55,
      });
      setData(res);
    } catch (err: any) {
      setError(err?.response?.data?.detail || err?.message || "Failed to run seasonal analysis.");
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadCsv = () => {
    if (!data) return;
    const headers = [
      "timestamp",
      "outdoor_pm25_ug_m3",
      "indoor_pm25_ug_m3",
      "io_ratio",
      "temperature_c",
      "relative_humidity_pct",
      "wind_speed_ms",
    ];
    const rows = data.series.map((p) =>
      [
        p.timestamp,
        p.outdoor_pm25,
        p.indoor_pm25,
        p.io_ratio,
        p.temperature_c,
        p.relative_humidity_pct,
        p.wind_speed_ms,
      ].join(",")
    );
    const csvContent = [headers.join(","), ...rows].join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);

    const safeName = data.location.name.replace(/[^a-zA-Z0-9_-]/g, "_");
    const a = document.createElement("a");
    a.href = url;
    a.download = `seasonal_impact_${safeName}_${data.date_range.start_date}_to_${data.date_range.end_date}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      <div className="rounded-xl border bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-lg font-semibold flex items-center gap-2">
              <Calendar className="h-5 w-5 text-indigo-600" />
              Seasonal &amp; Historical Date Range Analysis (Researcher UC4)
            </h3>
            <p className="text-sm text-slate-500">
              Válassz évszakot vagy két dátumot. Az adatok nem mentődnek az adatbázisba, csak CSV-ként letölthetők.
            </p>
          </div>
          {data && (
            <button
              type="button"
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
            type="button"
            onClick={handleRun}
            disabled={loading || !locationId}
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
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Avg Indoor / Outdoor (I/O) Ratio</div>
              <div className="mt-1 text-2xl font-bold text-indigo-600">
                {data.summary.avg_io_ratio.toFixed(2)}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Infiltration factor ({Math.round(data.summary.avg_io_ratio * 100)}%)
              </div>
            </div>

            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Peak Lag Time</div>
              <div className="mt-1 text-2xl font-bold text-amber-600">
                {data.summary.peak_lag_hours} h
              </div>
              <div className="mt-1 text-xs text-slate-500">Cross-correlation infiltration delay</div>
            </div>

            <div className="rounded-xl border bg-white p-4 shadow-sm">
              <div className="text-xs font-medium text-slate-500">Avg Outdoor vs. Indoor PM2.5</div>
              <div className="mt-1 text-xl font-bold text-slate-800">
                {data.summary.avg_outdoor_pm25} / {data.summary.avg_indoor_pm25}{" "}
                <span className="text-xs font-normal text-slate-500">µg/m³</span>
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Peak: {data.summary.max_outdoor_pm25} / {data.summary.max_indoor_pm25} µg/m³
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
            <div className="mb-4">
              <h4 className="font-semibold text-slate-800">
                Outdoor vs. Estimated Indoor PM2.5 — {data.location.name} ({data.date_range.start_date} –{" "}
                {data.date_range.end_date})
              </h4>
              <p className="text-xs text-slate-500">
                Source: {data.station.station_name} + Open-Meteo Archive · Model: Calibrated
                Mass-Balance (Unvalidated Estimate)
              </p>
            </div>

            <div className="h-80 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.series} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="timestamp" tick={{ fontSize: 11 }} minTickGap={35} />
                  <YAxis unit=" µg/m³" tick={{ fontSize: 11 }} />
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
                  <Line
                    type="monotone"
                    dataKey="indoor_pm25"
                    name="Estimated Indoor PM2.5 (µg/m³)"
                    stroke="#4f46e5"
                    strokeWidth={2.5}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </div>
  );
};