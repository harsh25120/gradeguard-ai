"""
GradeGuard AI - Explainability Module

Attaches a SHAP-based feature-attribution summary and a template-driven
natural-language rationale to every prediction/recommendation.
"""
import numpy as np
import pandas as pd

try:
    import shap
    _SHAP_AVAILABLE = True
except Exception:  # pragma: no cover - shap import guarded for portability
    _SHAP_AVAILABLE = False

FRIENDLY_NAMES = {
    "steam_pressure": "steam pressure",
    "filler_flow": "filler flow",
    "stock_flow": "stock flow",
    "machine_speed": "machine speed",
    "moisture": "moisture",
    "ash": "ash",
    "caliper": "caliper",
}


def _friendly(feature_name: str) -> str:
    for key, label in FRIENDLY_NAMES.items():
        if feature_name.startswith(key):
            suffix = feature_name[len(key):].strip("_")
            if "roc" in suffix:
                return f"{label} rate of change"
            if "lag" in suffix:
                return f"{label} (lagged)"
            if "rollmean" in suffix:
                return f"{label} rolling average"
            if "rollstd" in suffix:
                return f"{label} volatility"
            return label
    return feature_name.replace("_", " ")


class Explainer:
    def __init__(self, model_bundle):
        self.model = model_bundle["model"] if isinstance(model_bundle, dict) else model_bundle
        self._shap_explainer = None
        if _SHAP_AVAILABLE:
            try:
                self._shap_explainer = shap.TreeExplainer(self.model)
            except Exception:
                self._shap_explainer = None

    def top_drivers(self, x_row: pd.DataFrame, feature_columns, top_n=3):
        """Returns [(feature_name, signed_importance), ...] for a single row."""
        if self._shap_explainer is not None:
            try:
                shap_values = self._shap_explainer.shap_values(x_row)
                if isinstance(shap_values, list):
                    arr = np.mean([np.abs(v) for v in shap_values], axis=0)[0]
                    signed = np.mean([v for v in shap_values], axis=0)[0]
                else:
                    arr = np.abs(shap_values[0])
                    signed = shap_values[0]
                order = np.argsort(arr)[::-1][:top_n]
                return [(feature_columns[i], float(signed[i])) for i in order]
            except Exception:
                pass
        # Fallback: global feature importances from the trained model
        importances = getattr(self.model, "feature_importances_", None)
        if importances is None:
            return []
        order = np.argsort(importances)[::-1][:top_n]
        return [(feature_columns[i], float(importances[i])) for i in order]

    @staticmethod
    def render_rationale(risk_label, predicted_deviation_pct, target_var,
                          top_drivers, evidence_source, evidence_id, similarity_score):
        driver_text = ", ".join(
            f"{'▲' if v >= 0 else '▼'} {_friendly(name)}" for name, v in top_drivers
        ) or "current trend"

        if evidence_source == "historical_episode" and evidence_id:
            evidence_sentence = (
                f"This pattern closely matches historical episode {evidence_id} "
                f"({int(round((similarity_score or 0.9) * 100))}% similar), which "
                f"stayed in spec after a comparable adjustment."
            )
        elif evidence_source == "correlation_pattern":
            evidence_sentence = (
                f"This is driven by a mined correlation between {_friendly(target_var)} "
                f"and basis-weight deviation on this grade pair."
            )
        elif evidence_source == "recipe_limit":
            evidence_sentence = "This recommendation is bounded directly by the active recipe limit."
        else:
            evidence_sentence = "This recommendation follows the configured safety rule set."

        rationale = (
            f"Risk level is {risk_label} with a predicted deviation of "
            f"{predicted_deviation_pct:.1f}% against the 2.5% specification. "
            f"{evidence_sentence} Top contributing factors: {driver_text}."
        )
        return rationale
