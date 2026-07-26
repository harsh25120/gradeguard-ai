# GradeGuard AI
### Predictive Intelligence for Seamless Grade Changes in Paper Making

GradeGuard AI is an AI-assisted decision support system developed for the Honeywell Hackathon. It predicts Basis Weight deviations during paper grade transitions, recommends corrective actions based on historical process data, and provides explainable recommendations through an interactive dashboard.

Since live Honeywell QCS historian access was not available during the hackathon, the prototype uses realistic synthetic process data to simulate paper grade transitions and demonstrate the complete AI pipeline.

---

## 1. Project Overview

Grade changes are one of the highest-loss events in paper making. Even with QCS MD Control's coordinated ramping of stock flow, filler flow, steam pressure, and machine speed, mills still produce off-spec paper while quality variables stabilize — because the current system **executes** a pre-calculated trajectory but does **not learn** from history, and experienced operator intuition is increasingly scarce.

GradeGuard AI closes that gap. It ingests QCS trajectory data, DCS historian trends, MIS reports, operator action logs, alarm history, and scanner diagnostics, and turns them into three things a mill actually needs during a transition:

1. **An early warning** — will Basis Weight go off-spec (>2.5% deviation) before the transition finishes?
2. **A recommendation** — which setpoint adjustments, backed by which historical evidence, keep the system in safe operating limits?
3. **A reason** — a human-readable explanation of *why*, so operators build trust and skill rather than blindly clicking "accept."

## 2. Features

- **Real-time deviation-risk prediction** for Basis Weight during grade/recipe change, classified as Green / Yellow / Red against the 2.5% threshold.
- **Automated correlation discovery** across stock flow, filler flow, steam pressure, machine speed, moisture, ash, caliper, and recipe limits — surfacing correlations the existing control loops don't already model.
- **Setpoint recommendation engine** combining rule-based safety limits with case-based reasoning over similar historical transitions.
- **Explainable AI (XAI)** — every prediction and recommendation is tagged with its evidence source (historian trend, recipe limit, or a specific past episode) and a SHAP-style feature-attribution rationale.
- **Stabilization-time reduction** — trajectory comparison against the fastest historically successful transitions of the same grade pair.
- **Operator feedback loop** — every suggestion can be Accepted or Rejected; responses are logged and used to score recommendation quality over time.
- **Live dashboard** — trends, risk gauge, correlation heatmap, recommendation panel, and historical case browser in one screen.

## 3. System Workflow

1. Generate realistic synthetic grade-change data.
2. Extract process features from simulated historian data.
3. Predict Basis Weight deviation risk.
4. Discover correlations between process variables.
5. Generate corrective recommendations.
6. Explain recommendations using feature importance.
7. Display results through the interactive dashboard.
8. Record operator feedback for future learning.

## 4. Tech Stack

| Layer | Technology |
|---|---|
| Data simulation | Python (synthetic historian/grade-change generator, pandas, NumPy) |
| Backend / API | Python, FastAPI, WebSockets |
| ML — Prediction | XGBoost |
| Correlation Analysis | pandas, SciPy, scikit-learn |
| Recommendation Engine | Rule-based Engine + Case-based Reasoning |
| Explainability | SHAP |
| Storage | SQLite |
| Frontend | React, Tailwind CSS, Recharts |
| Integration pattern | OPC-UA / CSV historian connector (simulated for the hackathon) |

> **Assumption:** No live QCS/DCS connection was available during the hackathon. A synthetic historian generator reproduces realistic grade-change episodes (ramps, noise, lag, and induced deviations) so the full pipeline can be demonstrated end-to-end.

## 5. Folder Structure

```
gradeguard-ai/
├── README.md
├── DOCUMENTATION.md
├── data/
│   ├── simulator/                 # synthetic historian & grade-change generator
│   │   └── generate_episodes.py
│   ├── raw/                       # simulated historian CSVs, MIS exports
│   └── processed/                 # feature-engineered datasets
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint
│   │   ├── api/
│   │   │   ├── predictions.py
│   │   │   ├── recommendations.py
│   │   │   └── feedback.py
│   │   ├── ml/
│   │   │   ├── features.py        # feature engineering
│   │   │   ├── risk_model.py      # XGBoost / LSTM risk prediction
│   │   │   ├── correlation_engine.py
│   │   │   ├── recommendation_engine.py
│   │   │   └── explain.py         # SHAP + rationale generator
│   │   ├── db/
│   │   │   ├── models.py
│   │   │   └── session.py
│   │   └── websocket/
│   │       └── stream.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── components/
│   │   │   ├── RiskGauge.jsx
│   │   │   ├── TrendPanel.jsx
│   │   │   ├── CorrelationHeatmap.jsx
│   │   │   ├── RecommendationPanel.jsx
│   │   │   ├── RationaleCard.jsx
│   │   │   ├── CaseBrowser.jsx
│   │   │   └── KpiBar.jsx
│   │   └── pages/
│   │       └── Dashboard.jsx
│   ├── package.json
│   └── vite.config.js
├── models/                        # trained model artifacts (.pkl / .json)
├── notebooks/                     # exploratory correlation & model notebooks
└── docs/
    ├── architecture-diagram.png
    └── dashboard-screenshots/
```

## 6. Installation

```bash
# Extract the project ZIP

cd backend
pip install -r requirements.txt

cd ../frontend
npm install

# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

**Requirements:** Python 3.10+, Node.js 18+, npm 9+.

## 7. Running the Project

```bash
# Start backend
cd backend
python -m uvicorn app.main:app --reload

# Start frontend
cd ../frontend
npm install
npm run dev
```

Open:

http://localhost:5173


## 8. Future Scope

- Replace the simulated historian with a live OPC-UA / QCS historian connector for pilot deployment at a mill.
- Extend risk prediction beyond Basis Weight to moisture, caliper, and ash simultaneously (multi-output model).
- Closed-loop auto-actuation for low-risk, high-confidence recommendations once operator trust scores cross a threshold.
- Cross-mill federated learning so correlation patterns discovered at one site improve predictions at another without sharing raw data.
- Mobile/tablet view for operators on the floor, with push alerts for imminent Red-zone risk.
- A/B evaluation harness to continuously measure recommendation acceptance rate and realized stabilization-time reduction.

---
Developed as a prototype solution for the Honeywell Hackathon challenge: **Grade Change Intelligence in Paper Making Process**.

For complete technical details, architecture, implementation, and design decisions, refer to **DOCUMENTATION.pdf**.