import React, { useEffect, useState } from "react";
import { BarChart3, Download } from "lucide-react";
import { api, downloadSimulationCsv } from "@/lib/api";
import type { HistoricalMetricsResponse, SimulationRunListItem, UserRole } from "@/types/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

interface Props {
  role: UserRole;
  refreshSignal: number;
}

export const HistoryAnalyticsTab: React.FC<Props> = ({ role, refreshSignal }) => {
  const [runs, setRuns] = useState<SimulationRunListItem[]>([]);
  const [metrics, setMetrics] = useState<HistoricalMetricsResponse | null>(null);

  useEffect(() => {
    api.get<SimulationRunListItem[]>("/api/simulations").then((res) => setRuns(res.data));

    if (role === "researcher") {
      api
        .get<HistoricalMetricsResponse>("/api/analytics/metrics")
        .then((res) => setMetrics(res.data))
        .catch(() => setMetrics(null));
    }
  }, [role, refreshSignal]);

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Saved Simulation Runs & Export (UC4)</CardTitle>
          <CardDescription>
            Download any previous live prediction or What-If experiment as a CSV dataset.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {runs.length === 0 ? (
            <p className="text-sm text-slate-500">
              No simulations saved yet. Run a Live Prediction or What-If Scenario first.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>ID</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Scenario</TableHead>
                  <TableHead>OpenAQ Station</TableHead>
                  <TableHead>Created At</TableHead>
                  <TableHead className="text-right">Export</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {runs.map((run) => (
                  <TableRow key={run.id}>
                    <TableCell className="font-medium">#{run.id}</TableCell>
                    <TableCell>
                      <Badge variant={run.run_type === "live_prediction" ? "default" : "secondary"}>
                        {run.run_type}
                      </Badge>
                    </TableCell>
                    <TableCell>{run.scenario_name || "—"}</TableCell>
                    <TableCell>{run.station_name || "—"}</TableCell>
                    <TableCell>{new Date(run.created_at).toLocaleString()}</TableCell>
                    <TableCell className="text-right">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => downloadSimulationCsv(run.id)}
                      >
                        <Download className="mr-1.5 h-3.5 w-3.5" /> CSV
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {role === "researcher" && metrics && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <BarChart3 className="h-5 w-5 text-emerald-600" />
              Researcher Model Validation (June 2024 Held-Out Test Set)
            </CardTitle>
            <CardDescription>
              Historical benchmark comparing Week 5 Calibrated Physics vs. Week 7 AI models (A1, A2, A3).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Model</TableHead>
                  <TableHead>RMSE (µg/m³)</TableHead>
                  <TableHead>MAE (µg/m³)</TableHead>
                  <TableHead>R²</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {Object.entries(metrics.models).map(([name, m]) => (
                  <TableRow key={name}>
                    <TableCell className="font-medium">{name}</TableCell>
                    <TableCell>{m.rmse}</TableCell>
                    <TableCell>{m.mae}</TableCell>
                    <TableCell>{m.r2}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
};