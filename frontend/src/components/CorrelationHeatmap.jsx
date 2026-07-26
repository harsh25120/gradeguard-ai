import React, { useEffect, useState } from "react";
import { getJSON } from "../api";

const VAR_LABELS = {
  stock_flow: "Stock Flow",
  filler_flow: "Filler Flow",
  steam_pressure: "Steam Pressure",
  machine_speed: "Machine Speed",
  moisture: "Moisture",
  ash: "Ash",
  caliper: "Caliper",
};

function cellColor(value) {
  const abs = Math.min(1, Math.abs(value));
  const intensity = Math.round(40 + abs * 160);
  if (value >= 0) {
    return `rgb(${40}, ${60 + intensity / 2}, ${100 + intensity})`;
  }
  return `rgb(${100 + intensity}, ${40}, ${60})`;
}

export default function CorrelationHeatmap({ gradeFrom, gradeTo }) {
  const [correlations, setCorrelations] = useState(null);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!gradeFrom || !gradeTo) return;
    setCorrelations(null);
    setSelected(null);
    getJSON(`/api/recommendations/correlations/${gradeFrom}/${gradeTo}`)
      .then(setCorrelations)
      .catch((e) => setError(e.message));
  }, [gradeFrom, gradeTo]);

  if (error) {
    return <div className="empty-state">{error}</div>;
  }
  if (!correlations) {
    return <div className="empty-state">Loading correlations...</div>;
  }

  const vars = Object.keys(VAR_LABELS).filter((v) => v in correlations);

  return (
    <div>
      <table className="heatmap-table">
        <thead>
          <tr>
            <th></th>
            <th>Correlation</th>
            <th>Lag (s)</th>
            <th>Episodes</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {vars.map((v) => {
            const info = correlations[v];
            return (
              <tr
                key={v}
                onClick={() => setSelected(v)}
                style={{ cursor: "pointer" }}
              >
                <td style={{ textAlign: "left" }}>
                  {VAR_LABELS[v]} {info.is_new_finding && <span title="Newly discovered correlation">★</span>}
                </td>
                <td>
                  <div
                    className="heatmap-cell"
                    style={{ background: cellColor(info.correlation), color: "#f8fafc" }}
                  >
                    {info.correlation.toFixed(2)}
                  </div>
                </td>
                <td>{info.lag_seconds}</td>
                <td>{info.episodes_analyzed}</td>
                <td>
                  {info.is_new_finding ? (
                    <span className="badge badge-out" style={{ background: "#3f2d05", color: "#facc15" }}>
                      NEW
                    </span>
                  ) : info.is_known_loop ? (
                    <span className="badge badge-in">Known loop</span>
                  ) : (
                    <span className="legend">below threshold</span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      {selected && (
        <div className="rec-rationale" style={{ marginTop: 12 }}>
          <strong>{VAR_LABELS[selected]} → Basis Weight</strong>
          <div style={{ marginTop: 6 }}>
            Correlation: {correlations[selected].correlation.toFixed(2)} &nbsp;|&nbsp; Lag:{" "}
            {correlations[selected].lag_seconds}s &nbsp;|&nbsp; Episodes analyzed:{" "}
            {correlations[selected].episodes_analyzed}
          </div>
          {correlations[selected].is_new_finding && (
            <div style={{ marginTop: 6, color: "#facc15" }}>
              This correlation is not currently modeled by any existing control loop.
            </div>
          )}
        </div>
      )}
      <div className="legend">★ = newly discovered correlation not represented in existing control loops</div>
    </div>
  );
}
