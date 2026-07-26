# GradeGuard AI — Project Documentation
### Grade Change Intelligence in Paper Making Process

---

## 1. Problem Statement

Develop an intelligent automatic grade-change system for paper making processes that predicts process deviation from system specification occurring during grade change.

**Background.** Honeywell's Quality Control System (QCS) already provides automatic grade-change support through Machine Direction (MD) Multivariable Predictive Control — target calculation, trajectory calculation, readiness checks, and coordinated ramping of stock flow, filler flow, dryer steam pressure, and reel/machine speed. This is a strong control backbone that measurably reduces grade-change losses versus manual control.

**The gap.** Even with this backbone, grade changes remain high-loss events:

- Mills still produce off-spec paper, broke, or cull material while quality variables stabilize.
- Operators must manage many interacting variables at once (stock flow, filler flow, steam pressure, machine speed, basis weight, moisture, ash, caliper, recipe limits, actuator constraints, disturbances).
- The current system **executes** calculated trajectories but does **not learn** — it cannot draw on how *similar* past transitions actually behaved.
- Experienced operator intuition is scarce and not systematically captured.
- Site data (QCS history, MIS reports, DCS historian trends, operator actions, alarms, scanner diagnostics, quality outcomes) is stored but not converted into real-time, actionable guidance.

**Hackathon challenge.** Build a system that:

1. Predicts when Basis Weight is at risk of deviating more than 2.5% from setpoint during a grade/recipe change, before quality limits are exceeded.
2. Recommends setpoints to keep the system within safe operating limits.
3. Reduces stabilization time to reach steady state.
4. Provides the rationale behind every prediction and recommendation.

---

## 2. Solution Overview

**GradeGuard AI** is a supervisory intelligence layer, not a replacement for QCS MD Control. It observes the same variables QCS already manages, learns from the site's own transition history, and provides three real-time outputs to the operator console:

| Output | What it answers |
|---|---|
| **Risk Prediction** | Is this transition trending toward a >2.5% Basis Weight deviation, and how soon? |
| **Recommendation** | Which setpoint adjustment(s) — sourced from safety limits, recipe constraints, or the most similar historical success — will keep it in spec? |
| **Rationale (XAI)** | Why is the model saying this — which variables, which historical episode, which correlation? |

Every recommendation is explicitly tagged with its evidence source and can be **accepted or rejected** by the operator. That decision is logged and becomes training signal for future recommendation confidence.

### Design principles

- **Advisory, not autonomous.** GradeGuard AI never actuates the process directly in this prototype — it recommends, the operator decides. This is both a safety requirement and an adoption strategy.
- **Explainable by default.** No recommendation is shown without a rationale and an evidence tag.
- **Learn from the site's own data.** Correlation mining runs on the mill's own historical trajectories and failures, so it surfaces relationships specific to that machine, not a generic model.
- **Human-in-the-loop feedback.** Accept/Reject responses are first-class data, not an afterthought — they drive the accuracy metric shown in the dashboard.

---

## 3. System Architecture

```mermaid
flowchart TB
    subgraph SRC["Data Sources (existing site systems)"]
        A1[QCS Trajectory & Target Data]
        A2[DCS Historian Trends]
        A3[MIS Reports]
        A4[Operator Action Log]
        A5[Alarm History]
        A6[Scanner Diagnostics]
    end

    subgraph ING["Ingestion & Feature Layer"]
        B1[Historian Connector<br/>OPC-UA / CSV]
        B2[Feature Engineering<br/>deviation, rate-of-change,<br/>lag windows, rolling stats]
    end

    subgraph AI["GradeGuard AI Core"]
        C1[Risk Prediction Model<br/>XGBoost + LSTM]
        C2[Correlation Mining Engine<br/>lagged cross-correlation]
        C3[Recommendation Engine<br/>rules + case-based reasoning]
        C4[Explainability Module<br/>SHAP + rationale generator]
        C5[(Feedback Store)]
    end

    subgraph UI["Operator Dashboard"]
        D1[Live Trend & Risk Gauge]
        D2[Correlation Heatmap]
        D3[Recommendation & Rationale Panel]
        D4[Historical Case Browser]
        D5[Accept / Reject Controls]
    end

    A1 & A2 & A3 & A4 & A5 & A6 --> B1 --> B2
    B2 --> C1
    B2 --> C2
    C1 --> C3
    C2 --> C3
    C3 --> C4
    C4 --> D1
    C4 --> D2
    C4 --> D3
    C3 --> D4
    D5 --> C5
    C5 -. periodic retraining .-> C1
    C5 -. periodic retraining .-> C3
```

