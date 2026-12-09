from __future__ import annotations

import inspect
import os
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests

from .physics import simulate_advanced_indoor_aq


def _fetch_historical_weather(
    lat: float,
    lon: float,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Fetch hourly temperature, relative humidity, and wind speed from Open-Meteo Archive API."""
    today = datetime.utcnow().date()
    # Open-Meteo Archive API ~2-5 napos késéssel frissül; nagyon friss dátumoknál a forecast endpointot használjuk
    use_forecast = start_date >= (today - timedelta(days=5))
    url = (
        "https://api.open-meteo.com/v1/forecast"
        if use_forecast
        else "https://archive-api.open-meteo.com/v1/archive"
    )
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m",
        "wind_speed_unit": "ms",
        "timezone": "UTC",
    }
    resp = requests.get(url, params=params, timeout=20)
    resp.raise_for_status()
    hourly = resp.json().get("hourly", {})

    df = pd.DataFrame(
        {
            "datetime": pd.to_datetime(hourly.get("time", [])),
            "temperature_c": pd.to_numeric(hourly.get("temperature_2m", []), errors="coerce"),
            "relative_humidity_pct": pd.to_numeric(
                hourly.get("relative_humidity_2m", []), errors="coerce"
            ),
            "wind_speed_ms": pd.to_numeric(hourly.get("wind_speed_10m", []), errors="coerce"),
        }
    ).dropna()

    if len(df) < 4:
        raise ValueError("Az Open-Meteo Archive API nem adott vissza elég órás időjárási adatot erre az időszakra.")
    return df


def _fetch_historical_pm25(
    lat: float,
    lon: float,
    start_date: date,
    end_date: date,
    api_key: Optional[str] = None,
    radius: int = 25000,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Try OpenAQ v3 historical hourly PM2.5 first; fall back to Open-Meteo Air Quality
    historical API if nearby stations lack sufficient coverage for the selected range.
    """
    expected_hours = max(24, ((end_date - start_date).days + 1) * 24)
    min_required = max(6, int(expected_hours * 0.4))

    key = api_key or os.getenv("OPENAQ_API_KEY")
    headers = {"X-API-Key": key} if key else {}

    try:
        loc_resp = requests.get(
            "https://api.openaq.org/v3/locations",
            headers=headers,
            params={
                "coordinates": f"{lat},{lon}",
                "radius": radius,
                "parameters_id": 2,
                "limit": 15,
            },
            timeout=15,
        )
        if loc_resp.ok:
            locations = loc_resp.json().get("results", [])
            candidates: List[Tuple[int, str]] = []
            for loc in locations:
                for sensor in loc.get("sensors", []):
                    if sensor.get("parameter", {}).get("name") == "pm25":
                        candidates.append((sensor.get("id"), loc.get("name", "Unknown Station")))

            meas_params = {
                "datetime_from": f"{start_date.isoformat()}T00:00:00Z",
                "datetime_to": f"{end_date.isoformat()}T23:59:59Z",
                "limit": 1000,
            }
            for sensor_id, station_name in candidates:
                m_resp = requests.get(
                    f"https://api.openaq.org/v3/sensors/{sensor_id}/hours",
                    headers=headers,
                    params=meas_params,
                    timeout=15,
                )
                if not m_resp.ok:
                    continue
                rows = []
                for r in m_resp.json().get("results", []):
                    dt_str = r.get("period", {}).get("datetimeFrom", {}).get("utc")
                    val = r.get("value")
                    if dt_str is not None and val is not None:
                        rows.append(
                            {
                                "datetime": pd.to_datetime(dt_str).tz_localize(None),
                                "outdoor_pm25": float(val),
                            }
                        )
                if len(rows) >= min_required:
                    return pd.DataFrame(rows), {
                        "station_name": station_name,
                        "sensor_id": sensor_id,
                        "source": "OpenAQ v3",
                    }
    except requests.RequestException:
        pass

    # Fallback: Open-Meteo Air Quality historical hourly PM2.5
    aq_resp = requests.get(
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        params={
            "latitude": lat,
            "longitude": lon,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "hourly": "pm2_5",
            "timezone": "UTC",
        },
        timeout=20,
    )
    aq_resp.raise_for_status()
    hourly = aq_resp.json().get("hourly", {})
    df_fb = pd.DataFrame(
        {
            "datetime": pd.to_datetime(hourly.get("time", [])),
            "outdoor_pm25": pd.to_numeric(hourly.get("pm2_5", []), errors="coerce"),
        }
    ).dropna()

    if len(df_fb) < 4:
        raise ValueError(
            "Nem érhető el historikus PM2.5 adat erre az időszakra (Open-Meteo AQ kb. 2022. augusztustól tartalmaz adatokat)."
        )

    return df_fb, {
        "station_name": "Open-Meteo Air Quality Archive (OpenAQ Fallback)",
        "sensor_id": 0,
        "source": "Open-Meteo Air Quality",
    }


def _call_mass_balance_model(
    df: pd.DataFrame,
    initial_ratio: float = 0.55,
    k_base: float = 0.1,
    c_w: float = 0.05,
    c_h: float = 0.001,
    alpha_source: float = 0.0,
    beta_purifier: float = 0.0,
) -> np.ndarray:
    """Invoke the calibrated simulate_advanced_indoor_aq function regardless of exact parameter naming."""
    pm25_out = df["outdoor_pm25"].to_numpy(dtype=float)
    wind = df["wind_speed_ms"].to_numpy(dtype=float)
    rh = df["relative_humidity_pct"].to_numpy(dtype=float)
    init_indoor = float(pm25_out[0] * initial_ratio)

    sig = inspect.signature(simulate_advanced_indoor_aq)
    kwargs: Dict[str, Any] = {}

    df_aliases = df.copy()
    temp = df["temperature_c"].to_numpy(dtype=float)

    df_aliases["pm25"] = pm25_out
    df_aliases["pm2_5"] = pm25_out
    df_aliases["pm25_out"] = pm25_out
    df_aliases["outdoor_pm25"] = pm25_out

    df_aliases["wind"] = wind
    df_aliases["wind_speed"] = wind
    df_aliases["wind_speed_ms"] = wind
    df_aliases["wind_speed_10m"] = wind

    df_aliases["rh"] = rh
    df_aliases["humidity"] = rh
    df_aliases["relative_humidity"] = rh
    df_aliases["relative_humidity_pct"] = rh
    df_aliases["relative_humidity_2m"] = rh

    df_aliases["temp"] = temp
    df_aliases["temperature"] = temp
    df_aliases["temperature_c"] = temp
    df_aliases["temperature_2m"] = temp

    for name in sig.parameters:
        lname = name.lower()
        if lname in ("df", "data", "dataframe"):
            kwargs[name] = df_aliases
        elif "outdoor" in lname or lname in ("pm25_out", "c_out", "pm25"):
            kwargs[name] = pm25_out
        elif "wind" in lname:
            kwargs[name] = wind
        elif "humid" in lname or lname in ("rh", "rel_humidity"):
            kwargs[name] = rh
        elif lname == "k_base":
            kwargs[name] = k_base
        elif lname == "c_w":
            kwargs[name] = c_w
        elif lname == "c_h":
            kwargs[name] = c_h
        elif "alpha" in lname:
            kwargs[name] = alpha_source
        elif "beta" in lname:
            kwargs[name] = beta_purifier
        elif "initial" in lname or lname in ("c_in_0", "init_indoor"):
            kwargs[name] = init_indoor

    result = simulate_advanced_indoor_aq(**kwargs)

    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, pd.DataFrame):
        for col in ("indoor_pm25", "indoor_pm25_physics", "pm25_in", "simulated_indoor_pm25"):
            if col in result.columns:
                return result[col].to_numpy(dtype=float)
        return result.iloc[:, -1].to_numpy(dtype=float)
    return np.asarray(result, dtype=float)


