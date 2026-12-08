import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score

from .features import OUTDOOR_FEATURES, make_a1_features, make_a3_features, make_outdoor_lag_table
from .physics import DEFAULT_CALIBRATED_PARAMS, calculate_rmse, simulate_advanced_indoor_aq

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def load_historical_dataset(weslaco_csv: Path, wind_csv: Path) -> pd.DataFrame:
    """Load, merge, and clean the historical June 2024 Weslaco + TCEQ datasets."""
    df_w = pd.read_csv(weslaco_csv, low_memory=False)
    df_wind = pd.read_csv(wind_csv, low_memory=False)

    indoor_1h = df_w.iloc[1:, 18:23].dropna(how="all").copy()
    indoor_1h.columns = ["datetime", "T_in", "rh_in", "raw_pm25_in", "pm25_in"]

    outdoor_1h = df_w.iloc[1:, 26:31].dropna(how="all").copy()
    outdoor_1h.columns = ["datetime", "T_out", "rh", "raw_pm25_out", "pm25"]

    wind_1h = df_wind.iloc[1:, 5:8].dropna(how="all").copy()
    wind_1h.columns = ["datetime", "wind_dir", "wind"]

    for d in (indoor_1h, outdoor_1h, wind_1h):
        d["datetime"] = pd.to_datetime(d["datetime"].astype(str).str.strip())
        for col in d.columns:
            if col != "datetime":
                d[col] = pd.to_numeric(d[col], errors="coerce")

    df = (
        outdoor_1h[["datetime", "rh", "pm25"]]
        .merge(indoor_1h[["datetime", "rh_in", "pm25_in"]], on="datetime", how="inner")
        .merge(wind_1h[["datetime", "wind"]], on="datetime", how="inner")
    )

    df = df.dropna().drop_duplicates(subset=["datetime"], keep="first")
    df = df[(df["pm25"] >= 0) & (df["pm25_in"] >= 0) & (df["wind"] >= 0) & (df["rh"] >= 0)]
    return df.sort_values("datetime").reset_index(drop=True)


def train_and_save_models(weslaco_csv: Path, wind_csv: Path, output_dir: Path = ARTIFACTS_DIR) -> dict:
    """Train A1, A2, and A3 models chronologically and persist artifacts for FastAPI."""
    output_dir.mkdir(parents=True, exist_ok=True)
    df = load_historical_dataset(weslaco_csv, wind_csv)

    # Strict chronological split (2 weeks train, 4 days held-out test)
    df_train = df.iloc[:336].copy().reset_index(drop=True)
    df_test = df.iloc[336:432].copy().reset_index(drop=True)
    y_test = df_test["pm25_in"].values

    # --- Physics-Only Baseline ---
    k_base = DEFAULT_CALIBRATED_PARAMS["k_base"]
    c_w = DEFAULT_CALIBRATED_PARAMS["c_w"]
    c_h = DEFAULT_CALIBRATED_PARAMS["c_h"]

    phys_train = np.array(simulate_advanced_indoor_aq(df_train, k_base=k_base, c_w=c_w, c_h=c_h))
    phys_test = np.array(simulate_advanced_indoor_aq(df_test, k_base=k_base, c_w=c_w, c_h=c_h))

    # --- Model A1: Direct Outdoor-Indoor AI ---
    X_train_a1 = make_a1_features(df_train)
    X_test_a1 = make_a1_features(df_test)
    model_a1 = RandomForestRegressor(
        n_estimators=100, min_samples_leaf=3, criterion="absolute_error", random_state=42
    )
    model_a1.fit(X_train_a1, df_train["pm25_in"].values)
    pred_a1_test = model_a1.predict(X_test_a1)

    # --- Model A2: 1-Hour Outdoor PM2.5 Forecast ---
    train_lag = make_outdoor_lag_table(df_train)
    test_lag = make_outdoor_lag_table(df_test)
    model_a2 = RandomForestRegressor(
        n_estimators=100, min_samples_leaf=3, criterion="absolute_error", random_state=42
    )
    model_a2.fit(train_lag[OUTDOOR_FEATURES], train_lag["pm25"].values)
    pred_a2_test = model_a2.predict(test_lag[OUTDOOR_FEATURES])

    # --- Model A3: Hybrid Physics-AI Residual ---
    residuals_train = df_train["pm25_in"].values - phys_train
    X_train_a3 = make_a3_features(df_train, phys_train)
    X_test_a3 = make_a3_features(df_test, phys_test)
    model_a3 = RandomForestRegressor(
        n_estimators=100, max_depth=4, min_samples_leaf=3, criterion="absolute_error", random_state=42
    )
    model_a3.fit(X_train_a3, residuals_train)
    pred_a3_test = np.maximum(0.0, phys_test + model_a3.predict(X_test_a3))

    # Save trained models
    joblib.dump(model_a1, output_dir / "model_A1.joblib")
    joblib.dump(model_a2, output_dir / "model_A2.joblib")
    joblib.dump(model_a3, output_dir / "model_A3.joblib")

    # Save held-out test metrics for Researcher analytics dashboard
    metrics = {
        "calibrated_params": DEFAULT_CALIBRATED_PARAMS,
        "models": {
            "physics_only": {
                "rmse": round(calculate_rmse(y_test, phys_test), 4),
                "mae": round(float(mean_absolute_error(y_test, phys_test)), 4),
                "r2": round(float(r2_score(y_test, phys_test)), 4),
            },
            "direct_ai_a1": {
                "rmse": round(calculate_rmse(y_test, pred_a1_test), 4),
                "mae": round(float(mean_absolute_error(y_test, pred_a1_test)), 4),
                "r2": round(float(r2_score(y_test, pred_a1_test)), 4),
                "feature_importances": {
                    col: round(float(imp), 4)
                    for col, imp in zip(X_train_a1.columns, model_a1.feature_importances_)
                },
            },
            "outdoor_forecast_a2": {
                "rmse": round(calculate_rmse(test_lag["pm25"].values, pred_a2_test), 4),
                "mae": round(float(mean_absolute_error(test_lag["pm25"].values, pred_a2_test)), 4),
                "r2": round(float(r2_score(test_lag["pm25"].values, pred_a2_test)), 4),
            },
            "hybrid_a3": {
                "rmse": round(calculate_rmse(y_test, pred_a3_test), 4),
                "mae": round(float(mean_absolute_error(y_test, pred_a3_test)), 4),
                "r2": round(float(r2_score(y_test, pred_a3_test)), 4),
                "feature_importances": {
                    col: round(float(imp), 4)
                    for col, imp in zip(X_train_a3.columns, model_a3.feature_importances_)
                },
            },
        },
    }

    with open(output_dir / "evaluation_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    return metrics


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[3]
    data_dir = project_root / "data"
    result = train_and_save_models(
        weslaco_csv=data_dir / "Home1_Weslaco_Indoor_Outdoor_updated.csv",
        wind_csv=data_dir / "TCEQ_CAMSdata_WindRose.csv",
    )
    print("Training complete! Saved artifacts to:", ARTIFACTS_DIR)
    print(json.dumps(result["models"], indent=2))