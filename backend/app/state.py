"""
GradeGuard AI - shared application state.

Loads the trained risk model, mined correlations, and raw episode data
once at startup, and exposes helper functions used by the API routers
and the WebSocket live-stream endpoint.
"""
import json
import os
import subprocess
import sys

import pandas as pd

from app.ml.risk_model import RiskModel, default_model_path
from app.ml.correlation_engine import mine_all_grade_pairs, default_output_path
from app.ml.recommendation_engine import RecommendationEngine
from app.ml.explain import Explainer
from app.ml.features import build_feature_frame, get_feature_columns

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(ROOT_DIR, "data", "raw")
EPISODES_CSV = os.path.join(DATA_DIR, "episodes.csv")
MODELS_DIR = os.path.join(ROOT_DIR, "models")


class AppState:
    def __init__(self):
        self.raw_df: pd.DataFrame | None = None
        self.risk_model: RiskModel | None = None
        self.correlations: dict = {}
        self.recommendation_engine: RecommendationEngine | None = None
        self.explainer: Explainer | None = None
        self.feature_columns = None
        self.ready = False

    def bootstrap(self):
        self._ensure_data()
        self.raw_df = pd.read_csv(EPISODES_CSV)

        self._ensure_model()
        self.risk_model = RiskModel(default_model_path())
        self.risk_model.load()
        self.feature_columns = self.risk_model.feature_columns

        self._ensure_correlations()
        with open(default_output_path()) as f:
            self.correlations = json.load(f)

        self.recommendation_engine = RecommendationEngine(self.raw_df)
        self.explainer = Explainer(self.risk_model.model)
        self.ready = True

    def _ensure_data(self):
        if not os.path.exists(EPISODES_CSV):
            os.makedirs(DATA_DIR, exist_ok=True)
            script = os.path.join(ROOT_DIR, "data", "simulator", "generate_episodes.py")
            subprocess.run(
                [sys.executable, script, "--episodes", "150", "--out", DATA_DIR],
                check=True,
            )

    def _ensure_model(self):
        model_path = default_model_path()
        if not os.path.exists(model_path):
            raw_df = pd.read_csv(EPISODES_CSV)
            rm = RiskModel(model_path)
            rm.train(raw_df)
            rm.save()

    def _ensure_correlations(self):
        out_path = default_output_path()
        if not os.path.exists(out_path):
            raw_df = pd.read_csv(EPISODES_CSV)
            correlations = mine_all_grade_pairs(raw_df)
            os.makedirs(MODELS_DIR, exist_ok=True)
            with open(out_path, "w") as f:
                json.dump(correlations, f, indent=2)

    def get_episode_ids(self):
        return sorted(self.raw_df["episode_id"].unique().tolist())

    def get_episode_frame(self, episode_id: str) -> pd.DataFrame:
        return self.raw_df[self.raw_df["episode_id"] == episode_id].reset_index(drop=True)

    def get_correlations_for(self, grade_from: str, grade_to: str) -> dict:
        key = f"{grade_from}->{grade_to}"
        return self.correlations.get(key, self.correlations.get("__overall__", {}))

    def historical_cases(self, grade_from: str, grade_to: str):
        df = self.raw_df[
            (self.raw_df["grade_from"] == grade_from) & (self.raw_df["grade_to"] == grade_to)
        ]
        cases = []
        for episode_id, g in df.groupby("episode_id"):
            cases.append({
                "episode_id": episode_id,
                "in_spec": bool(g["in_spec"].iloc[0]),
                "max_deviation_pct": round(float(g["max_deviation_pct"].iloc[0]), 2),
                "stabilization_time_s": int(g["stabilization_time_s"].iloc[0]),
            })
        return sorted(cases, key=lambda c: c["episode_id"])

    def build_features_for_tick(self, episode_df: pd.DataFrame, up_to_t: int) -> dict:
        """Build the feature row for a single tick using data available up to
        and including `up_to_t` (mimics a live, streaming feature computation)."""
        window = episode_df[episode_df["t"] <= up_to_t].copy()
        feat_df = build_feature_frame(window)
        last_row = feat_df.iloc[-1]
        return last_row.to_dict()


state = AppState()
