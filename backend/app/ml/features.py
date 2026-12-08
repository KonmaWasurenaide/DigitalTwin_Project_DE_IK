import numpy as np
import pandas as pd

OUTDOOR_FEATURES = ["pm25_lag1", "pm25_lag2", "pm25_lag3", "rh", "wind", "hour"]


def make_a1_features(data: pd.DataFrame) -> pd.DataFrame:
    """Extract outdoor PM2.5, weather context, and cyclical hour features for A1."""
    hours = data["datetime"].dt.hour.values
    return pd.DataFrame({
        "pm25": data["pm25"].values,
        "rh": data["rh"].values,
        "wind": data["wind"].values,
        "hour_sin": np.sin(2 * np.pi * hours / 24.0),
        "hour_cos": np.cos(2 * np.pi * hours / 24.0),
    })


def make_outdoor_lag_table(data: pd.DataFrame) -> pd.DataFrame:
    """Create 1h, 2h, and 3h lagged outdoor PM2.5 features for A2 forecasting."""
    d = data.copy()
    d["hour"] = d["datetime"].dt.hour
    d["pm25_lag1"] = d["pm25"].shift(1)
    d["pm25_lag2"] = d["pm25"].shift(2)
    d["pm25_lag3"] = d["pm25"].shift(3)
    return d.dropna(subset=["pm25_lag1", "pm25_lag2", "pm25_lag3"]).reset_index(drop=True)


def make_a3_features(data: pd.DataFrame, c_physics: np.ndarray) -> pd.DataFrame:
    """Extract features for the A3 hybrid residual model."""
    hours = data["datetime"].dt.hour.values
    return pd.DataFrame({
        "pm25": data["pm25"].values,
        "rh": data["rh"].values,
        "wind": data["wind"].values,
        "hour_sin": np.sin(2 * np.pi * hours / 24.0),
        "hour_cos": np.cos(2 * np.pi * hours / 24.0),
        "c_physics": np.asarray(c_physics, dtype=float),
    })