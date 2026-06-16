"""Simplified local API - uses snake_case throughout to avoid Pydantic alias issues.

Run:
    python api_server_simple.py

Android should send snake_case keys (we'll add a conversion layer later if needed).
"""
from __future__ import annotations

import sys
from datetime import date, time
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import uvicorn
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from ai_planner.knowledge import Module
from ai_planner.llm import get_client
from ai_planner.models import DiagnosticResult, TimeSlot, SlotKind, UserProfile
from ai_planner.planner import HybridPlanner
from scripts.export_plan import plan_to_dict

app = FastAPI(title="KaoGuan AI Planner API", version="0.1.0-simple")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = "dev_key_2024_mvp"


class TimeSlotReq(BaseModel):
    kind: str
    start_hour: int
    start_minute: int
    duration_minutes: int


class DiagnosticReq(BaseModel):
    module_scores: dict[str, float]
    weakest_modules: list[str]
    estimated_baseline: float


class GenerateReq(BaseModel):
    diagnostic_result: DiagnosticReq
    available_slots: list[TimeSlotReq]
    exam_date: str
    horizon_days: int = 7


@app.post("/api/plan/generate")
async def generate_plan(
    req: GenerateReq,
    x_api_key: str = Header(..., alias="X-API-Key"),
) -> dict[str, Any]:
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")

    try:
        diagnostic = DiagnosticResult(
            module_scores={Module(m): s for m, s in req.diagnostic_result.module_scores.items()},
            weakest_modules=[Module(m) for m in req.diagnostic_result.weakest_modules],
            estimated_baseline=req.diagnostic_result.estimated_baseline,
        )
        slots = [
            TimeSlot(
                kind=SlotKind(s.kind),
                start=time(hour=s.start_hour, minute=s.start_minute),
                duration_minutes=s.duration_minutes,
            )
            for s in req.available_slots
        ]
        exam_date = date.fromisoformat(req.exam_date)
        profile = UserProfile(
            user_id="api_user",
            exam_date=exam_date,
            time_slots=slots,
            diagnostic=diagnostic,
        )
    except (ValueError, KeyError) as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"Bad request: {e}")

    planner = HybridPlanner(llm=get_client())
    plan = await planner.generate(profile, horizon_days=req.horizon_days, enrich=True)

    return {"plan": plan_to_dict(plan)}


@app.get("/api/health")
async def health() -> dict[str, str]:
    from datetime import datetime
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


if __name__ == "__main__":
    print("🚀 KaoGuan AI API server")
    print("📱 Android: http://<your-ip>:8000")
    print("🔑 API Key: dev_key_2024_mvp\n")
    uvicorn.run(app, host="localhost", port=8000, log_level="info")
