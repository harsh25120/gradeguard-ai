import datetime as dt
import uuid

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models import RecommendationRecord
from app.db.session import get_db
from app.state import state

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def _build_recommendation(episode_id: str, t: int):
    episode_df = state.get_episode_frame(episode_id)
    if episode_df.empty:
        raise HTTPException(404, f"episode {episode_id} not found")
    if t not in episode_df["t"].values:
        raise HTTPException(404, f"tick {t} not found in episode {episode_id}")

    feature_row = state.build_features_for_tick(episode_df, t)
    label, confidence, _ = state.risk_model.predict_row(feature_row)
    predicted_deviation_pct = float(feature_row.get("deviation_pct_live", 0.0))

    grade_from = str(episode_df["grade_from"].iloc[0])
    grade_to = str(episode_df["grade_to"].iloc[0])

    x_row = pd.DataFrame([feature_row])
    for col in state.feature_columns:
        if col not in x_row.columns:
            x_row[col] = 0.0
    x_row = x_row[state.feature_columns].fillna(0.0)

    top_drivers = state.explainer.top_drivers(x_row, state.feature_columns, top_n=3)
    correlations = state.get_correlations_for(grade_from, grade_to)

    current_state = {
        "grade_from": grade_from,
        "grade_to": grade_to,
        "deviation_pct": predicted_deviation_pct,
        **{f: float(feature_row.get(f, 0.0)) for f in
           ["stock_flow", "filler_flow", "steam_pressure", "machine_speed", "moisture", "ash", "caliper"]},
    }

    rec = state.recommendation_engine.recommend(current_state, top_drivers, correlations)

    rationale = state.explainer.render_rationale(
        risk_label=label,
        predicted_deviation_pct=predicted_deviation_pct,
        target_var=rec["target_variable"],
        top_drivers=top_drivers,
        evidence_source=rec["evidence_source"],
        evidence_id=rec["evidence_id"],
        similarity_score=rec["similarity_score"],
    )

    recommendation_id = f"REC-{dt.datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"

    return {
        "recommendation_id": recommendation_id,
        "episode_id": episode_id,
        "t": t,
        "grade_from": grade_from,
        "grade_to": grade_to,
        "risk_label": label,
        "confidence": rec["confidence"],
        "predicted_deviation_pct": round(predicted_deviation_pct, 2),
        "action": rec["action"],
        "target_variable": rec["target_variable"],
        "adjustment": rec["adjustment"],
        "bounded_by": rec["bounded_by"],
        "evidence_source": rec["evidence_source"],
        "evidence_id": rec["evidence_id"],
        "similarity_score": rec["similarity_score"],
        "similar_cases": rec["similar_cases"],
        "top_drivers": [{"feature": f, "importance": round(v, 4)} for f, v in top_drivers],
        "rationale": rationale,
    }


def persist_recommendation(db: Session, result: dict) -> RecommendationRecord:
    """
    Write a built recommendation to the feedback-linked recommendations table.

    This MUST be called for every recommendation shown to an operator -
    whether it was built via the REST endpoint below or via the live
    WebSocket stream - because operator feedback (Accept/Reject) is looked
    up by recommendation_id and will fail to save otherwise.
    """
    record = RecommendationRecord(
        recommendation_id=result["recommendation_id"],
        episode_id=result["episode_id"],
        grade_from=result["grade_from"],
        grade_to=result["grade_to"],
        t=result["t"],
        action=result["action"],
        target_variable=result["target_variable"],
        adjustment=result["adjustment"],
        bounded_by=result["bounded_by"],
        evidence_source=result["evidence_source"],
        evidence_id=result["evidence_id"],
        similarity_score=result["similarity_score"],
        confidence=result["confidence"],
        rationale=result["rationale"],
        risk_label=result["risk_label"],
        predicted_deviation_pct=result["predicted_deviation_pct"],
        top_drivers=result["top_drivers"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/{episode_id}/tick/{t}")
def get_recommendation(episode_id: str, t: int, db: Session = Depends(get_db)):
    if not state.ready:
        raise HTTPException(503, "engine not ready")
    result = _build_recommendation(episode_id, t)
    persist_recommendation(db, result)
    return result


@router.get("/cases/{grade_from}/{grade_to}")
def get_historical_cases(grade_from: str, grade_to: str):
    if not state.ready:
        raise HTTPException(503, "engine not ready")
    return state.historical_cases(grade_from, grade_to)


@router.get("/correlations/{grade_from}/{grade_to}")
def get_correlations(grade_from: str, grade_to: str):
    if not state.ready:
        raise HTTPException(503, "engine not ready")
    return state.get_correlations_for(grade_from, grade_to)
