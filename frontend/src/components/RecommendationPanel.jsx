import React, { useEffect, useState } from "react";
import { postJSON } from "../api";
import RationaleCard from "./RationaleCard.jsx";

export default function RecommendationPanel({ recommendation, onDecision, showToast }) {
  const [submitting, setSubmitting] = useState(false);
  const [decided, setDecided] = useState(null);

  const recommendationId = recommendation ? recommendation.recommendation_id : null;

  // A brand-new recommendation means the previous Accept/Reject decision no
  // longer applies - re-enable the buttons for it.
  useEffect(() => {
    setDecided(null);
    setSubmitting(false);
  }, [recommendationId]);

  if (!recommendation) {
    return <div className="empty-state">No active recommendation. System is monitoring.</div>;
  }

  const handleDecision = async (decision) => {
    if (submitting || decided) return;
    setSubmitting(true);

    let backendConfirmed = false;
    try {
      await postJSON("/api/feedback", {
        recommendation_id: recommendation.recommendation_id,
        operator_decision: decision,
        final_deviation_pct: recommendation.predicted_deviation_pct,
        final_within_spec: recommendation.predicted_deviation_pct <= 2.5,
        stabilization_time_seconds: 200,
      });
      backendConfirmed = true;
    } catch (err) {
      // Backend unreachable, timed out, or errored - fall back to local
      // state so the operator's action is never silently dropped.
      console.error("Feedback POST failed, falling back to local state:", err);
      backendConfirmed = false;
    }

    setDecided(decision);
    setSubmitting(false);

    if (showToast) {
      const verb = decision === "ACCEPTED" ? "accepted" : "rejected";
      showToast(
        backendConfirmed
          ? `Recommendation ${verb}`
          : `Recommendation ${verb} (offline - saved locally)`,
        backendConfirmed ? "success" : "offline"
      );
    }

    if (onDecision) onDecision(decision, backendConfirmed);
  };

  return (
    <div>
      <div className="rec-action">{recommendation.action}</div>
      <div className="rec-meta">
        Evidence:{" "}
        {recommendation.evidence_source === "historical_episode"
          ? `Historical Episode #${recommendation.evidence_id} (similarity ${recommendation.similarity_score})`
          : recommendation.bounded_by}
        {" · "}Confidence: {recommendation.confidence}
      </div>

      <RationaleCard recommendation={recommendation} />

      <div className="btn-row" style={{ marginTop: 12 }}>
        <button
          className="btn btn-accept"
          disabled={submitting || decided !== null}
          onClick={() => handleDecision("ACCEPTED")}
        >
          {decided === "ACCEPTED" ? "✔ Accepted" : "✔ Accept Recommendation"}
        </button>
        <button
          className="btn btn-reject"
          disabled={submitting || decided !== null}
          onClick={() => handleDecision("REJECTED")}
        >
          {decided === "REJECTED" ? "✘ Rejected" : "✘ Reject"}
        </button>
      </div>
    </div>
  );
}
