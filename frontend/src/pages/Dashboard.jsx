import React, { useEffect, useRef, useState } from "react";
import { getJSON, WS_BASE } from "../api";
import RiskGauge from "../components/RiskGauge.jsx";
import TrendPanel from "../components/TrendPanel.jsx";
import RecommendationPanel from "../components/RecommendationPanel.jsx";
import CorrelationHeatmap from "../components/CorrelationHeatmap.jsx";
import CaseBrowser from "../components/CaseBrowser.jsx";
import KpiBar from "../components/KpiBar.jsx";
import ToastContainer from "../components/Toast.jsx";
import useToast from "../hooks/useToast";

const MAX_HISTORY = 240;

const EMPTY_KPIS = {
  total_recommendations_responded: 0,
  accepted: 0,
  rejected: 0,
  acceptance_rate_pct: 0,
  avg_stabilization_time_seconds: null,
};

export default function Dashboard() {
  const [tab, setTab] = useState("live");
  const [connected, setConnected] = useState(false);
  const [episodeMeta, setEpisodeMeta] = useState(null);
  const [history, setHistory] = useState([]);
  const [prediction, setPrediction] = useState(null);
  const [recommendation, setRecommendation] = useState(null);
  const [kpis, setKpis] = useState(EMPTY_KPIS);
  const wsRef = useRef(null);
  const { toasts, showToast, dismissToast } = useToast();

  // Load authoritative KPI numbers from the backend on first mount. If the
  // backend isn't reachable yet, start from a clean zeroed state so the
  // dashboard still renders and behaves correctly.
  useEffect(() => {
    getJSON("/api/feedback/kpis")
      .then(setKpis)
      .catch(() => setKpis(EMPTY_KPIS));
  }, []);

  useEffect(() => {
    connect();
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, []);

  const connect = () => {
    const ws = new WebSocket(`${WS_BASE}/ws/stream`);
    wsRef.current = ws;

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setConnected(false);

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.type === "episode_start") {
        setEpisodeMeta(data);
        setHistory([]);
        setPrediction(null);
        setRecommendation(null);
      } else if (data.type === "tick") {
        setHistory((prev) => {
          const next = [
            ...prev,
            {
              t: data.t,
              basis_weight: data.basis_weight,
              target_basis_weight: data.target_basis_weight,
              steam_pressure: data.steam_pressure,
              filler_flow: data.filler_flow,
              machine_speed: data.machine_speed,
            },
          ];
          return next.slice(-MAX_HISTORY);
        });
        setPrediction(data.prediction);
        if (data.recommendation) {
          setRecommendation(data.recommendation);
        }
      } else if (data.type === "episode_end") {
        // Reconnect to replay another episode after a short pause
        setTimeout(() => {
          if (wsRef.current) wsRef.current.close();
          connect();
        }, 2000);
      }
    };
  };

  // Called by RecommendationPanel right after an Accept/Reject decision.
  // `backendConfirmed` tells us whether the feedback POST actually reached
  // the server - either way we update the KPIs immediately (optimistic
  // update), then reconcile with the server's authoritative numbers only
  // when the POST succeeded.
  const handleDecision = (decision, backendConfirmed) => {
    setKpis((prev) => {
      const base = prev || EMPTY_KPIS;
      const responded = base.total_recommendations_responded + 1;
      const accepted = base.accepted + (decision === "ACCEPTED" ? 1 : 0);
      const rejected = base.rejected + (decision === "REJECTED" ? 1 : 0);
      const acceptance_rate_pct = responded
        ? Math.round((accepted / responded) * 1000) / 10
        : 0;
      return {
        ...base,
        total_recommendations_responded: responded,
        accepted,
        rejected,
        acceptance_rate_pct,
      };
    });

    if (backendConfirmed) {
      getJSON("/api/feedback/kpis")
        .then(setKpis)
        .catch(() => {
          /* keep the optimistic value if the reconcile fetch fails */
        });
    }

    // Clear the recommendation so the panel resets to "monitoring" until
    // the next one is generated - this is what actually disables the
    // buttons in between recommendations.
    setRecommendation(null);
  };

  return (
    <div className="main">
      <KpiBar kpis={kpis} />
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />

      <div className="tabs" style={{ marginBottom: 16, marginLeft: -24, marginRight: -24, paddingLeft: 24 }}>
        <div className={`tab ${tab === "live" ? "active" : ""}`} onClick={() => setTab("live")}>
          Live Transition View
        </div>
        <div className={`tab ${tab === "correlation" ? "active" : ""}`} onClick={() => setTab("correlation")}>
          Correlation Explorer
        </div>
        <div className={`tab ${tab === "cases" ? "active" : ""}`} onClick={() => setTab("cases")}>
          Historical Case Browser
        </div>
      </div>

      {episodeMeta && (
        <div style={{ marginBottom: 12, fontSize: 13, color: "#94a3b8" }}>
          Grade Change: <strong style={{ color: "#f8fafc" }}>{episodeMeta.grade_from} → {episodeMeta.grade_to}</strong>
          {"  ·  "}
          <span className={connected ? "live-badge" : ""}>
            {connected && <span className="live-dot" />}
            {connected ? "Live" : "Disconnected"}
          </span>
        </div>
      )}

      {tab === "live" && (
        <div className="grid-2">
          <div className="card">
            <h2>Basis Weight Trend</h2>
            <TrendPanel history={history} />
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <div className="card">
              <h2>Risk Gauge</h2>
              <RiskGauge prediction={prediction} />
            </div>
            <div className="card">
              <h2>Recommendation</h2>
              <RecommendationPanel
                recommendation={recommendation}
                onDecision={handleDecision}
                showToast={showToast}
              />
            </div>
          </div>
        </div>
      )}

      {tab === "correlation" && episodeMeta && (
        <div className="card">
          <h2>Correlation Explorer</h2>
          <CorrelationHeatmap gradeFrom={episodeMeta.grade_from} gradeTo={episodeMeta.grade_to} />
        </div>
      )}

      {tab === "cases" && episodeMeta && (
        <div className="card">
          <h2>Historical Case Browser</h2>
          <CaseBrowser gradeFrom={episodeMeta.grade_from} gradeTo={episodeMeta.grade_to} />
        </div>
      )}

      {!episodeMeta && (
        <div className="card">
          <div className="empty-state">Connecting to live historian stream...</div>
        </div>
      )}
    </div>
  );
}