**Building blocks, in words:**

1. **Historian Connector** — reads QCS trajectory/target tags, DCS historian trends, MIS exports, operator actions, alarms, and scanner data. In the prototype, this is replaced by a synthetic data generator producing realistic grade-change episodes.
2. **Feature Engineering** — converts raw tag streams into model-ready features: deviation from trajectory, rate-of-change, rolling statistics, and time-lagged versions of every process variable (needed because effects like steam-pressure changes propagate to basis weight with a delay).
3. **Risk Prediction Model** — a gradient-boosted classifier (XGBoost) trained to output a Green / Yellow / Red risk label for Basis Weight deviation at each time step of an in-progress transition, plus an LSTM baseline that forecasts the basis-weight trajectory a few minutes ahead for comparison.
4. **Correlation Mining Engine** — continuously mines historical grade-change episodes for lagged correlations between process variables and quality outcomes, surfacing relationships not covered by the existing control loops (e.g., "steam pressure changes 40s before caliper drifts on Grade A→C transitions").
5. **Recommendation Engine** — combines two sources: (a) hard rules from recipe/actuator limits, and (b) case-based reasoning that finds the most similar historical transition that stayed in spec and reuses its setpoint trajectory as a recommendation.
6. **Explainability Module** — attaches a SHAP-based feature-attribution summary and a template-driven natural-language explanation to every prediction/recommendation, always citing its evidence source.
7. **Feedback Store** — logs every operator Accept/Reject decision against the recommendation it responded to, feeding both a live accuracy KPI and periodic model retraining.

---

## 4. Workflow (End-to-End Sequence)

```mermaid
sequenceDiagram
    participant Op as Operator
    participant QCS as QCS MD Control
    participant GG as GradeGuard AI
    participant DB as Feedback Store

    Op->>QCS: Initiates grade/recipe change
    QCS->>GG: Streams trajectory + live historian tags
    GG->>GG: Feature engineering (real-time)
    GG->>GG: Risk prediction (every tick)
    alt Risk = Yellow or Red
        GG->>GG: Query correlation engine + similar past episodes
        GG->>GG: Generate recommendation + rationale
        GG->>Op: Show alert, recommendation, rationale, evidence tag
        Op->>GG: Accept or Reject
        GG->>DB: Log decision + context
        opt Accepted
            Op->>QCS: Adjust setpoint manually
        end
    else Risk = Green
        GG->>Op: Continue monitoring (no interruption)
    end
    QCS->>GG: Transition reaches steady state
    GG->>DB: Log final outcome (in-spec / off-spec, stabilization time)
    DB-->>GG: Periodic retraining batch
```

---

## 5. Machine Learning Pipeline

### 5.1 Data

| Source | Fields used |
|---|---|
| QCS trajectory/target | target basis weight, target trajectory curve, readiness-check status |
| DCS historian | stock flow, filler flow, steam pressure, machine speed, moisture, ash, caliper |
| MIS reports | grade/recipe metadata, quality outcome summaries |
| Operator action log | manual setpoint changes, timestamps |
| Alarm history | alarm tag, severity, timestamp |
| Scanner diagnostics | sensor health flags |

> **Assumption:** for the hackathon prototype, a synthetic generator (`data/simulator/generate_episodes.py`) produces ~200 labeled grade-change episodes with realistic ramps, noise, actuator lag, and induced deviations, standing in for real historian exports.

