
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import audit_routes, auth_routes, build_routes, device_routes, rollout_routes
from .database import engine, init_db


BASE_DIR = Path(__file__).resolve().parent.parent
INTERFACES_DIR = BASE_DIR / "interfaces"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="PatchGate",
    description="Secure release gate for software updates",
    version="0.2.0",
    lifespan=lifespan,
)

for module in (auth_routes, build_routes, rollout_routes, device_routes, audit_routes):
    app.include_router(module.router)


app.mount(
    "/static",
    StaticFiles(directory=INTERFACES_DIR),
    name="static",
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/")
def root():
    return FileResponse(INTERFACES_DIR / "index.html")


@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}
