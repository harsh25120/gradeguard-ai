import React from "react";
import Dashboard from "./pages/Dashboard.jsx";

export default function App() {
  return (
    <div className="app-shell">
      <div className="topbar">
        <div>
          <h1>GradeGuard AI</h1>
          <div className="subtitle">Predictive Grade Change Intelligence for Paper Making</div>
        </div>
      </div>
      <Dashboard />
    </div>
  );
}
