from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests

from .features import make_a1_features, make_a3_features
from .physics import DEFAULT_CALIBRATED_PARAMS, simulate_advanced_indoor_aq
from .predictor import predictor


def _fetch_historical_weather(
    lat: float,
    lon: float,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Fetch hourly temperature, relative humidity, and wind speed from Open-Meteo Archive API."""
    today = datetime.utcnow().date()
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
            "rh": pd.to_numeric(hourly.get("relative_humidity_2m", []), errors="coerce"),
            "wind": pd.to_numeric(hourly.get("wind_speed_10m", []), errors="coerce"),
        }
    ).dropna()

    if len(df) < 4:
        raise ValueError(
            "Az Open-Meteo Archive API nem adott vissza elég órás időjárási adatot erre az időszakra."
        )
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
                                "pm25": float(val),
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
            "pm25": pd.to_numeric(hourly.get("pm2_5", []), errors="coerce"),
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


def _compute_peak_lag_hours(outdoor: np.ndarray, indoor: np.ndarray, max_lag: int = 12) -> int:
    """Estimate infiltration lag time (hours) via lagged Pearson cross-correlation."""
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
    """
    Stateless historical seasonal analysis (not persisted to DB).
    Runs calibrated Physics (Mass-Balance), Direct AI (A1), and Hybrid AI (A3) models.
    """
    df_weather = _fetch_historical_weather(lat, lon, start_date, end_date)
    df_pm25, station_meta = _fetch_historical_pm25(lat, lon, start_date, end_date, api_key=api_key)

    df = pd.merge(df_weather, df_pm25, on="datetime", how="inner").sort_values("datetime")
    df = df.drop_duplicates(subset=["datetime"]).reset_index(drop=True)

    if len(df) < 4:
        raise ValueError(
            "Nincs elegendő közös órás időjárási és PM2.5 adat a kiválasztott két dátum között."
        )

    # Időbélyeg átkonvertálása a helyszín helyi időzónájára (hogy az A1/A3 napszak feature-je pontos legyen)
    dt_utc = pd.to_datetime(df["datetime"]).dt.tz_localize("UTC")
    try:
        dt_local = dt_utc.dt.tz_convert(timezone_str)
    except Exception:
        dt_local = dt_utc

    df["datetime"] = dt_local.dt.tz_localize(None)

    # Betöltjük a betanított A1/A3 modelleket a meglévő predictor singletonból
    predictor._ensure_loaded()
    k_base = DEFAULT_CALIBRATED_PARAMS["k_base"]
    c_w = DEFAULT_CALIBRATED_PARAMS["c_w"]
    c_h = DEFAULT_CALIBRATED_PARAMS["c_h"]
    c0 = float(df["pm25"].iloc[0]) * initial_ratio

    # 1. Calibrated Mass-Balance (Physics-Only)
    phys_arr = np.maximum(
        0.0,
        np.asarray(
            simulate_advanced_indoor_aq(df, k_base=k_base, c_w=c_w, c_h=c_h, initial_pm25_in=c0),
            dtype=float,
        ),
    )

    # 2. Direct AI (Model A1)
    a1_arr = np.maximum(0.0, np.asarray(predictor.model_a1.predict(make_a1_features(df)), dtype=float))

    # 3. Hybrid Residual AI (Model A3 = Physics + RF Residual)
    a3_arr = np.maximum(
        0.0,
        phys_arr + np.asarray(predictor.model_a3.predict(make_a3_features(df, phys_arr)), dtype=float),
    )

    out_arr = df["pm25"].to_numpy(dtype=float)

    avg_out = float(np.mean(out_arr))
    avg_phys = float(np.mean(phys_arr))
    avg_a1 = float(np.mean(a1_arr))
    avg_a3 = float(np.mean(a3_arr))

    def _safe_ratio(indoor_mean: float) -> float:
        return round(indoor_mean / avg_out, 3) if avg_out > 0.01 else 0.0

    series = []
    for idx, row in df.iterrows():
        o_val = float(out_arr[idx])
        p_val = float(phys_arr[idx])
        a1_val = float(a1_arr[idx])
        a3_val = float(a3_arr[idx])
        series.append(
            {
                "timestamp": df["datetime"].iloc[idx].strftime("%Y-%m-%d %H:%M"),
                "outdoor_pm25": round(o_val, 2),
                "indoor_pm25": round(p_val, 2),  # visszafelé kompatibilis alias (Physics)
                "indoor_pm25_physics": round(p_val, 2),
                "indoor_pm25_a1": round(a1_val, 2),
                "indoor_pm25_a3": round(a3_val, 2),
                "io_ratio": round(p_val / o_val, 3) if o_val > 0.01 else 0.0,
                "io_ratio_a1": round(a1_val / o_val, 3) if o_val > 0.01 else 0.0,
                "io_ratio_a3": round(a3_val / o_val, 3) if o_val > 0.01 else 0.0,
                "temperature_c": round(float(row["temperature_c"]), 1),
                "relative_humidity_pct": round(float(row["rh"]), 1),
                "wind_speed_ms": round(float(row["wind"]), 2),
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
            "max_outdoor_pm25": round(float(np.max(out_arr)), 2),
            # Physics (Mass-Balance)
            "avg_indoor_pm25": round(avg_phys, 2),
            "max_indoor_pm25": round(float(np.max(phys_arr)), 2),
            "avg_io_ratio": _safe_ratio(avg_phys),
            "peak_lag_hours": _compute_peak_lag_hours(out_arr, phys_arr, max_lag=12),
            # Model A1 (Direct AI)
            "avg_indoor_pm25_a1": round(avg_a1, 2),
            "max_indoor_pm25_a1": round(float(np.max(a1_arr)), 2),
            "avg_io_ratio_a1": _safe_ratio(avg_a1),
            "peak_lag_hours_a1": _compute_peak_lag_hours(out_arr, a1_arr, max_lag=12),
            # Model A3 (Hybrid AI)
            "avg_indoor_pm25_a3": round(avg_a3, 2),
            "max_indoor_pm25_a3": round(float(np.max(a3_arr)), 2),
            "avg_io_ratio_a3": _safe_ratio(avg_a3),
            "peak_lag_hours_a3": _compute_peak_lag_hours(out_arr, a3_arr, max_lag=12),
            # Weather context
            "avg_temperature_c": round(float(df["temperature_c"].mean()), 1),
            "avg_humidity_pct": round(float(df["rh"].mean()), 1),
            "avg_wind_speed_ms": round(float(df["wind"].mean()), 2),
        },
        "series": series,
    }