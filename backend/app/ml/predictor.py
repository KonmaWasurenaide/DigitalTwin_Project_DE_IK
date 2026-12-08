import json
from pathlib import Path
from typing import Any, Dict, Optional
import joblib
import numpy as np
import pandas as pd

from .features import OUTDOOR_FEATURES, make_a1_features, make_a3_features, make_outdoor_lag_table
from .physics import DEFAULT_CALIBRATED_PARAMS, simulate_advanced_indoor_aq

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


class DigitalTwinPredictor:
    """Inference engine wrapping Week 5 calibrated physics and Week 7 A1/A2/A3 AI models."""

    def __init__(self, artifacts_dir: Path = ARTIFACTS_DIR):
        self.artifacts_dir = artifacts_dir
        self.model_a1 = None
        self.model_a2 = None
        self.model_a3 = None
        self.metrics: Dict[str, Any] = {}

    def load(self) -> None:
        """Load persisted joblib models and evaluation metrics into memory."""
        self.model_a1 = joblib.load(self.artifacts_dir / "model_A1.joblib")
        self.model_a2 = joblib.load(self.artifacts_dir / "model_A2.joblib")
        self.model_a3 = joblib.load(self.artifacts_dir / "model_A3.joblib")

        metrics_path = self.artifacts_dir / "evaluation_metrics.json"
        if metrics_path.exists():
            with open(metrics_path, "r", encoding="utf-8") as f:
                self.metrics = json.load(f)

    def _ensure_loaded(self) -> None:
        if self.model_a1 is None or self.model_a2 is None or self.model_a3 is None:
            self.load()

    def predict_live(self, df_current: pd.DataFrame, initial_ratio: float = 0.55) -> Dict[str, Any]:
        """
        Run UC1 pipeline on harmonized live outdoor data:
        - Measured outdoor -> Physics-Only, Direct AI (A1), Hybrid (A3)
        - Lagged outdoor -> 1h Outdoor Forecast (A2) -> Hybrid (A3)
        """
        self._ensure_loaded()
        k_base = DEFAULT_CALIBRATED_PARAMS["k_base"]
        c_w = DEFAULT_CALIBRATED_PARAMS["c_w"]
        c_h = DEFAULT_CALIBRATED_PARAMS["c_h"]

        c0 = float(df_current["pm25"].iloc[0]) * initial_ratio

        # 1. Measured outdoor inputs -> indoor estimates
        curr_phys = np.array(
            simulate_advanced_indoor_aq(df_current, k_base=k_base, c_w=c_w, c_h=c_h, initial_pm25_in=c0)
        )
        curr_a1 = np.maximum(0.0, self.model_a1.predict(make_a1_features(df_current)))
        curr_a3 = np.maximum(0.0, curr_phys + self.model_a3.predict(make_a3_features(df_current, curr_phys)))

        # 2. Forecast-driven pipeline (A2 -> A3)
        lag_df = make_outdoor_lag_table(df_current)
        out_forecast = np.maximum(0.0, self.model_a2.predict(lag_df[OUTDOOR_FEATURES]))

        df_fc = lag_df[["datetime", "rh", "wind"]].copy()
        df_fc["pm25"] = out_forecast
        c0_fc = float(out_forecast[0]) * initial_ratio

        fc_phys = np.array(
            simulate_advanced_indoor_aq(df_fc, k_base=k_base, c_w=c_w, c_h=c_h, initial_pm25_in=c0_fc)
        )
        fc_hybrid = np.maximum(0.0, fc_phys + self.model_a3.predict(make_a3_features(df_fc, fc_phys)))

        # Map forecast values back by timestamp for clean frontend Recharts serialization
        fc_lookup = {
            ts.isoformat(): (round(float(of), 2), round(float(fh), 2))
            for ts, of, fh in zip(df_fc["datetime"], out_forecast, fc_hybrid)
        }

        series = []
        for i, row in df_current.iterrows():
            ts_iso = row["datetime"].isoformat()
            fc_out_val, fc_hyb_val = fc_lookup.get(ts_iso, (None, None))
            series.append({
                "timestamp": ts_iso,
                "outdoor_pm25": round(float(row["pm25"]), 2),
                "forecast_outdoor_pm25": fc_out_val,
                "rh": round(float(row["rh"]), 2),
                "wind": round(float(row["wind"]), 2),
                "physics_indoor_pm25": round(float(curr_phys[i]), 2),
                "ai_a1_indoor_pm25": round(float(curr_a1[i]), 2),
                "hybrid_a3_indoor_pm25": round(float(curr_a3[i]), 2),
                "forecast_hybrid_indoor_pm25": fc_hyb_val,
            })

        return {
            "is_validated": False,
            "disclaimer": "Current indoor PM2.5 values are model-based estimates, not observed sensor measurements.",
            "assumptions": {
                "initial_indoor_pm25": round(c0, 2),
                "initial_ratio": initial_ratio,
                "k_base": k_base,
                "c_w": c_w,
                "c_h": c_h,
                "alpha_source": 0.0,
                "beta_purifier": 0.0,
            },
            "latest": series[-1] if series else None,
            "series": series,
        }

    def run_what_if(
        self,
        df_current: pd.DataFrame,
        k_base: float = DEFAULT_CALIBRATED_PARAMS["k_base"],
        c_w: float = DEFAULT_CALIBRATED_PARAMS["c_w"],
        c_h: float = DEFAULT_CALIBRATED_PARAMS["c_h"],
        alpha_source: float = 0.0,
        beta_purifier: float = 0.0,
        initial_ratio: float = 0.55,
    ) -> Dict[str, Any]:
        """Run UC2 What-If comparison: calibrated baseline vs. custom/preset intervention."""
        c0 = float(df_current["pm25"].iloc[0]) * initial_ratio

        baseline = simulate_advanced_indoor_aq(
            df_current,
            k_base=DEFAULT_CALIBRATED_PARAMS["k_base"],
            c_w=DEFAULT_CALIBRATED_PARAMS["c_w"],
            c_h=DEFAULT_CALIBRATED_PARAMS["c_h"],
            alpha_source=0.0,
            beta_purifier=0.0,
            initial_pm25_in=c0,
        )
        scenario = simulate_advanced_indoor_aq(
            df_current,
            k_base=k_base,
            c_w=c_w,
            c_h=c_h,
            alpha_source=alpha_source,
            beta_purifier=beta_purifier,
            initial_pm25_in=c0,
        )

        series = [
            {
                "timestamp": row["datetime"].isoformat(),
                "outdoor_pm25": round(float(row["pm25"]), 2),
                "baseline_indoor_pm25": round(float(baseline[i]), 2),
                "scenario_indoor_pm25": round(float(scenario[i]), 2),
            }
            for i, row in df_current.iterrows()
        ]

        return {
            "is_validated": False,
            "parameters": {
                "k_base": k_base,
                "c_w": c_w,
                "c_h": c_h,
                "alpha_source": alpha_source,
                "beta_purifier": beta_purifier,
                "initial_indoor_pm25": round(c0, 2),
            },
            "summary": {
                "baseline_mean": round(float(np.mean(baseline)), 2),
                "scenario_mean": round(float(np.mean(scenario)), 2),
                "baseline_peak": round(float(np.max(baseline)), 2),
                "scenario_peak": round(float(np.max(scenario)), 2),
            },
            "series": series,
        }


# Singleton instance to be imported and loaded at FastAPI startup
predictor = DigitalTwinPredictor()