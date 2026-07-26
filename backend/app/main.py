from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.session import init_db
from app.state import state
from app.api import predictions, recommendations, feedback
from app.websocket import stream

app = FastAPI(
    title="GradeGuard AI",
    description="Predictive Grade Change Intelligence for Paper Making",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()
    state.bootstrap()


@app.get("/api/health")
def health():
    return {
        "status": "ok" if state.ready else "starting",
        "episodes_loaded": int(state.raw_df["episode_id"].nunique()) if state.raw_df is not None else 0,
    }


@app.get("/api/grade-pairs")
def grade_pairs():
    if not state.ready:
        return []
    df = state.raw_df.drop_duplicates(["grade_from", "grade_to"])
    return df[["grade_from", "grade_to"]].to_dict(orient="records")


app.include_router(predictions.router)
app.include_router(recommendations.router)
app.include_router(feedback.router)
app.include_router(stream.router)
