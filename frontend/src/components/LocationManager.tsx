import React, { useState } from "react";
import { MapPin, Plus, Search, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import type { GeocodeResult, LocationItem } from "@/types/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

interface Props {
  locations: LocationItem[];
  selectedLocationId: number | null;
  onSelect: (id: number) => void;
  onRefresh: () => Promise<void>;
}

export const LocationManager: React.FC<Props> = ({
  locations,
  selectedLocationId,
  onSelect,
  onRefresh,
}) => {
  const [query, setQuery] = useState("");
  const [searchResults, setSearchResults] = useState<GeocodeResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim().length < 2) return;
    setSearching(true);
    setError(null);
    try {
      const res = await api.get<GeocodeResult[]>("/api/locations/search", {
        params: { q: query.trim() },
      });
      setSearchResults(res.data);
      if (res.data.length === 0) setError("No matching cities found.");
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Geocoding search failed.");
    } finally {
      setSearching(false);
    }
  };

  const handleAddLocation = async (item: GeocodeResult) => {
    try {
      const label = [item.name, item.admin1, item.country].filter(Boolean).join(", ");
      const res = await api.post<LocationItem>("/api/locations", {
        name: label,
        latitude: item.latitude,
        longitude: item.longitude,
        timezone: item.timezone,
        is_default: false,
      });
      setSearchResults([]);
      setQuery("");
      await onRefresh();
      onSelect(res.data.id);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to save location.");
    }
  };

  const handleDelete = async (id: number) => {
    await api.delete(`/api/locations/${id}`);
    await onRefresh();
  };

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-lg">
          <MapPin className="h-5 w-5 text-emerald-600" />
          Location Selector (UC3)
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <form onSubmit={handleSearch} className="flex gap-2">
          <Input
            placeholder="Search a city (e.g., Houston, Budapest, London)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <Button type="submit" disabled={searching}>
            <Search className="mr-1.5 h-4 w-4" />
            {searching ? "Searching..." : "Search"}
          </Button>
        </form>

        {error && <p className="text-sm text-red-600">{error}</p>}

        {searchResults.length > 0 && (
          <div className="rounded-md border bg-slate-50 p-2 space-y-1.5">
            <p className="text-xs font-medium text-slate-500">Click to add location:</p>
            {searchResults.map((r, idx) => (
              <div
                key={`${r.latitude}-${r.longitude}-${idx}`}
                className="flex items-center justify-between rounded bg-white px-3 py-2 text-sm border"
              >
                <div>
                  <span className="font-medium">{r.name}</span>
                  <span className="text-slate-500">
                    {r.admin1 ? `, ${r.admin1}` : ""}
                    {r.country ? `, ${r.country}` : ""} ({r.latitude.toFixed(2)}, {r.longitude.toFixed(2)})
                  </span>
                </div>
                <Button size="sm" variant="outline" onClick={() => handleAddLocation(r)}>
                  <Plus className="mr-1 h-3.5 w-3.5" /> Add
                </Button>
              </div>
            ))}
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          {locations.map((loc) => {
            const active = loc.id === selectedLocationId;
            return (
              <div
                key={loc.id}
                onClick={() => onSelect(loc.id)}
                className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm transition ${
                  active
                    ? "border-emerald-600 bg-emerald-50 text-emerald-900 font-medium"
                    : "border-slate-200 bg-white hover:bg-slate-50"
                }`}
              >
                <span>{loc.name}</span>
                {loc.is_default && <Badge variant="secondary">Default</Badge>}
                {!loc.is_default && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete(loc.id);
                    }}
                    className="text-slate-400 hover:text-red-600"
                    title="Delete location"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
};