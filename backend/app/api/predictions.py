from fastapi import APIRouter, HTTPException
import pandas as pd

from app.state import state

router = APIRouter(prefix="/api/predictions", tags=["predictions"])


@router.get("/episodes")
def list_episodes():
    if not state.ready:
        raise HTTPException(503, "engine not ready")
    df = state.raw_df.drop_duplicates("episode_id")[
        ["episode_id", "grade_from", "grade_to", "in_spec", "max_deviation_pct", "stabilization_time_s"]
    ]
    return df.to_dict(orient="records")


@router.get("/{episode_id}/tick/{t}")
def predict_tick(episode_id: str, t: int):
    if not state.ready:
        raise HTTPException(503, "engine not ready")

    episode_df = state.get_episode_frame(episode_id)
    if episode_df.empty:
        raise HTTPException(404, f"episode {episode_id} not found")
    if t not in episode_df["t"].values:
        raise HTTPException(404, f"tick {t} not found in episode {episode_id}")

    feature_row = state.build_features_for_tick(episode_df, t)
    label, confidence, proba = state.risk_model.predict_row(feature_row)

    predicted_deviation_pct = float(feature_row.get("deviation_pct_live", 0.0))

    time_to_risk = None
    if label != "GREEN":
        future = episode_df[episode_df["t"] >= t]
        breach = future[future["deviation_pct"] >= 2.5]
        if not breach.empty:
            time_to_risk = int(breach["t"].iloc[0] - t)

    return {
        "episode_id": episode_id,
        "t": t,
        "grade_from": str(episode_df["grade_from"].iloc[0]),
        "grade_to": str(episode_df["grade_to"].iloc[0]),
        "risk_label": label,
        "confidence": round(confidence, 3),
        "probabilities": {k: round(v, 3) for k, v in proba.items()},
        "predicted_deviation_pct": round(predicted_deviation_pct, 2),
        "threshold_pct": 2.5,
        "time_to_risk_seconds": time_to_risk,
    }
