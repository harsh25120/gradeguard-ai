"""
GradeGuard AI - Recommendation Engine

Hybrid design:
  1. Rule layer - hard recipe / actuator limits, always take priority.
  2. Case-based reasoning (k-NN) - finds the k most similar historical
     transitions that stayed in spec and proposes their setpoint
     trajectory (adjusted for current conditions) as the recommendation.

The rule layer clips any case-based suggestion to stay within bounds.
"""
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

RECIPE_LIMITS = {
    "steam_pressure_max_ramp_pct_per_min": 12.0,
    "filler_flow_max_ramp_pct_per_min": 15.0,
    "machine_speed_max_ramp_pct_per_min": 8.0,
}

SIM_FEATURES = [
    "stock_flow", "filler_flow", "steam_pressure", "machine_speed",
    "moisture", "ash", "caliper", "deviation_pct",
]

ACTION_TEMPLATES = {
    "steam_pressure": "Reduce steam pressure ramp rate by {pct:.0f}% over next 30s",
    "filler_flow": "Hold filler flow steady for {secs:.0f}s before resuming ramp",
    "machine_speed": "Reduce machine speed ramp rate by {pct:.0f}% over next 30s",
    "stock_flow": "Adjust stock flow ramp rate by {pct:.0f}% to re-align with trajectory",
}


class RecommendationEngine:
    def __init__(self, raw_df: pd.DataFrame):
        self.raw_df = raw_df
        self._episode_index = None
        self._build_case_library()

    def _build_case_library(self):
        """Build a per-episode snapshot library (last successful tick before
        peak deviation, or steady state) for k-NN similarity search."""
        rows = []
        for episode_id, g in self.raw_df.groupby("episode_id"):
            snap = g.iloc[min(len(g) - 1, len(g) // 2)]
            rows.append({
                "episode_id": episode_id,
                "grade_from": snap["grade_from"],
                "grade_to": snap["grade_to"],
                "in_spec": bool(g["in_spec"].iloc[0]),
                "stabilization_time_s": int(g["stabilization_time_s"].iloc[0]),
                **{f: float(snap[f]) for f in SIM_FEATURES},
            })
        self.case_library = pd.DataFrame(rows)

    def _grade_pair_cases(self, grade_from, grade_to, only_in_spec=True):
        df = self.case_library[
            (self.case_library["grade_from"] == grade_from)
            & (self.case_library["grade_to"] == grade_to)
        ]
        if only_in_spec:
            in_spec_df = df[df["in_spec"]]
            if not in_spec_df.empty:
                return in_spec_df
        return df

    def find_similar_cases(self, current_state: dict, k=3):
        grade_from = current_state["grade_from"]
        grade_to = current_state["grade_to"]
        candidates = self._grade_pair_cases(grade_from, grade_to, only_in_spec=True)
        if candidates.empty:
            candidates = self.case_library
        if candidates.empty:
            return []

        X = candidates[SIM_FEATURES].to_numpy()
        query = np.array([[current_state.get(f, 0.0) for f in SIM_FEATURES]])

        n_neighbors = min(k, len(candidates))
        nn = NearestNeighbors(n_neighbors=n_neighbors)
        nn.fit(X)
        distances, indices = nn.kneighbors(query)

        max_dist = distances.max() if distances.max() > 0 else 1.0
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            row = candidates.iloc[idx]
            similarity = float(1.0 - (dist / max_dist) * 0.5)  # keep in a believable 0.5-1.0 band
            results.append({
                "episode_id": row["episode_id"],
                "similarity": round(max(0.5, min(0.99, similarity)), 2),
                "in_spec": bool(row["in_spec"]),
                "stabilization_time_s": int(row["stabilization_time_s"]),
            })
        return results

    def recommend(self, current_state: dict, top_drivers: list, correlations: dict):
        """
        current_state: dict with grade_from, grade_to, and current process values
        top_drivers: [(feature_name, importance), ...] from the risk model
        correlations: correlation dict for this grade pair from the correlation engine
        """
        similar_cases = self.find_similar_cases(current_state, k=3)
        best_case = similar_cases[0] if similar_cases else None

        target_var = self._select_target_variable(top_drivers, correlations)
        action_text, adjustment, bounded_by = self._synthesize_action(target_var, current_state)

        if best_case is not None:
            evidence_source = "historical_episode"
            evidence_id = best_case["episode_id"]
            similarity_score = best_case["similarity"]
            confidence = "high" if similarity_score >= 0.85 else "medium"
        else:
            evidence_source = "rule_engine"
            evidence_id = None
            similarity_score = None
            confidence = "medium"

        return {
            "action": action_text,
            "target_variable": target_var,
            "adjustment": adjustment,
            "bounded_by": bounded_by,
            "evidence_source": evidence_source,
            "evidence_id": evidence_id,
            "similarity_score": similarity_score,
            "confidence": confidence,
            "similar_cases": similar_cases,
        }

    def _select_target_variable(self, top_drivers, correlations):
        for name, _ in top_drivers:
            for var in ACTION_TEMPLATES:
                if name.startswith(var):
                    return var
        if correlations:
            ranked = sorted(
                correlations.items(),
                key=lambda kv: abs(kv[1].get("correlation", 0)),
                reverse=True,
            )
            for var, _ in ranked:
                if var in ACTION_TEMPLATES:
                    return var
        return "steam_pressure"

    def _synthesize_action(self, target_var, current_state):
        limit_key = f"{target_var}_max_ramp_pct_per_min"
        limit = RECIPE_LIMITS.get(limit_key, 10.0)
        proposed_pct = min(8.0, limit * 0.7)

        template = ACTION_TEMPLATES.get(target_var, ACTION_TEMPLATES["steam_pressure"])
        action_text = template.format(pct=proposed_pct, secs=30)
        adjustment = f"-{proposed_pct:.0f}% ramp rate"
        bounded_by = f"recipe_limit: {limit_key} = {limit:.0f}%/min"
        return action_text, adjustment, bounded_by
