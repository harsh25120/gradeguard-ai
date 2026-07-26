import asyncio
import random

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.recommendations import _build_recommendation, persist_recommendation
from app.api.predictions import predict_tick
from app.db.session import SessionLocal
from app.state import state

router = APIRouter()

TICK_INTERVAL_SECONDS = 0.5  # replay speed: 1 simulated second per 0.5 real seconds
RECOMMENDATION_COOLDOWN = 15  # min simulated seconds between recommendations per connection


@router.websocket("/ws/stream")
async def stream_episode(websocket: WebSocket, episode_id: str | None = None):
    await websocket.accept()

    if not state.ready:
        await websocket.send_json({"type": "error", "message": "engine not ready"})
        await websocket.close()
        return

    try:
        if episode_id is None:
            episode_id = random.choice(state.get_episode_ids())

        episode_df = state.get_episode_frame(episode_id)
        if episode_df.empty:
            await websocket.send_json({"type": "error", "message": f"unknown episode {episode_id}"})
            await websocket.close()
            return

        await websocket.send_json({
            "type": "episode_start",
            "episode_id": episode_id,
            "grade_from": str(episode_df["grade_from"].iloc[0]),
            "grade_to": str(episode_df["grade_to"].iloc[0]),
            "duration_seconds": int(episode_df["t"].max()),
        })

        last_recommendation_t = -RECOMMENDATION_COOLDOWN
        last_label = "GREEN"

        for _, row in episode_df.iterrows():
            t = int(row["t"])

            prediction = predict_tick(episode_id, t)

            payload = {
                "type": "tick",
                "t": t,
                "stock_flow": float(row["stock_flow"]),
                "filler_flow": float(row["filler_flow"]),
                "steam_pressure": float(row["steam_pressure"]),
                "machine_speed": float(row["machine_speed"]),
                "basis_weight": float(row["basis_weight"]),
                "target_basis_weight": float(row["target_basis_weight"]),
                "moisture": float(row["moisture"]),
                "ash": float(row["ash"]),
                "caliper": float(row["caliper"]),
                "prediction": prediction,
            }

            should_recommend = (
                prediction["risk_label"] in ("YELLOW", "RED")
                and (t - last_recommendation_t) >= RECOMMENDATION_COOLDOWN
            )
            if should_recommend:
                recommendation = _build_recommendation(episode_id, t)
                db = SessionLocal()
                try:
                    persist_recommendation(db, recommendation)
                finally:
                    db.close()
                payload["recommendation"] = recommendation
                last_recommendation_t = t

            last_label = prediction["risk_label"]
            await websocket.send_json(payload)
            await asyncio.sleep(TICK_INTERVAL_SECONDS)

        await websocket.send_json({
            "type": "episode_end",
            "episode_id": episode_id,
            "final_risk_label": last_label,
        })

    except WebSocketDisconnect:
        return
    except Exception as exc:  # pragma: no cover
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
