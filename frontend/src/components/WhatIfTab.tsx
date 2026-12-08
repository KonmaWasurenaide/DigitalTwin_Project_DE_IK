import React, { useEffect, useState } from "react";
import { Download, Play, SlidersHorizontal } from "lucide-react";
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
import type { UserRole, WhatIfPreset, WhatIfResponse } from "@/types/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";

interface Props {
  locationId: number | null;
  role: UserRole;
  onRunSaved: () => void;
}

export const WhatIfTab: React.FC<Props> = ({ locationId, role, onRunSaved }) => {
  const [presets, setPresets] = useState<Record<string, WhatIfPreset>>({});
  const [selectedPreset, setSelectedPreset] = useState<string>("scenario_d");

  // Physical parameters (calibrated defaults)
  const [kBase, setKBase] = useState(0.1);
  const [cW, setCW] = useState(0.05);
  const [cH, setCH] = useState(0.001);
  const [alphaSource, setAlphaSource] = useState(12.0);
  const [betaPurifier, setBetaPurifier] = useState(15.0);

  const [result, setResult] = useState<WhatIfResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.get<Record<string, WhatIfPreset>>("/api/simulations/presets").then((res) => {
      setPresets(res.data);
    });
  }, []);

  const applyPreset = (key: string) => {
    setSelectedPreset(key);
    const p = presets[key];
    if (!p) return;
    setKBase(p.k_base);
    setCW(p.c_w);
    setCH(p.c_h);
    setAlphaSource(p.alpha_source);
    setBetaPurifier(p.beta_purifier);
  };

  const runSimulation = async () => {
    if (!locationId) return;
    setLoading(true);
    setError(null);
    try {
      const presetObj = presets[selectedPreset];
      const res = await api.post<WhatIfResponse>("/api/simulations/what-if", {
        location_id: locationId,
        scenario_name: role === "resident" && presetObj ? presetObj.name : "Custom What-If Experiment",
        k_base: kBase,
        c_w: cW,
        c_h: cH,
        alpha_source: alphaSource,
        beta_purifier: betaPurifier,
        hours: 72,
      });
      setResult(res.data);
      onRunSaved();
    } catch (err: any) {
      setError(err?.response?.data?.detail || "What-If simulation failed.");
    } finally {
      setLoading(false);
    }
  };

  const chartData =
    result?.series.map((p) => ({
      ...p,
      timeLabel: p.timestamp.slice(5, 16).replace("T", " "),
    })) || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">What-If Scenario Simulation (UC2)</h2>
          <p className="text-sm text-slate-500">
            Test how ventilation, cooking emissions, humidification, and air purifiers change indoor PM2.5.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {result && (
            <Button
              variant="outline"
              onClick={() => downloadSimulationCsv(result.run_id, `whatif_run_${result.run_id}.csv`)}
            >
              <Download className="mr-1.5 h-4 w-4" /> Export CSV (UC4)
            </Button>
          )}
          <Button onClick={runSimulation} disabled={loading || !locationId}>
            <Play className="mr-1.5 h-4 w-4" />
            {loading ? "Simulating..." : "Run What-If"}
          </Button>
        </div>
      </div>

      {/* Quick Presets (Both Resident & Researcher) */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Preset Scenarios</CardTitle>
          <CardDescription>Select a predefined residential condition or customize parameters below.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {Object.entries(presets).map(([key, p]) => (
            <Button
              key={key}
              size="sm"
              variant={selectedPreset === key ? "default" : "outline"}
              onClick={() => applyPreset(key)}
            >
              {p.name}
            </Button>
          ))}
        </CardContent>
      </Card>

      {/* Researcher Parameter Controls */}
      {role === "researcher" && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <SlidersHorizontal className="h-4 w-4 text-emerald-600" />
              Researcher Physical Parameter Controls
            </CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="space-y-1">
              <Label>Base Air Exchange k_base: {kBase.toFixed(4)} h⁻¹</Label>
              <input
                type="range"
                min={0.001}
                max={1.0}
                step={0.01}
                value={kBase}
                onChange={(e) => setKBase(parseFloat(e.target.value))}
                className="w-full accent-emerald-600"
              />
            </div>

            <div className="space-y-1">
              <Label>Wind Coefficient c_w: {cW.toFixed(2)}</Label>
              <input
                type="range"
                min={0.0}
                max={0.3}
                step={0.01}
                value={cW}
                onChange={(e) => setCW(parseFloat(e.target.value))}
                className="w-full accent-emerald-600"
              />
            </div>

            <div className="space-y-1">
              <Label>Humidity Deposition c_h: {cH.toFixed(5)}</Label>
              <input
                type="range"
                min={0.0}
                max={0.01}
                step={0.00025}
                value={cH}
                onChange={(e) => setCH(parseFloat(e.target.value))}
                className="w-full accent-emerald-600"
              />
            </div>

            <div className="space-y-1">
              <Label>Indoor Source (Cooking) α: {alphaSource.toFixed(1)} µg/(m³·h)</Label>
              <input
                type="range"
                min={0}
                max={30}
                step={1}
                value={alphaSource}
                onChange={(e) => setAlphaSource(parseFloat(e.target.value))}
                className="w-full accent-amber-600"
              />
            </div>

            <div className="space-y-1">
              <Label>Air Purifier (CADR) β: {betaPurifier.toFixed(1)} µg/(m³·h)</Label>
              <input
                type="range"
                min={0}
                max={30}
                step={1}
                value={betaPurifier}
                onChange={(e) => setBetaPurifier(parseFloat(e.target.value))}
                className="w-full accent-blue-600"
              />
            </div>
          </CardContent>
        </Card>
      )}

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {result && (
        <>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Baseline Mean</CardDescription>
                <CardTitle className="text-2xl">{result.summary.baseline_mean} µg/m³</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Scenario Mean</CardDescription>
                <CardTitle className="text-2xl text-emerald-700">
                  {result.summary.scenario_mean} µg/m³
                </CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Baseline Peak</CardDescription>
                <CardTitle className="text-2xl">{result.summary.baseline_peak} µg/m³</CardTitle>
              </CardHeader>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Scenario Peak</CardDescription>
                <CardTitle className="text-2xl text-amber-700">
                  {result.summary.scenario_peak} µg/m³
                </CardTitle>
              </CardHeader>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Comparison: Calibrated Baseline vs. {result.scenario_name}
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
                    name="Outdoor PM2.5 (OpenAQ)"
                    stroke="#94a3b8"
                    strokeDasharray="4 4"
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="baseline_indoor_pm25"
                    name="Baseline Indoor PM2.5"
                    stroke="#2563eb"
                    strokeWidth={2}
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="scenario_indoor_pm25"
                    name={result.scenario_name}
                    stroke="#dc2626"
                    strokeWidth={2.5}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
};