#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "==> Setting up backend virtual environment"
python3 -m venv backend/venv
backend/venv/bin/pip install --upgrade pip -q
backend/venv/bin/pip install -q -r backend/requirements.txt

echo "==> Generating synthetic historian data"
backend/venv/bin/python data/simulator/generate_episodes.py --episodes 150 --out data/raw/

echo "==> Training risk prediction model"
PYTHONPATH="$ROOT_DIR/backend" backend/venv/bin/python backend/app/ml/risk_model.py --train --data data/raw --out models

echo "==> Mining correlations"
PYTHONPATH="$ROOT_DIR/backend" backend/venv/bin/python backend/app/ml/correlation_engine.py --mine --data data/raw --out models

echo "==> Installing frontend dependencies"
(cd frontend && npm install)

echo "==> Setup complete."
echo "    Run 'scripts/run_backend.sh' and 'scripts/run_frontend.sh' in two terminals."
