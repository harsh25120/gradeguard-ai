import datetime as dt
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, JSON
from app.db.session import Base


class RecommendationRecord(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    recommendation_id = Column(String, unique=True, index=True)
    episode_id = Column(String, index=True)
    grade_from = Column(String)
    grade_to = Column(String)
    t = Column(Integer)
    action = Column(String)
    target_variable = Column(String)
    adjustment = Column(String)
    bounded_by = Column(String)
    evidence_source = Column(String)
    evidence_id = Column(String, nullable=True)
    similarity_score = Column(Float, nullable=True)
    confidence = Column(String)
    rationale = Column(String)
    risk_label = Column(String)
    predicted_deviation_pct = Column(Float)
    top_drivers = Column(JSON)
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class FeedbackRecord(Base):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    recommendation_id = Column(String, index=True)
    operator_decision = Column(String)  # ACCEPTED / REJECTED
    decision_timestamp = Column(DateTime, default=dt.datetime.utcnow)
    outcome_recorded = Column(Boolean, default=False)
    final_deviation_pct = Column(Float, nullable=True)
    final_within_spec = Column(Boolean, nullable=True)
    stabilization_time_seconds = Column(Integer, nullable=True)
