import React, { useCallback, useEffect, useState } from "react";
import { LogOut, Wind } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import type { LocationItem } from "@/types/api";
import { AuthPage } from "@/components/AuthPage";
import { LocationManager } from "@/components/LocationManager";
import { LivePredictionTab } from "@/components/LivePredictionTab";
import { WhatIfTab } from "@/components/WhatIfTab";
import { HistoryAnalyticsTab } from "@/components/HistoryAnalyticsTab";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

export function App() {
  const { user, loading, logout } = useAuth();
  const [locations, setLocations] = useState<LocationItem[]>([]);
  const [selectedLocationId, setSelectedLocationId] = useState<number | null>(null);
  const [refreshSignal, setRefreshSignal] = useState(0);

  const loadLocations = useCallback(async () => {
    if (!user) return;
    const res = await api.get<LocationItem[]>("/api/locations");
    setLocations(res.data);
    if (res.data.length > 0 && !res.data.some((l) => l.id === selectedLocationId)) {
      const def = res.data.find((l) => l.is_default) || res.data[0];
      setSelectedLocationId(def.id);
    }
  }, [user, selectedLocationId]);

  useEffect(() => {
    loadLocations();
  }, [loadLocations]);

  if (loading) {
    return <div className="flex h-screen items-center justify-center text-slate-500">Loading...</div>;
  }

  if (!user) {
    return <AuthPage />;
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2.5">
            <Wind className="h-6 w-6 text-emerald-600" />
            <span className="text-lg font-bold">Indoor PM2.5 Digital Twin</span>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-sm text-slate-600">{user.full_name}</span>
            <Badge variant={user.role === "researcher" ? "default" : "secondary"}>
              {user.role === "researcher" ? "Researcher" : "Resident"}
            </Badge>
            <Button size="sm" variant="outline" onClick={logout}>
              <LogOut className="mr-1.5 h-4 w-4" /> Sign Out
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6">
        <LocationManager
          locations={locations}
          selectedLocationId={selectedLocationId}
          onSelect={setSelectedLocationId}
          onRefresh={loadLocations}
        />

        <Tabs defaultValue="live" className="space-y-4">
          <TabsList>
            <TabsTrigger value="live">Live Prediction (UC1)</TabsTrigger>
            <TabsTrigger value="whatif">What-If Scenarios (UC2)</TabsTrigger>
            <TabsTrigger value="history">
              {user.role === "researcher" ? "Export & Analytics (UC4)" : "Export History (UC4)"}
            </TabsTrigger>
          </TabsList>

          <TabsContent value="live">
            <LivePredictionTab
              locationId={selectedLocationId}
              role={user.role}
              onRunSaved={() => setRefreshSignal((s) => s + 1)}
            />
          </TabsContent>

          <TabsContent value="whatif">
            <WhatIfTab
              locationId={selectedLocationId}
              role={user.role}
              onRunSaved={() => setRefreshSignal((s) => s + 1)}
            />
          </TabsContent>

          <TabsContent value="history">
            <HistoryAnalyticsTab role={user.role} refreshSignal={refreshSignal} />
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
}

export default App;