from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

# Week 5 calibrated parameters (Weslaco Home-1)
DEFAULT_CALIBRATED_PARAMS: Dict[str, float] = {
    "k_base": 0.0010,
    "c_w": 0.05,
    "c_h": 0.00125,
    "alpha_source": 0.0,
    "beta_purifier": 0.0,
}

# Predefined What-If scenarios from system specification (UC2)
WHAT_IF_SCENARIOS: Dict[str, Dict[str, object]] = {
    "baseline": {
        "name": "Normal Conditions (Calibrated Baseline)",
        "k_base": 0.0010,
        "c_w": 0.05,
        "c_h": 0.00125,
        "alpha_source": 0.0,
        "beta_purifier": 0.0,
    },
    "scenario_a": {
        "name": "Scenario A: Drafty House",
        "k_base": 0.30,
        "c_w": 0.10,
        "c_h": 0.001,
        "alpha_source": 0.0,
        "beta_purifier": 0.0,
    },
    "scenario_b": {
        "name": "Scenario B: Humidifier ON",
        "k_base": 0.10,
        "c_w": 0.05,
        "c_h": 0.005,
        "alpha_source": 0.0,
        "beta_purifier": 0.0,
    },
    "scenario_c": {
        "name": "Scenario C: Cooking Event",
        "k_base": 0.10,
        "c_w": 0.05,
        "c_h": 0.001,
        "alpha_source": 12.0,
        "beta_purifier": 0.0,
    },
    "scenario_d": {
        "name": "Scenario D: Cooking + Purifier",
        "k_base": 0.10,
        "c_w": 0.05,
        "c_h": 0.001,
        "alpha_source": 12.0,
        "beta_purifier": 15.0,
    },
    "scenario_e": {
        "name": "Scenario E: Stormy Draft + Purifier",
        "k_base": 0.50,
        "c_w": 0.20,
        "c_h": 0.001,
        "alpha_source": 12.0,
        "beta_purifier": 15.0,
    },
}


def calculate_rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute Root Mean Squared Error (RMSE)."""
    return float(np.sqrt(np.mean((np.asarray(y_true) - np.asarray(y_pred)) ** 2)))


def simulate_advanced_indoor_aq(
    data: pd.DataFrame,
    k_base: float = DEFAULT_CALIBRATED_PARAMS["k_base"],
    c_w: float = DEFAULT_CALIBRATED_PARAMS["c_w"],
    c_h: float = DEFAULT_CALIBRATED_PARAMS["c_h"],
    alpha_source: float = 0.0,
    beta_purifier: float = 0.0,
    initial_pm25_in: Optional[float] = None,
) -> List[float]:
    """
    Open-loop indoor PM2.5 mass-balance simulation (delta_t = 1 hour).
    Uses initial_pm25_in if provided; otherwise falls back to data['pm25_in'].iloc[0].
    """
    delta_t = 1.0
    if initial_pm25_in is not None:
        c0 = float(initial_pm25_in)
    elif "pm25_in" in data.columns:
        c0 = float(data["pm25_in"].iloc[0])
    else:
        c0 = float(data["pm25"].iloc[0]) * 0.55

    pm_in_list = [c0]

    for i in range(len(data)):
        pm_in_prev = pm_in_list[-1]
        pm_out = float(data["pm25"].iloc[i])
        v = float(data["wind"].iloc[i])
        h = float(data["rh"].iloc[i])

        k_v = k_base + c_w * v
        gamma_h = c_h * h

        change = delta_t * (
            k_v * (pm_out - pm_in_prev)
            - gamma_h * pm_in_prev
            + alpha_source
            - beta_purifier
        )
        pm_in_new = max(0.0, pm_in_prev + change)
        pm_in_list.append(pm_in_new)

    return pm_in_list[:-1]


def simulate_synchronized_aq(
    data: pd.DataFrame,
    K: float = 0.5,
    k_base: float = DEFAULT_CALIBRATED_PARAMS["k_base"],
    c_w: float = DEFAULT_CALIBRATED_PARAMS["c_w"],
    c_h: float = DEFAULT_CALIBRATED_PARAMS["c_h"],
    alpha_source: float = 0.0,
    beta_purifier: float = 0.0,
) -> Tuple[List[float], List[float], List[float]]:
    """
    Closed-loop chronological replay Digital Twin (Observe -> Synchronize -> Predict -> Validate).
    Requires measured 'pm25_in' column in data.
    """
    delta_t = 1.0
    c_sim = float(data["pm25_in"].iloc[0])

    synchronized_values: List[float] = []
    predictions: List[float] = []
    validation_errors: List[float] = []

    for i in range(len(data)):
        c_obs = float(data["pm25_in"].iloc[i])
        pm_out = float(data["pm25"].iloc[i])
        v = float(data["wind"].iloc[i])
        h = float(data["rh"].iloc[i])

        c_updated = c_sim + K * (c_obs - c_sim)
        synchronized_values.append(c_updated)

        k_v = k_base + c_w * v
        gamma_h = c_h * h
        change = delta_t * (
            k_v * (pm_out - c_updated)
            - gamma_h * c_updated
            + alpha_source
            - beta_purifier
        )
        c_sim = max(0.0, c_updated + change)

        predictions.append(c_sim)
        validation_errors.append(abs(c_obs - c_sim))

    return synchronized_values, predictions, validation_errors