import React from "react";

export default function RiskGauge({ prediction }) {
  if (!prediction) {
    return <div className="empty-state">Waiting for live data...</div>;
  }

  const { risk_label, predicted_deviation_pct, threshold_pct, time_to_risk_seconds } = prediction;

  return (
    <div className="gauge-wrap">
      <span className={`risk-pill risk-${risk_label}`}>{risk_label}</span>
      <div className="gauge-meta">
        Predicted deviation: <strong>{predicted_deviation_pct.toFixed(1)}%</strong> / {threshold_pct}% spec
      </div>
      {risk_label !== "GREEN" && time_to_risk_seconds !== null && time_to_risk_seconds !== undefined && (
        <div className="gauge-meta">
          Time to risk: <strong>~{time_to_risk_seconds}s</strong>
        </div>
      )}
    </div>
  );
}
