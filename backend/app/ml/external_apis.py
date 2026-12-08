import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
import requests


def search_locations(query: str, count: int = 5) -> List[Dict[str, Any]]:
    """Search cities/coordinates by name using Open-Meteo Geocoding API (UC3)."""
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {"name": query, "count": count, "language": "en", "format": "json"}
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()

    results = resp.json().get("results", [])
    return [
        {
            "name": r.get("name"),
            "country": r.get("country"),
            "admin1": r.get("admin1"),
            "latitude": r.get("latitude"),
            "longitude": r.get("longitude"),
            "timezone": r.get("timezone", "UTC"),
        }
        for r in results
    ]


def fetch_current_openaq_pm25(
    lat: float,
    lon: float,
    start_dt: datetime,
    end_dt: datetime,
    api_key: Optional[str] = None,
    radius: int = 25000,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Fetch hourly outdoor PM2.5 from the nearest active OpenAQ v3 station.
    Tries all nearby stations ordered by most recent activity; if all OpenAQ
    stations are offline/delayed, falls back to Open-Meteo Air Quality PM2.5.
    """
    key = api_key or os.getenv("OPENAQ_API_KEY")
    headers = {"X-API-Key": key} if key else {}

    loc_url = "https://api.openaq.org/v3/locations"
    loc_params = {
        "coordinates": f"{lat},{lon}",
        "radius": radius,
        "parameters_id": 2,  # PM2.5
        "limit": 20,
    }
    resp = requests.get(loc_url, headers=headers, params=loc_params, timeout=15)
    resp.raise_for_status()
    locations = resp.json().get("results", [])

    # Sort locations so those with the most recent measurements are tried first
    locations.sort(
        key=lambda loc: (loc.get("datetimeLast") or {}).get("utc") or "",
        reverse=True,
    )

    candidates: List[Tuple[int, str]] = []
    for loc in locations:
        for sensor in loc.get("sensors", []):
            if sensor.get("parameter", {}).get("name") == "pm25":
                candidates.append((sensor.get("id"), loc.get("name", "Unknown Station")))

    meas_params = {
        "datetime_from": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "datetime_to": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "limit": 100,
    }

    for sensor_id, station_name in candidates:
        meas_url = f"https://api.openaq.org/v3/sensors/{sensor_id}/hours"
        m_resp = requests.get(meas_url, headers=headers, params=meas_params, timeout=15)
        if not m_resp.ok:
            continue

        records = m_resp.json().get("results", [])
        rows = []
        for r in records:
            dt_str = r.get("period", {}).get("datetimeFrom", {}).get("utc")
            val = r.get("value")
            if dt_str is not None and val is not None:
                rows.append({
                    "datetime": pd.to_datetime(dt_str).tz_localize(None),
                    "pm25": float(val),
                })

        if len(rows) >= 4:
            meta = {"station_name": station_name, "sensor_id": sensor_id}
            return pd.DataFrame(rows), meta

    # Fallback: Open-Meteo Air Quality hourly PM2.5 if OpenAQ stations have dropouts
    aq_url = "https://air-quality-api.open-meteo.com/v1/air-quality"
    aq_params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "pm2_5",
        "past_days": 3,
        "forecast_days": 1,
        "timezone": "UTC",
    }
    aq_resp = requests.get(aq_url, params=aq_params, timeout=15)
    aq_resp.raise_for_status()
    hourly = aq_resp.json().get("hourly", {})
    df_fallback = pd.DataFrame({
        "datetime": pd.to_datetime(hourly.get("time", [])),
        "pm25": pd.to_numeric(hourly.get("pm2_5", []), errors="coerce"),
    }).dropna()

    if len(df_fallback) < 4:
        raise ValueError(f"No recent hourly PM2.5 data available from OpenAQ or Open-Meteo near ({lat}, {lon}).")

    meta = {"station_name": "Open-Meteo Air Quality (OpenAQ Fallback)", "sensor_id": 0}
    return df_fallback, meta


def fetch_current_weather_context(lat: float, lon: float, past_days: int = 3) -> pd.DataFrame:
    """Fetch hourly Relative Humidity (%) and Wind Speed (m/s) from Open-Meteo (UTC)."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "relative_humidity_2m,wind_speed_10m",
        "wind_speed_unit": "ms",
        "past_days": past_days,
        "forecast_days": 1,
        "timezone": "UTC",
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    hourly = resp.json().get("hourly", {})

    return pd.DataFrame({
        "datetime": pd.to_datetime(hourly["time"]),
        "rh": pd.to_numeric(hourly["relative_humidity_2m"], errors="coerce"),
        "wind": pd.to_numeric(hourly["wind_speed_10m"], errors="coerce"),
    })


def fetch_and_harmonize_live_data(
    lat: float,
    lon: float,
    timezone_str: str = "America/Chicago",
    hours: int = 72,
    api_key: Optional[str] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Full live data integration pipeline (UC1 & UC3):
    1. Fetch OpenAQ PM2.5 + Open-Meteo RH/Wind
    2. Floor timestamps to hourly UTC and inner-merge
    3. Drop NaN, duplicates, and negative readings
    4. Convert UTC timestamps to target location's local time (naive) for diurnal features
    """
    end_time = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    start_time = end_time - timedelta(hours=hours)

    raw_openaq, station_meta = fetch_current_openaq_pm25(lat, lon, start_time, end_time, api_key=api_key)
    raw_weather = fetch_current_weather_context(lat, lon, past_days=max(1, hours // 24))

    raw_openaq["datetime"] = raw_openaq["datetime"].dt.floor("h")
    raw_weather["datetime"] = raw_weather["datetime"].dt.floor("h")

    df = pd.merge(raw_openaq, raw_weather, on="datetime", how="inner")
    df = df.dropna().drop_duplicates(subset=["datetime"]).sort_values("datetime").reset_index(drop=True)
    df = df[(df["pm25"] >= 0) & (df["rh"] >= 0) & (df["wind"] >= 0)].reset_index(drop=True)

    if len(df) < 4:
        raise ValueError("Not enough harmonized hourly records (< 4) to run lagged forecasts.")

    # Align UTC to local timezone so diurnal sin/cos features match training distribution
    df["datetime"] = (
        df["datetime"]
        .dt.tz_localize("UTC")
        .dt.tz_convert(timezone_str)
        .dt.tz_localize(None)
    )

    metadata = {
        "station_name": station_meta["station_name"],
        "sensor_id": station_meta["sensor_id"],
        "latitude": lat,
        "longitude": lon,
        "timezone": timezone_str,
        "record_count": len(df),
    }
    return df, metadata