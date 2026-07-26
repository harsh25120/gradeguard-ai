"""
GradeGuard AI - Synthetic Historian / Grade-Change Episode Generator
Produces realistic grade-change transition episodes with ramps, noise,
actuator lag, and induced deviations, standing in for a real QCS/DCS
historian export.
"""
import argparse
import os
import random
import numpy as np
import pandas as pd

GRADES = ["A32", "B10", "C18", "D07", "E21"]

BASE_TARGETS = {
    "A32": {"basis_weight": 80.0, "moisture": 6.5, "ash": 12.0, "caliper": 120.0},
    "B10": {"basis_weight": 60.0, "moisture": 6.0, "ash": 10.0, "caliper": 95.0},
    "C18": {"basis_weight": 100.0, "moisture": 7.0, "ash": 14.0, "caliper": 145.0},
    "D07": {"basis_weight": 45.0, "moisture": 5.5, "ash": 8.0, "caliper": 70.0},
    "E21": {"basis_weight": 120.0, "moisture": 7.5, "ash": 16.0, "caliper": 165.0},
}

KNOWN_LOOP_PAIRS = {
    ("stock_flow", "basis_weight"),
    ("filler_flow", "ash"),
    ("machine_speed", "basis_weight"),
}


def _ramp(start, end, n, noise_std, lag=0):
    lag = min(lag, n - 1)
    profile = np.concatenate([
        np.full(lag, start),
        np.linspace(start, end, n - lag),
    ])
    noise = np.random.normal(0, noise_std, size=n)
    return profile + noise


def generate_episode(episode_id, grade_from, grade_to, induce_deviation, rng):
    n = int(rng.integers(180, 360))
    tf, tt = BASE_TARGETS[grade_from], BASE_TARGETS[grade_to]

    target_basis_weight = np.linspace(tf["basis_weight"], tt["basis_weight"], n)

    stock_flow = _ramp(100.0, 100.0 * (tt["basis_weight"] / tf["basis_weight"]), n, 0.6)
    filler_flow = _ramp(50.0, 50.0 * (tt["ash"] / tf["ash"]), n, 0.5, lag=5)
    steam_pressure = _ramp(40.0, 40.0 * (tt["moisture"] / tf["moisture"]), n, 0.7, lag=8)
    machine_speed = _ramp(300.0, 300.0 * (tf["basis_weight"] / tt["basis_weight"]), n, 1.0)
    moisture = _ramp(tf["moisture"], tt["moisture"], n, 0.05, lag=12)
    ash = _ramp(tf["ash"], tt["ash"], n, 0.08, lag=6)
    caliper = _ramp(tf["caliper"], tt["caliper"], n, 0.4, lag=4)

    basis_weight = target_basis_weight.copy()
    lag_steps = 45
    steam_effect = np.zeros(n)
    for i in range(n):
        j = max(0, i - lag_steps)
        steam_effect[i] = (steam_pressure[i] - steam_pressure[j]) * 0.35

    filler_effect = np.zeros(n)
    for i in range(n):
        j = max(0, i - 20)
        filler_effect[i] = (filler_flow[i] - filler_flow[j]) * 0.15

    basis_weight = basis_weight + steam_effect + filler_effect + np.random.normal(0, 0.25, size=n)

    if induce_deviation:
        boost_start = int(rng.integers(20, max(21, n // 3)))
        boost_len = int(rng.integers(20, 40))
        boost_end = min(n, boost_start + boost_len)
        steam_pressure[boost_start:boost_end] *= 1.18
        shock_start = min(n - 1, boost_start + lag_steps)
        shock_len = min(n - shock_start, boost_len)
        if shock_len > 0:
            shock = np.linspace(0, 3.2, shock_len)
            basis_weight[shock_start:shock_start + shock_len] += shock

    deviation_pct = np.abs(basis_weight - target_basis_weight) / target_basis_weight * 100.0
    in_spec = bool(np.all(deviation_pct <= 2.5))
    max_deviation = float(np.max(deviation_pct))
    below = np.where(deviation_pct <= 0.3)[0]
    stabilization_time = int(below[0]) if len(below) else n

    df = pd.DataFrame({
        "episode_id": episode_id,
        "grade_from": grade_from,
        "grade_to": grade_to,
        "t": np.arange(n),
        "stock_flow": stock_flow,
        "filler_flow": filler_flow,
        "steam_pressure": steam_pressure,
        "machine_speed": machine_speed,
        "basis_weight": basis_weight,
        "moisture": moisture,
        "ash": ash,
        "caliper": caliper,
        "target_basis_weight": target_basis_weight,
        "deviation_pct": deviation_pct,
        "in_spec": in_spec,
        "max_deviation_pct": max_deviation,
        "stabilization_time_s": stabilization_time,
    })
    return df


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic grade-change episodes")
    parser.add_argument("--episodes", type=int, default=200)
    parser.add_argument("--out", type=str, default="data/raw/")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    random.seed(args.seed)

    os.makedirs(args.out, exist_ok=True)
    frames = []
    for i in range(args.episodes):
        grade_from, grade_to = random.sample(GRADES, 2)
        induce = bool(rng.random() < 0.35)
        episode_id = f"{grade_from}{grade_to}-{i:04d}"
        frames.append(generate_episode(episode_id, grade_from, grade_to, induce, rng))

    full = pd.concat(frames, ignore_index=True)
    out_path = os.path.join(args.out, "episodes.csv")
    full.to_csv(out_path, index=False)
    print(f"Generated {args.episodes} episodes ({len(full)} rows) -> {out_path}")


if __name__ == "__main__":
    main()