def _compute_peak_lag_hours(outdoor: np.ndarray, indoor: np.ndarray, max_lag: int = 12) -> int:
    """
    Estimate infiltration lag time (hours) between outdoor and indoor PM2.5
    using lagged Pearson cross-correlation over [0..max_lag] hours.
    """
    s_out = pd.Series(outdoor)
    s_in = pd.Series(indoor)
    best_lag = 0
    best_corr = -2.0
    upper = min(max_lag, max(0, len(outdoor) // 4))

    for lag in range(0, upper + 1):
        shifted = s_in.shift(-lag)
        corr = s_out.corr(shifted)
        if pd.notna(corr) and corr > best_corr:
            best_corr = float(corr)
            best_lag = lag
    return best_lag


def run_seasonal_impact_analysis(
    lat: float,
    lon: float,
    timezone_str: str,
    start_date: date,
    end_date: date,
    initial_ratio: float = 0.55,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Stateless historical seasonal analysis (not persisted to DB)."""
    df_weather = _fetch_historical_weather(lat, lon, start_date, end_date)
    df_pm25, station_meta = _fetch_historical_pm25(lat, lon, start_date, end_date, api_key=api_key)

    df = pd.merge(df_weather, df_pm25, on="datetime", how="inner").sort_values("datetime")
    df = df.drop_duplicates(subset=["datetime"]).reset_index(drop=True)

    if len(df) < 4:
        raise ValueError("Nincs elegendő közös órás időjárási és PM2.5 adat a kiválasztott két dátum között.")

    indoor_pred = _call_mass_balance_model(df, initial_ratio=initial_ratio)
    indoor_pred = np.clip(indoor_pred, 0.0, None)
    df["indoor_pm25"] = indoor_pred

    # Időbélyeg átkonvertálása a helyszín helyi időzónájára
    dt_utc = pd.to_datetime(df["datetime"]).dt.tz_localize("UTC")
    try:
        dt_local = dt_utc.dt.tz_convert(timezone_str)
    except Exception:
        dt_local = dt_utc

    out_arr = df["outdoor_pm25"].to_numpy(dtype=float)
    in_arr = df["indoor_pm25"].to_numpy(dtype=float)

    avg_out = float(np.mean(out_arr))
    avg_in = float(np.mean(in_arr))
    avg_io_ratio = round(avg_in / avg_out, 3) if avg_out > 0.01 else 0.0
    peak_lag_hours = _compute_peak_lag_hours(out_arr, in_arr, max_lag=12)

    series = []
    for idx, row in df.iterrows():
        o_val = float(row["outdoor_pm25"])
        i_val = float(row["indoor_pm25"])
        series.append(
            {
                "timestamp": dt_local.iloc[idx].strftime("%Y-%m-%d %H:%M"),
                "outdoor_pm25": round(o_val, 2),
                "indoor_pm25": round(i_val, 2),
                "io_ratio": round(i_val / o_val, 3) if o_val > 0.01 else 0.0,
                "temperature_c": round(float(row["temperature_c"]), 1),
                "relative_humidity_pct": round(float(row["relative_humidity_pct"]), 1),
                "wind_speed_ms": round(float(row["wind_speed_ms"]), 2),
            }
        )

    return {
        "station": station_meta,
        "date_range": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "record_count": len(series),
        },
        "summary": {
            "avg_outdoor_pm25": round(avg_out, 2),
            "avg_indoor_pm25": round(avg_in, 2),
            "max_outdoor_pm25": round(float(np.max(out_arr)), 2),
            "max_indoor_pm25": round(float(np.max(in_arr)), 2),
            "avg_io_ratio": avg_io_ratio,
            "peak_lag_hours": peak_lag_hours,
            "avg_temperature_c": round(float(df["temperature_c"].mean()), 1),
            "avg_humidity_pct": round(float(df["relative_humidity_pct"].mean()), 1),
            "avg_wind_speed_ms": round(float(df["wind_speed_ms"].mean()), 2),
        },
        "series": series,
    }