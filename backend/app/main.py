from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import ALLOWED_ORIGINS
from .db import init_db
from .routers import dashboard, feeders, hotspots, cases, alerts, export, predict

app = FastAPI(title="TraceWatt PS-3 API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    init_db()


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "app": "TraceWatt PS-3 API",
        "database": "synced",
        "seed_on_start": False,
    }


@app.get("/evaluation")
def root_evaluation():
    return dashboard.dashboard_evaluation()


app.include_router(dashboard.router)
app.include_router(feeders.router)
app.include_router(hotspots.router)
app.include_router(cases.router)
app.include_router(alerts.router)
app.include_router(export.router)
app.include_router(predict.router)
