import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.ml.features import build_feature_frame, risk_label_from_future, get_feature_columns
from app.ml.correlation_engine import compute_correlations
from app.ml.recommendation_engine import RecommendationEngine

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EPISODES_CSV = os.path.join(ROOT_DIR, "data", "raw", "episodes.csv")


@pytest.fixture(scope="module")
def raw_df():
    if not os.path.exists(EPISODES_CSV):
        pytest.skip("episodes.csv not generated - run data/simulator/generate_episodes.py first")
    return pd.read_csv(EPISODES_CSV)


def test_feature_engineering_shapes(raw_df):
    feat_df = build_feature_frame(raw_df)
    assert len(feat_df) == len(raw_df)
    assert "deviation_pct_live" in feat_df.columns
    assert any(c.endswith("_roc_10s") for c in feat_df.columns)
    assert any(c.endswith("_lag_15s") for c in feat_df.columns)


def test_risk_labels_are_valid(raw_df):
    feat_df = build_feature_frame(raw_df)
    labels = risk_label_from_future(feat_df)
    assert set(labels.unique()).issubset({"GREEN", "YELLOW", "RED"})


def test_feature_columns_exclude_targets(raw_df):
    feat_df = build_feature_frame(raw_df)
    cols = get_feature_columns(feat_df)
    assert "basis_weight" not in cols
    assert "target_basis_weight" not in cols
    assert "episode_id" not in cols


def test_correlation_engine_returns_expected_vars(raw_df):
    grade_from = raw_df["grade_from"].iloc[0]
    grade_to = raw_df["grade_to"].iloc[0]
    result = compute_correlations(raw_df, (grade_from, grade_to))
    assert "steam_pressure" in result
    assert -1.0 <= result["steam_pressure"]["correlation"] <= 1.0


def test_recommendation_engine_produces_bounded_action(raw_df):
    engine = RecommendationEngine(raw_df)
    grade_from = raw_df["grade_from"].iloc[0]
    grade_to = raw_df["grade_to"].iloc[0]
    current_state = {
        "grade_from": grade_from,
        "grade_to": grade_to,
        "stock_flow": 100.0,
        "filler_flow": 50.0,
        "steam_pressure": 45.0,
        "machine_speed": 300.0,
        "moisture": 6.5,
        "ash": 12.0,
        "caliper": 120.0,
        "deviation_pct": 2.0,
    }
    rec = engine.recommend(current_state, top_drivers=[("steam_pressure_roc_10s", 0.4)], correlations={})
    assert rec["target_variable"] in {
        "steam_pressure", "filler_flow", "stock_flow", "machine_speed",
    }
    assert "recipe_limit" in rec["bounded_by"]
