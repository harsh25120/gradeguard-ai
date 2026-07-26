"""
GradeGuard AI - Correlation Mining Engine

Computes lagged cross-correlation between every process variable and the
Basis Weight deviation signal, across all historical episodes, for a range
of lags. Flags correlations above a significance threshold that are not
already represented in the existing control-loop configuration as "new".

Standalone usage (mining):
    python app/ml/correlation_engine.py --mine --data ../../data/raw --out ../../models
"""
import argparse
import json
import os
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

LAGS = list(range(0, 181, 15))  # 0..180s in 15s steps

# Correlations already represented by existing QCS MD control loops.
KNOWN_LOOPS = {
    "stock_flow",
    "machine_speed",
}

SIGNIFICANCE_THRESHOLD = 0.35


def _lagged_corr(x: np.ndarray, y: np.ndarray, lag: int) -> float:
    if lag == 0:
        a, b = x, y
    else:
        a, b = x[:-lag], y[lag:]
    if len(a) < 5 or np.std(a) == 0 or np.std(b) == 0:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def compute_correlations(raw_df: pd.DataFrame, grade_pair: tuple = None) -> dict:
    df = raw_df.copy()
    if grade_pair is not None:
        df = df[(df["grade_from"] == grade_pair[0]) & (df["grade_to"] == grade_pair[1])]
    if df.empty:
        return {}

    dev = df.groupby("episode_id")["deviation_pct"] if "deviation_pct" in df.columns else None

    results = {}
    for var in PROCESS_VARS:
        best_lag = 0
        best_corr = 0.0
        for lag in LAGS:
            corrs = []
            for _, g in df.groupby("episode_id"):
                c = _lagged_corr(g[var].to_numpy(), g["deviation_pct"].to_numpy(), lag)
                if not np.isnan(c):
                    corrs.append(c)
            if not corrs:
                continue
            mean_corr = float(np.mean(corrs))
            if abs(mean_corr) > abs(best_corr):
                best_corr = mean_corr
                best_lag = lag
        results[var] = {
            "correlation": round(best_corr, 3),
            "lag_seconds": best_lag,
            "episodes_analyzed": int(df["episode_id"].nunique()),
            "is_known_loop": var in KNOWN_LOOPS,
            "is_new_finding": (var not in KNOWN_LOOPS) and (abs(best_corr) >= SIGNIFICANCE_THRESHOLD),
        }
    return results


def mine_all_grade_pairs(raw_df: pd.DataFrame) -> dict:
    pairs = raw_df[["grade_from", "grade_to"]].drop_duplicates()
    out = {}
    for _, row in pairs.iterrows():
        key = f"{row['grade_from']}->{row['grade_to']}"
        out[key] = compute_correlations(raw_df, (row["grade_from"], row["grade_to"]))
    out["__overall__"] = compute_correlations(raw_df)
    return out


def default_output_path():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    return os.path.join(root, "models", "correlations.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mine", action="store_true")
    parser.add_argument("--data", type=str, default="data/raw")
    parser.add_argument("--out", type=str, default="models")
    args = parser.parse_args()

    if args.mine:
        csv_path = os.path.join(args.data, "episodes.csv")
        raw_df = pd.read_csv(csv_path)
        correlations = mine_all_grade_pairs(raw_df)
        os.makedirs(args.out, exist_ok=True)
        out_path = os.path.join(args.out, "correlations.json")
        with open(out_path, "w") as f:
            json.dump(correlations, f, indent=2)
        print(f"Mined correlations for {len(correlations) - 1} grade pairs -> {out_path}")


if __name__ == "__main__":
    main()