### 5.2 Feature Engineering

- **Deviation features:** live value − trajectory target, expressed as % of setpoint.
- **Rate-of-change features:** first-derivative of each process variable over rolling 10s/30s/60s windows.
- **Lag features:** each variable shifted by 15s/30s/60s/120s to capture propagation delay to basis weight.
- **Rolling statistics:** rolling mean/std over the active transition window.
- **Categorical context:** grade-pair identity (from → to), recipe ID, actuator constraint flags.

### 5.3 Risk Prediction Model

- **Primary model:** XGBoost multiclass classifier → {Green, Yellow, Red} risk label per time step, where Red = predicted >2.5% Basis Weight deviation before stabilization.
- **Secondary model:** LSTM sequence model forecasting the basis-weight trajectory 1–3 minutes ahead, used to cross-check the classifier and to drive the "time-to-risk" countdown shown on the dashboard.
- **Training target:** derived from labeled historical episodes — did Basis Weight exceed ±2.5% of setpoint at any point during the transition?
- **Evaluation metrics (prototype, synthetic data):** precision/recall on Red-risk detection, lead time (seconds of advance warning before the deviation actually occurs), and stabilization-time reduction versus historical baseline.

### 5.4 Correlation Mining Engine

- Computes **lagged Pearson / cross-correlation** between every process-variable pair and the Basis Weight deviation signal, across all historical episodes, for lags from 0–180 seconds.
- Flags correlations above a significance threshold that are **not already represented** in the existing control-loop configuration, surfacing them as "new correlations" on the dashboard.
- Correlation strength and lag are stored alongside each grade-pair so the recommendation engine and rationale generator can reference them directly (e.g., *"Steam pressure historically leads Basis Weight deviation by ~45s on this grade pair, correlation 0.71"*).

### 5.5 Recommendation Engine

Hybrid design combining two sources, evaluated in this order:

1. **Rule layer** — hard recipe limits and actuator constraints always take priority; a recommendation is never allowed to suggest a setpoint outside these bounds.
2. **Case-based reasoning (k-NN)** — finds the *k* most similar historical transitions (same or nearby grade pair, similar starting conditions) that stayed in spec, and proposes their setpoint trajectory, adjusted for current conditions, as the recommendation.

Where the rule layer and the case-based layer agree, confidence is reported as high; where they diverge, the rule layer wins and the disagreement is surfaced in the rationale.

### 5.6 Explainable AI (XAI)

Every prediction and recommendation carries:

- **A SHAP-style feature-attribution list** — the top 3 variables driving the current risk score, with direction (pushing risk up/down).
- **An evidence tag** — one of: *Historical Episode #ID*, *Recipe Limit*, *Correlation Pattern*, or *Rule Engine*.
- **A one-sentence, plain-language rationale**, generated from a template populated with the SHAP attribution and evidence tag (see Sample Outputs, §9).

This satisfies the challenge's explicit requirement that every suggestion be tagged with its possible source of inference and be accompanied by a rationale.

---

## 6. Dashboard Description

The dashboard is the single screen an operator watches during a grade change. It is organized top-to-bottom by urgency: current status first, supporting evidence below.

### 6.1 Screens / Views

1. **Live Transition View (primary/default screen)** — real-time trend chart, risk gauge, recommendation & rationale panel, and Accept/Reject controls.
2. **Correlation Explorer** — heatmap of variable-to-deviation correlations for the active grade pair, with lag slider.
3. **Historical Case Browser** — searchable list/timeline of past transitions for the same grade pair, filterable by outcome (in-spec / off-spec).
4. **Feedback & Accuracy Panel** — operator Accept/Reject history and running recommendation-accuracy KPI, for supervisors/engineers.

### 6.2 Wireframes (text form)

**Screen 1 — Live Transition View**

