"""
GradeGuard AI - Risk Prediction Model

XGBoost multiclass classifier -> {GREEN, YELLOW, RED} risk of Basis Weight
deviating more than 2.5% from setpoint within the prediction horizon.

Standalone usage (training):
    python app/ml/risk_model.py --train --data ../../data/raw --out ../../models
"""
import argparse
import os
import sys
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import classification_report
import xgboost as xgb

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ml.features import build_feature_frame, risk_label_from_future, get_feature_columns  # noqa: E402

LABELS = ["GREEN", "YELLOW", "RED"]


class RiskModel:
    def __init__(self, model_path: str):
        self.model_path = model_path
        self.model = None
        self.encoder = None
        self.feature_columns = None
        self.loaded = False

    def load(self):
        if os.path.exists(self.model_path):
            bundle = joblib.load(self.model_path)
            self.model = bundle["model"]
            self.encoder = bundle["encoder"]
            self.feature_columns = bundle["feature_columns"]
            self.loaded = True
        return self.loaded

    def save(self):
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        joblib.dump(
            {
                "model": self.model,
                "encoder": self.encoder,
                "feature_columns": self.feature_columns,
            },
            self.model_path,
        )

    def train(self, raw_df: pd.DataFrame, horizon: int = 60, threshold: float = 2.5):
        feat_df = build_feature_frame(raw_df)
        feat_df["risk_label"] = risk_label_from_future(feat_df, horizon=horizon, threshold=threshold)

        self.feature_columns = get_feature_columns(feat_df)
        X = feat_df[self.feature_columns].fillna(0.0)
        y_raw = feat_df["risk_label"]

        self.encoder = LabelEncoder()
        self.encoder.fit(LABELS)
        y = self.encoder.transform(y_raw)

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )

        self.model = xgb.XGBClassifier(
            n_estimators=150,
            max_depth=5,
            learning_rate=0.1,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="multi:softprob",
            num_class=len(LABELS),
            eval_metric="mlogloss",
            random_state=42,
        )
        self.model.fit(X_train, y_train)

        preds = self.model.predict(X_test)
        report = classification_report(
            y_test, preds, target_names=self.encoder.classes_, zero_division=0
        )
        print(report)
        return report

    def predict_row(self, feature_row: dict):
        """feature_row: dict of raw process-variable values (single tick, single episode)."""
        if not self.loaded:
            self.load()
        x = pd.DataFrame([feature_row])
        for col in self.feature_columns:
            if col not in x.columns:
                x[col] = 0.0
        x = x[self.feature_columns].fillna(0.0)
        proba = self.model.predict_proba(x)[0]
        pred_idx = int(np.argmax(proba))
        label = self.encoder.inverse_transform([pred_idx])[0]
        confidence = float(proba[pred_idx])
        return label, confidence, dict(zip(self.encoder.classes_, proba.tolist()))

    def feature_importances(self, top_n=3):
        if self.model is None:
            return []
        importances = self.model.feature_importances_
        order = np.argsort(importances)[::-1][:top_n]
        return [(self.feature_columns[i], float(importances[i])) for i in order]


def default_model_path():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    return os.path.join(root, "models", "risk_model.pkl")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--data", type=str, default="data/raw")
    parser.add_argument("--out", type=str, default="models")
    args = parser.parse_args()

    if args.train:
        csv_path = os.path.join(args.data, "episodes.csv")
        raw_df = pd.read_csv(csv_path)
        model_path = os.path.join(args.out, "risk_model.pkl")
        rm = RiskModel(model_path)
        rm.train(raw_df)
        rm.save()
        print(f"Saved risk model -> {model_path}")


if __name__ == "__main__":
    main()
