import os
import uuid
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.store import TodoStore

NODE_ID = os.getenv("NODE_ID", "node-a")
PORT = int(os.getenv("PORT", "8001"))
DB_PATH = os.getenv("DB_PATH", f"todo_{NODE_ID}.db")
LEADER_URL = os.getenv("LEADER_URL", f"http://127.0.0.1:{PORT}").rstrip("/")
PEERS = [
    p.strip().rstrip("/")
    for p in os.getenv("PEERS", "").split(",")
    if p.strip()
]

SELF_URL = f"http://127.0.0.1:{PORT}"
IS_LEADER = LEADER_URL == SELF_URL

app = FastAPI(title=f"Distributed To-Do ({NODE_ID})")
store = TodoStore(DB_PATH)


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    completed: bool | None = None


class ReplicationPayload(BaseModel):
    id: str
    title: str
    completed: bool
    version: int
    deleted: bool
    updated_at: str


async def _replicate_to_peers(record: dict[str, Any]) -> list[dict[str, Any]]:
    results = []
    async with httpx.AsyncClient(timeout=2.0) as client:
        for peer in PEERS:
            if peer == SELF_URL:
                continue
            try:
                resp = await client.post(f"{peer}/internal/replicate", json=record)
                results.append({"peer": peer, "status": resp.status_code})
            except httpx.HTTPError as exc:
                results.append({"peer": peer, "status": "unreachable", "error": str(exc)})
    return results


async def _forward_write(method: str, path: str, json_body: dict[str, Any] | None = None) -> Any:
    async with httpx.AsyncClient(timeout=3.0) as client:
        try:
            resp = await client.request(method, f"{LEADER_URL}{path}", json=json_body)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail=f"Leader unreachable: {exc}") from exc
        if resp.status_code >= 400:
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        return resp.json()


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "node_id": NODE_ID,
        "role": "leader" if IS_LEADER else "follower",
        "self_url": SELF_URL,
        "leader_url": LEADER_URL,
        "peers": PEERS,
    }


@app.get("/tasks")
def list_tasks() -> dict[str, Any]:
    return {"node_id": NODE_ID, "tasks": store.list_tasks()}


@app.post("/tasks", status_code=201)
async def create_task(payload: TaskCreate) -> dict[str, Any]:
    if not IS_LEADER:
        return await _forward_write("POST", "/tasks", payload.model_dump())

    task_id = uuid.uuid4().hex[:8]
    record = store.create_task(task_id, payload.title)
    replication = await _replicate_to_peers(record)
    return {"node_id": NODE_ID, "task": record, "replication": replication}


@app.patch("/tasks/{task_id}")
async def update_task(task_id: str, payload: TaskUpdate) -> dict[str, Any]:
    if not IS_LEADER:
        return await _forward_write("PATCH", f"/tasks/{task_id}", payload.model_dump(exclude_none=True))

    record = store.update_task(task_id, title=payload.title, completed=payload.completed)
    if not record:
        raise HTTPException(status_code=404, detail="Task not found")
    replication = await _replicate_to_peers(record)
    return {"node_id": NODE_ID, "task": record, "replication": replication}


@app.delete("/tasks/{task_id}")
async def delete_task(task_id: str) -> dict[str, Any]:
    if not IS_LEADER:
        return await _forward_write("DELETE", f"/tasks/{task_id}")

    record = store.delete_task(task_id)
    if not record:
        raise HTTPException(status_code=404, detail="Task not found")
    replication = await _replicate_to_peers(record)
    return {"node_id": NODE_ID, "task": record, "replication": replication}


@app.post("/internal/replicate")
def internal_replicate(payload: ReplicationPayload) -> dict[str, Any]:
    applied = store.apply_record(payload.model_dump())
    return {"node_id": NODE_ID, "applied_version": applied["version"]}
