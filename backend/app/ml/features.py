"""
Feature engineering for GradeGuard AI.

Turns raw historian tag streams (per episode, per second) into
model-ready features: deviation-from-trajectory, rate-of-change,
lagged variables, and rolling statistics.
"""
import numpy as np
import pandas as pd

PROCESS_VARS = [
    "stock_flow",
    "filler_flow",
    "steam_pressure",
    "machine_speed",
    "moisture",
    "ash",
    "caliper",
]

ROC_WINDOWS = [10, 30, 60]
LAG_WINDOWS = [15, 30, 60, 120]
ROLL_WINDOWS = [30, 60]


def add_deviation_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["deviation_pct_live"] = (
        (df["basis_weight"] - df["target_basis_weight"]).abs()
        / df["target_basis_weight"]
        * 100.0
    )
    return df


def add_rate_of_change(df: pd.DataFrame, group_col="episode_id") -> pd.DataFrame:
    df = df.copy()
    for var in PROCESS_VARS + ["basis_weight"]:
        for w in ROC_WINDOWS:
            df[f"{var}_roc_{w}s"] = (
                df.groupby(group_col)[var].diff(w).fillna(0.0) / w
            )
    return df


def add_lag_features(df: pd.DataFrame, group_col="episode_id") -> pd.DataFrame:
    df = df.copy()
    for var in PROCESS_VARS:
        for lag in LAG_WINDOWS:
            df[f"{var}_lag_{lag}s"] = df.groupby(group_col)[var].shift(lag)
            df[f"{var}_lag_{lag}s"] = df[f"{var}_lag_{lag}s"].fillna(
                df.groupby(group_col)[var].transform("first")
            )
    return df


def add_rolling_stats(df: pd.DataFrame, group_col="episode_id") -> pd.DataFrame:
    df = df.copy()
    for var in PROCESS_VARS:
        for w in ROLL_WINDOWS:
            grouped = df.groupby(group_col)[var]
            df[f"{var}_rollmean_{w}s"] = grouped.transform(
                lambda s: s.rolling(w, min_periods=1).mean()
            )
            df[f"{var}_rollstd_{w}s"] = grouped.transform(
                lambda s: s.rolling(w, min_periods=1).std().fillna(0.0)
            )
    return df


def build_feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Full feature engineering pipeline applied to a raw episodes dataframe."""
    df = add_deviation_features(df)
    df = add_rate_of_change(df)
    df = add_lag_features(df)
    df = add_rolling_stats(df)
    return df


def risk_label_from_future(df: pd.DataFrame, horizon=60, threshold=2.5, group_col="episode_id") -> pd.Series:
    """
    Label each tick GREEN / YELLOW / RED based on whether basis-weight
    deviation exceeds `threshold`% at any point within the next `horizon`
    seconds of that episode.
    """
    def _label_group(g):
        dev = g["deviation_pct_live"].to_numpy()
        n = len(dev)
        labels = np.full(n, "GREEN", dtype=object)
        for i in range(n):
            window = dev[i:min(n, i + horizon)]
            future_max = window.max() if len(window) else dev[i]
            if future_max >= threshold:
                labels[i] = "RED"
            elif future_max >= threshold * 0.65:
                labels[i] = "YELLOW"
        return pd.Series(labels, index=g.index)

    return df.groupby(group_col, group_keys=False).apply(_label_group)


def get_feature_columns(df: pd.DataFrame):
    exclude = {
        "episode_id", "grade_from", "grade_to", "t", "in_spec",
        "max_deviation_pct", "stabilization_time_s", "risk_label",
        "basis_weight", "target_basis_weight",
    }
    return [c for c in df.columns if c not in exclude and df[c].dtype != object]
