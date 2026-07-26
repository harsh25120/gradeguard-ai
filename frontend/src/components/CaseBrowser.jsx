import React, { useEffect, useState } from "react";
import { getJSON } from "../api";

export default function CaseBrowser({ gradeFrom, gradeTo }) {
  const [cases, setCases] = useState(null);
  const [filter, setFilter] = useState("all");
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!gradeFrom || !gradeTo) return;
    setCases(null);
    getJSON(`/api/recommendations/cases/${gradeFrom}/${gradeTo}`)
      .then(setCases)
      .catch((e) => setError(e.message));
  }, [gradeFrom, gradeTo]);

  if (error) return <div className="empty-state">{error}</div>;
  if (!cases) return <div className="empty-state">Loading historical cases...</div>;

  const filtered = cases.filter((c) => {
    if (filter === "in") return c.in_spec;
    if (filter === "out") return !c.in_spec;
    return true;
  });

  return (
    <div>
      <div style={{ marginBottom: 10, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ fontSize: 12, color: "#94a3b8" }}>
          Grade pair: {gradeFrom} → {gradeTo} ({cases.length} episodes)
        </span>
        <select className="select" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="all">All</option>
          <option value="in">In-spec only</option>
          <option value="out">Off-spec only</option>
        </select>
      </div>

      <table>
        <thead>
          <tr>
            <th>Episode ID</th>
            <th>Outcome</th>
            <th>Max Deviation</th>
            <th>Stabilization</th>
          </tr>
        </thead>
        <tbody>
          {filtered.slice(0, 15).map((c) => (
            <tr key={c.episode_id}>
              <td>{c.episode_id}</td>
              <td>
                {c.in_spec ? (
                  <span className="badge badge-in">In-spec</span>
                ) : (
                  <span className="badge badge-out">Off-spec</span>
                )}
              </td>
              <td>{c.max_deviation_pct.toFixed(1)}%</td>
              <td>{c.stabilization_time_s}s</td>
            </tr>
          ))}
        </tbody>
      </table>
      {filtered.length === 0 && <div className="empty-state">No episodes match this filter.</div>}
    </div>
  );
}
