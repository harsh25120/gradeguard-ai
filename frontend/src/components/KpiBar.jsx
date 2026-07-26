import React from "react";

const EMPTY_KPIS = {
  total_recommendations_responded: 0,
  accepted: 0,
  rejected: 0,
  acceptance_rate_pct: 0,
  avg_stabilization_time_seconds: null,
};

/**
 * Presentational KPI strip. Ownership of the KPI numbers lives in
 * Dashboard.jsx so they can be updated optimistically the instant an
 * operator clicks Accept/Reject, even if the backend call fails.
 */
export default function KpiBar({ kpis }) {
  const k = kpis || EMPTY_KPIS;

  return (
    <div className="kpi-bar">
      <div className="kpi">
        <div className="label">Acceptance Rate</div>
        <div className="value">{k.acceptance_rate_pct}%</div>
      </div>
      <div className="kpi">
        <div className="label">Recommendations Responded</div>
        <div className="value">{k.total_recommendations_responded}</div>
      </div>
      <div className="kpi">
        <div className="label">Accepted / Rejected</div>
        <div className="value">
          {k.accepted} / {k.rejected}
        </div>
      </div>
      <div className="kpi">
        <div className="label">Avg. Stabilization Time</div>
        <div className="value">
          {k.avg_stabilization_time_seconds ? `${k.avg_stabilization_time_seconds}s` : "—"}
        </div>
      </div>
    </div>
  );
}
