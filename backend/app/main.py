import json
import os
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from .service import GOALS, Runner, run_ablation, store

app = FastAPI(
    title="Tool Response Engineering",
    version="1.0.0",
    description="Typed, budgeted tool responses and reproducible local ablation.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173")],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario: str = Field(default="standard", pattern="^(standard|guardrails)$")
    goal: str = Field(default="Find the owner of ticket T-104", max_length=300)
    budget: int = Field(default=80, ge=4, le=2000)
    max_steps: int = Field(default=6, ge=1, le=12)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ready",
        "database": "sqlite",
        "provider": "deterministic local fixture",
    }


@app.get("/api/goals")
def goals() -> list[dict[str, str]]:
    return [{"id": goal["id"], "goal": goal["goal"]} for goal in GOALS]


@app.post("/api/runs")
def create_run(req: RunRequest) -> dict[str, Any]:
    if req.scenario == "standard" and not any(
        goal["goal"] == req.goal for goal in GOALS
    ):
        raise HTTPException(422, "Unknown goal")

    run_id = store.new_run(req.scenario)
    result = Runner(
        run_id,
        budget=req.budget,
        max_steps=req.max_steps,
    ).execute(req.scenario, req.goal)
    store.finish(run_id, result["status"], result["summary"])
    return result


@app.get("/api/runs")
def list_runs() -> list[dict[str, Any]]:
    runs = []
    for run in store.runs():
        run["summary"] = json.loads(run["summary"])
        runs.append(run)
    return runs


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    run = store.run(run_id)
    if not run:
        raise HTTPException(404, "Run not found")
    return {
        **run,
        "summary": json.loads(run["summary"]),
        "traces": store.traces(run_id),
    }


@app.get("/api/runs/{run_id}/traces")
def traces(run_id: str) -> list[dict[str, Any]]:
    if not store.run(run_id):
        raise HTTPException(404, "Run not found")
    return store.traces(run_id)


@app.post("/api/ablations")
def create_ablation() -> dict[str, Any]:
    return run_ablation()


@app.get("/api/ablations/{ablation_id}")
def get_ablation(ablation_id: str) -> dict[str, Any]:
    ablation = store.get_ablation(ablation_id)
    if not ablation:
        raise HTTPException(404, "Ablation not found")
    return {
        "id": ablation["id"],
        "created": ablation["created"],
        **json.loads(ablation["report"]),
    }
