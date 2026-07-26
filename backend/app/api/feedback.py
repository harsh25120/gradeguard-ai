import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import FeedbackRecord, RecommendationRecord
from app.db.session import get_db

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


class FeedbackIn(BaseModel):
    recommendation_id: str
    operator_decision: str  # "ACCEPTED" or "REJECTED"
    final_deviation_pct: float | None = None
    final_within_spec: bool | None = None
    stabilization_time_seconds: int | None = None


@router.post("")
def submit_feedback(payload: FeedbackIn, db: Session = Depends(get_db)):
    if payload.operator_decision not in ("ACCEPTED", "REJECTED"):
        raise HTTPException(400, "operator_decision must be ACCEPTED or REJECTED")

    # Look up the originating recommendation for traceability, but don't hard-fail
    # the whole request if it's missing (e.g. a stale/replayed client-side id) -
    # the operator's decision is still worth recording either way.
    rec = (
        db.query(RecommendationRecord)
        .filter(RecommendationRecord.recommendation_id == payload.recommendation_id)
        .first()
    )
    if rec is None:
        print(f"[feedback] warning: no stored recommendation for id={payload.recommendation_id!r}; recording feedback anyway")

    record = FeedbackRecord(
        recommendation_id=payload.recommendation_id,
        operator_decision=payload.operator_decision,
        decision_timestamp=dt.datetime.utcnow(),
        outcome_recorded=payload.final_deviation_pct is not None,
        final_deviation_pct=payload.final_deviation_pct,
        final_within_spec=payload.final_within_spec,
        stabilization_time_seconds=payload.stabilization_time_seconds,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "recommendation_id": record.recommendation_id,
        "operator_decision": record.operator_decision,
        "decision_timestamp": record.decision_timestamp.isoformat() + "Z",
        "outcome_recorded": record.outcome_recorded,
        "final_deviation_pct": record.final_deviation_pct,
        "final_within_spec": record.final_within_spec,
        "stabilization_time_seconds": record.stabilization_time_seconds,
    }


@router.get("")
def list_feedback(db: Session = Depends(get_db), limit: int = 50):
    rows = (
        db.query(FeedbackRecord)
        .order_by(FeedbackRecord.decision_timestamp.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "recommendation_id": r.recommendation_id,
            "operator_decision": r.operator_decision,
            "decision_timestamp": r.decision_timestamp.isoformat() + "Z",
            "outcome_recorded": r.outcome_recorded,
            "final_deviation_pct": r.final_deviation_pct,
            "final_within_spec": r.final_within_spec,
            "stabilization_time_seconds": r.stabilization_time_seconds,
        }
        for r in rows
    ]


@router.get("/kpis")
def feedback_kpis(db: Session = Depends(get_db)):
    rows = db.query(FeedbackRecord).all()
    total = len(rows)
    accepted = len([r for r in rows if r.operator_decision == "ACCEPTED"])
    acceptance_rate = round((accepted / total) * 100, 1) if total else 0.0

    stabilization_times = [r.stabilization_time_seconds for r in rows if r.stabilization_time_seconds]
    avg_stabilization = round(sum(stabilization_times) / len(stabilization_times), 1) if stabilization_times else None

    return {
        "total_recommendations_responded": total,
        "accepted": accepted,
        "rejected": total - accepted,
        "acceptance_rate_pct": acceptance_rate,
        "avg_stabilization_time_seconds": avg_stabilization,
    }
