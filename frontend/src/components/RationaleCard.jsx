import React from "react";

export default function RationaleCard({ recommendation }) {
  if (!recommendation) {
    return <div className="empty-state">No rationale yet.</div>;
  }

  const drivers = recommendation.top_drivers || [];
  const maxAbs = Math.max(0.001, ...drivers.map((d) => Math.abs(d.importance)));

  return (
    <div>
      <div className="rec-rationale">{recommendation.rationale}</div>
      <div className="driver-bars">
        {drivers.map((d) => {
          const pct = Math.round((Math.abs(d.importance) / maxAbs) * 100);
          const up = d.importance >= 0;
          return (
            <div className="driver-row" key={d.feature}>
              <span style={{ width: 170, color: "#cbd5e1" }}>
                {up ? "▲" : "▼"} {d.feature.replace(/_/g, " ")}
              </span>
              <div className="driver-track">
                <div
                  className={`driver-fill ${up ? "up" : "down"}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