```
┌──────────────────────────────────────────────────────────────────────────┐
│  GradeGuard AI         Grade Change: A32 → C18        [●] Live   09:14:22 │
├───────────────────────────────┬──────────────────────────────────────────┤
│  BASIS WEIGHT TREND            │   RISK GAUGE                            │
│  (target trajectory vs actual) │      ┌───────────────┐                  │
│  ▲                             │      │   🟡 YELLOW    │                  │
│  │      ┈┈┈ target             │      │  Predicted dev: 1.9% → 2.7%      │
│  │   ╱╲   ── actual            │      │  Time to risk:  ~90s             │
│  │  ╱  ╲___                    │      └───────────────┘                  │
│  └────────────────────▶ time   │   KPI STRIP: Stabilization ETA 4m20s    │
├───────────────────────────────┴──────────────────────────────────────────┤
│  RECOMMENDATION                                                           │
│  ↳ Reduce steam pressure ramp rate by 8% over next 30s                   │
│  Evidence: Historical Episode #A32C18-114 (in-spec, similarity 0.93)     │
│  Rationale: "Steam pressure is rising 12% faster than the last 5         │
│  successful A32→C18 changes; this pattern preceded a basis-weight        │
│  overshoot 4 of 5 times."                                                │
│  Top drivers: ▲ steam pressure rate  ▲ filler flow lag  ▼ moisture trend │
│                                                                            │
│                [ ✔ Accept Recommendation ]   [ ✘ Reject ]                │
├────────────────────────────────────────────────────────────────────────┤
│  Secondary trends: Stock Flow | Filler Flow | Machine Speed | Moisture   │
│  (small multiples, collapsed by default, expandable)                    │
└──────────────────────────────────────────────────────────────────────────┘
```

**Screen 2 — Correlation Explorer**

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Correlation Explorer  —  Grade Pair: A32 → C18       Lag: [0s ─●──180s] │
├──────────────────────────────────────────────────────────────────────────┤
│            StockFl  FillerFl  SteamPr  MachSpd  Moist  Ash  Caliper      │
│  BasisWt     0.31     0.44      0.71★    0.22    0.38  0.19   0.55       │
│                                                                            │
│  (heatmap cells colored by correlation strength; ★ = newly discovered,   │
│   not represented in existing control-loop configuration)                │
├──────────────────────────────────────────────────────────────────────────┤
│  Selected cell detail:  Steam Pressure → Basis Weight                    │
│  Correlation: 0.71   Lag: 45s   Episodes analyzed: 37                   │
│  "This correlation is not currently modeled by any control loop."       │
└──────────────────────────────────────────────────────────────────────────┘
```

**Screen 3 — Historical Case Browser**

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Historical Cases — Grade Pair: A32 → C18        Filter: [All ▾]        │
├───────────┬────────────┬───────────┬──────────────┬──────────────────────┤
│ Episode ID│ Date       │ Outcome   │ Stabilization│ Similarity to now    │
├───────────┼────────────┼───────────┼──────────────┼──────────────────────┤
│ #A32C18-114│ 2026-06-02│ ✔ In-spec │ 3m 40s       │ 0.93  [View trend]   │
│ #A32C18-098│ 2026-05-14│ ✘ Off-spec│ 6m 10s       │ 0.81  [View trend]   │
│ #A32C18-076│ 2026-04-29│ ✔ In-spec │ 4m 05s       │ 0.77  [View trend]   │
└───────────┴────────────┴───────────┴──────────────┴──────────────────────┘
```

**Screen 4 — Feedback & Accuracy Panel**

```
┌──────────────────────────────────────────────────────────────────────────┐
│  Recommendation Feedback                                                 │
├──────────────────────────────────────────────────────────────────────────┤
│  Acceptance rate (30d):  78%           Avg. stabilization improvement: 22%│
│  Recent decisions:                                                       │
│   09:14  Reduce steam ramp rate        ✔ Accepted   (A32→C18)           │
│   08:02  Hold filler flow +30s         ✘ Rejected   (B10→A32)           │
│   07:15  Increase machine speed 0.5%   ✔ Accepted   (C18→A32)           │
└──────────────────────────────────────────────────────────────────────────┘
```

