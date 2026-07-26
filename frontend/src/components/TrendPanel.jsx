import React from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";

export default function TrendPanel({ history }) {
  if (!history || history.length === 0) {
    return <div className="empty-state">Waiting for live trend data...</div>;
  }

  return (
    <div>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={history} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
          <XAxis
            dataKey="t"
            stroke="#64748b"
            tick={{ fontSize: 11 }}
            label={{ value: "time (s)", position: "insideBottomRight", offset: -4, fill: "#64748b", fontSize: 11 }}
          />
          <YAxis stroke="#64748b" tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
          <Tooltip
            contentStyle={{ background: "#0b1220", border: "1px solid #1f2937", fontSize: 12 }}
            labelStyle={{ color: "#94a3b8" }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line
            type="monotone"
            dataKey="target_basis_weight"
            name="Target trajectory"
            stroke="#64748b"
            strokeDasharray="4 4"
            dot={false}
            isAnimationActive={false}
          />
          <Line
            type="monotone"
            dataKey="basis_weight"
            name="Actual basis weight"
            stroke="#38bdf8"
            dot={false}
            strokeWidth={2}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>

      <div className="grid-3" style={{ marginTop: 10 }}>
        <MiniSpark title="Steam Pressure" data={history} dataKey="steam_pressure" color="#f472b6" />
        <MiniSpark title="Filler Flow" data={history} dataKey="filler_flow" color="#facc15" />
        <MiniSpark title="Machine Speed" data={history} dataKey="machine_speed" color="#34d399" />
      </div>
    </div>
  );
}

function MiniSpark({ title, data, dataKey, color }) {
  return (
    <div className="card" style={{ padding: 10 }}>
      <div style={{ fontSize: 11, color: "#94a3b8", marginBottom: 4 }}>{title}</div>
      <ResponsiveContainer width="100%" height={60}>
        <LineChart data={data}>
          <Line type="monotone" dataKey={dataKey} stroke={color} dot={false} isAnimationActive={false} strokeWidth={1.5} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