> **Screenshot placeholders:** actual dashboard screenshots (once the React app is running) should be inserted here and in the presentation's Artifacts slide — Live Transition View, Correlation Explorer, Historical Case Browser, and Feedback Panel.

### 6.3 Charts, Graphs, KPIs, and Visualizations

| Element | Type | Purpose |
|---|---|---|
| Basis Weight trend vs. trajectory | Line chart (dual series) | Core real-time monitoring view |
| Risk gauge | Semaphore / gauge (Green–Yellow–Red) | At-a-glance current risk state |
| Time-to-risk countdown | Numeric KPI with progress ring | Urgency indicator |
| Stabilization ETA | Numeric KPI | Reduce stabilization time (challenge requirement #3) |
| Secondary variable small multiples | Sparklines (stock flow, filler flow, steam pressure, machine speed, moisture, ash, caliper) | Operator situational awareness |
| Correlation heatmap | Matrix heatmap | Surfacing new/known correlations (challenge requirement + constraints) |
| Lag slider | Interactive control | Explore correlation at different time lags |
| Recommendation card | Text + evidence tag + rationale | Core recommendation output (challenge requirement #2, #4) |
| SHAP driver bars | Horizontal bar (top 3 features, signed) | Explainability at a glance |
| Historical case similarity list | Ranked table | Supports rationale and lets operators self-verify |
| Accept/Reject buttons + running acceptance rate | Buttons + KPI | Deliverable: user can accept/reject, responses recorded |
| Recommendation accuracy over time | Line/area chart | Evaluate quality of suggestions per deliverables |
| Grade-pair filter / episode outcome filter | Dropdown/segmented control | Navigation across historical cases |

---

## 7. AI Workflow — Data Input to Recommendation (Exact Path)

```
1. INPUT
   Live tags: QCS trajectory target, stock flow, filler flow, steam pressure,
   machine speed, basis weight (scanner), moisture, ash, caliper
   + static context: recipe limits, actuator constraints, grade pair
        │
2. FEATURE ENGINEERING
   Compute: deviation-from-trajectory %, rate-of-change (10/30/60s),
   lag-shifted variables (15/30/60/120s), rolling mean/std
        │
3. RISK PREDICTION
   XGBoost classifier → {Green, Yellow, Red}
   LSTM forecaster → predicted basis weight 1–3 min ahead
   Combine → risk label + confidence + time-to-risk estimate
        │
4. TRIGGER CHECK
   If risk = Yellow or Red → continue to step 5
   If risk = Green → log state, no operator interruption
        │
5. CORRELATION LOOKUP
   Query correlation engine for this grade pair
   → top correlated variables (with lag) driving current deviation risk
        │
6. CASE RETRIEVAL
   k-NN search over historical episodes of same/similar grade pair
   → most similar in-spec transition(s)
        │
7. RECOMMENDATION SYNTHESIS
   Rule layer checks recipe/actuator limits (hard bounds)
   Case-based layer proposes setpoint delta from best-matching episode
   → final recommendation (bounded by rule layer)
        │
8. EXPLANATION GENERATION
   SHAP attribution on the risk model's current prediction
   + evidence tag (episode ID / correlation / recipe limit / rule)
   → natural-language rationale
        │
9. OUTPUT TO OPERATOR
   Recommendation + rationale + evidence tag + confidence
   shown on dashboard with Accept / Reject controls
        │
10. FEEDBACK CAPTURE
    Operator decision + full context logged to Feedback Store
        │
11. LEARNING LOOP (periodic, offline)
    Feedback Store → retrain risk model + refresh correlation cache
    + recompute case-library weights based on acceptance/outcome history
```

---

## 8. Recommendation Engine — Design Detail

- **Inputs:** current risk state, top correlated variables, k most similar historical episodes, active recipe limits.
- **Scoring:** each candidate setpoint adjustment is scored by (a) how many similar in-spec episodes support it, (b) how far it is from any hard limit, and (c) historical acceptance rate for similar recommendations.
- **Output format:** a single primary recommendation (to avoid overloading the operator) with the option to view alternative candidates on demand.
- **Safety bound:** the rule layer is a hard ceiling/floor — case-based suggestions are clipped to recipe and actuator limits before being shown.

---

## 9. Sample Outputs

**9.1 Prediction**

```json
{
  "timestamp": "2026-07-26T09:14:22Z",
  "grade_transition": "A32 -> C18",
  "risk_label": "YELLOW",
  "predicted_deviation_pct": 2.7,
  "threshold_pct": 2.5,
  "time_to_risk_seconds": 90,
  "confidence": 0.84
}
```

**9.2 Recommendation**

```json
{
  "recommendation_id": "REC-20260726-0914",
  "action": "Reduce steam pressure ramp rate by 8% over next 30 seconds",
  "target_variable": "steam_pressure",
  "adjustment": "-8% ramp rate",
  "bounded_by": "recipe_limit: steam_pressure_max_ramp = 12%/min",
  "evidence_source": "historical_episode",
  "evidence_id": "A32C18-114",
  "similarity_score": 0.93,
  "confidence": "high"
}
```

**9.3 AI Explanation (rationale)**

```
"Steam pressure is rising 12% faster than in the last 5 successful A32→C18
transitions; this exact pattern preceded a basis-weight overshoot in 4 of
those 5 historical cases. Reducing the ramp rate now, as done in episode
A32C18-114 (93% similar to the current transition, which stayed in spec),
is predicted to keep basis weight within ±2.5% of setpoint.

Top contributing factors: steam pressure rate (+0.41), filler flow lag
(+0.22), moisture trend (-0.11)."
```

**9.4 Operator Feedback (logged record)**

```json
{
  "recommendation_id": "REC-20260726-0914",
  "operator_decision": "ACCEPTED",
  "decision_timestamp": "2026-07-26T09:14:47Z",
  "outcome_recorded": true,
  "final_deviation_pct": 1.8,
  "final_within_spec": true,
  "stabilization_time_seconds": 205
}
```

---

## 10. Challenges

- **Cold start:** a new mill or new grade pair has little or no transition history for case-based reasoning to draw on.
- **Data quality and availability:** historian tags can be missing, mislabeled, or have inconsistent sampling rates across sites.
- **Operator trust:** an AI recommendation is only useful if operators act on it; over- or under-confident alerts erode trust quickly.
- **Real-time performance:** feature engineering, correlation lookup, and case retrieval must complete well within the control loop's decision cadence.
- **Explainability at the right depth:** rationale must be detailed enough to be trustworthy but short enough to read in seconds during an active transition.
- **Distinguishing correlation from causation:** newly discovered correlations must be flagged as candidates for engineering review, not asserted as control-loop truth.

## 11. Future Improvements

- Live OPC-UA integration replacing the simulated historian connector.
- Multi-output prediction covering moisture, caliper, and ash simultaneously, not just basis weight.
- Confidence-gated closed-loop auto-actuation for very high-confidence, low-risk recommendations.
- Cross-mill / federated correlation learning without sharing raw historian data.
- Reinforcement-learning-based recommendation refinement using the accumulated Accept/Reject feedback as reward signal.
- Mobile/tablet operator view with push notifications for imminent Red-risk events.

---

## 12. Assumptions Declared for Judging

1. No live connection to a real Honeywell QCS/DCS historian was available during the hackathon; a synthetic data generator produces realistic grade-change episodes (ramps, lag, noise, induced deviations) to demonstrate the full pipeline end-to-end.
2. The 2.5% Basis Weight deviation threshold and the variable list (stock flow, filler flow, steam pressure, machine speed, moisture, ash, caliper, recipe limits) are taken directly from the problem statement; all other variable ranges and recipe limits are reasonable illustrative values, not real site data.
3. "Similar historical transitions" are identified using a k-NN similarity search over engineered features; in production this would be tuned against a real historian's actual grade-pair distribution.
4. The system is designed as **advisory only** in this prototype — it does not auto-actuate setpoints. Auto-actuation is listed under Future Improvements and would require additional safety validation.
5. Team name, student name, and registration ID on the title slide are placeholders to be filled in with actual submission details.
6. SHAP explainability and rule-based evidence tagging are implemented at prototype fidelity (illustrative attribution values); full deployment would validate these against domain-expert review.

## 13. Judging Pitch — Why GradeGuard AI Wins

- **It answers the exact four asks in the brief** — predicts >2.5% Basis Weight risk before it happens, recommends setpoints, targets stabilization-time reduction, and explains every suggestion's rationale and evidence source.
- **It doesn't reinvent the control system — it augments it.** GradeGuard AI is a supervisory layer over the existing, proven QCS MD Control backbone, which means it's realistic to pilot without touching certified control logic.
- **It turns "underused site data" into the product.** QCS history, MIS reports, DCS historian trends, operator actions, alarms, and scanner diagnostics are explicitly named in the brief as underused — this solution's entire value proposition is converting exactly that data into real-time guidance.
- **It finds correlations no one configured.** The correlation mining engine is designed specifically to surface relationships **not already represented** in existing loops — directly satisfying the constraint to "find new correlations not defined in the system."
- **It is explainable by construction, not as an afterthought.** Every recommendation carries an evidence tag and a plain-language rationale, satisfying the deliverable that every suggestion be tagged with its possible source of inference.
- **It closes the loop.** Operator Accept/Reject decisions are first-class data that measurably improve the system, directly satisfying the deliverable to record responses and evaluate suggestion quality/accuracy over time.
- **It captures scarce operator expertise instead of just replacing it** — every accepted recommendation, over time, encodes what an experienced operator would have done, addressing the brief's stated skill-shortage problem.
- **It's realistic for a 7-hour build and a real pilot** — no new hardware, no new sensors, built entirely on data the mill already collects.

---

## 14. 3-Minute Demo Script

**0:00–0:20 — Hook**
"Grade changes are one of the highest-loss events in paper making — even with QCS MD Control's coordinated ramping, mills still produce off-spec paper while things stabilize. GradeGuard AI is the intelligence layer that predicts that deviation before it happens, and tells you exactly what to do about it."

**0:20–0:50 — Live Transition View**
Trigger a simulated A32→C18 grade change. Point to the trend chart tracking actual vs. target trajectory. As the risk gauge flips to Yellow, call out the time-to-risk countdown: *"Ninety seconds before we'd breach the 2.5% spec — and the system already knows why."*

**0:50–1:30 — Recommendation & Rationale**
Open the recommendation card. Read the one-line rationale aloud, point to the evidence tag (historical episode #A32C18-114, 93% similarity) and the SHAP driver bars. *"This isn't a black box — it's telling us steam pressure is ramping 12% faster than the last five successful transitions, and showing us the exact historical case it's drawing from."* Click **Accept**.

**1:30–2:00 — Correlation Explorer**
Switch tabs. Point to the starred cell in the heatmap: *"This steam-pressure-to-basis-weight correlation, at a 45-second lag, isn't modeled by any existing control loop today — GradeGuard AI found it by mining our own historical data."*

**2:00–2:30 — Historical Case Browser & Feedback Panel**
Show the case browser filtered to the same grade pair, then the feedback panel: *"Every accept or reject is logged. Over 30 days in this simulation, recommendation acceptance sits at 78%, with a 22% average improvement in stabilization time."*

**2:30–3:00 — Close**
"GradeGuard AI doesn't replace QCS MD Control — it makes it smarter, using data the mill already has. Predict the deviation. Recommend the fix. Explain the reasoning. Learn from the operator. That's Grade Change Intelligence."

---
*See [README.md](./README.md) for installation and run instructions, and `GradeGuard_AI_Idea_Presentation.pptx` for the submission-ready 6-slide deck.*
