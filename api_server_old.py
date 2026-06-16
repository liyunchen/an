"""Local FastAPI dev server for testing the plan generation API.

Run:
    python api_server.py

Then on your Android device (same WiFi):
    - Find your computer's local IP: ipconfig (Windows) / ifconfig (Mac/Linux)
    - Set API_BASE_URL in Android to http://<your-ip>:8000

API Key (hardcoded for MVP):
    X-API-Key: dev_key_2024_mvp

Endpoints:
    POST /api/plan/generate
        Request: { diagnosticResult, availableSlots, examDate, horizonDays }
        Response: { plan: <StudyPlan JSON> }
"""
from __future__ import annotations

import sys
from datetime import date, datetime, time
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import uvicorn
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict

from ai_planner.knowledge import Module
from ai_planner.llm import get_client
from ai_planner.models import DiagnosticResult, TimeSlot, SlotKind, UserProfile
from ai_planner.planner import HybridPlanner
from scripts.export_plan import plan_to_dict

app = FastAPI(title="KaoGuan AI Planner API", version="0.1.0")

# Allow CORS for local dev (Android emulator or real device on same network)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Hardcoded API key for MVP. In production, move to env var + per-device keys.
API_KEY = "dev_key_2024_mvp"


# ---- Request/Response models (wire format matches Android's camelCase)


class TimeSlotRequest(BaseModel):
    """Mirrors Android's serialization of TimeSlot."""

    model_config = ConfigDict(populate_by_name=True)

    kind: str  # "morning_commute" | "lunch_break" | ...
    start_hour: int = Field(alias="startHour")
    start_minute: int = Field(alias="startMinute")
    duration_minutes: int = Field(alias="durationMinutes")


class DiagnosticResultRequest(BaseModel):
    """Mirrors Android's DiagnosticResult."""

    model_config = ConfigDict(populate_by_name=True)

    module_scores: dict[str, float] = Field(alias="moduleScores")
    weakest_modules: list[str] = Field(alias="weakestModules")
    estimated_baseline: float = Field(alias="estimatedBaseline")


class GeneratePlanRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    diagnostic_result: DiagnosticResultRequest = Field(alias="diagnosticResult")
    available_slots: list[TimeSlotRequest] = Field(alias="availableSlots")
    exam_date: str = Field(alias="examDate")  # ISO date "YYYY-MM-DD"
    horizon_days: int = Field(default=7, ge=1, le=30, alias="horizonDays")


class GeneratePlanResponse(BaseModel):
    plan: dict[str, Any]  # Same shape as export_plan.py output


# ---- API endpoints


@app.post("/api/plan/generate", response_model=GeneratePlanResponse)
async def generate_plan(
    req: GeneratePlanRequest,
    x_api_key: str = Header(..., alias="X-API-Key"),
) -> GeneratePlanResponse:
    """Generate a personalized study plan from diagnostic results."""

    # 1. Auth check
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")

    # 2. Parse request into engine domain models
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
            user_id="api_user",  # placeholder until we have auth
            exam_date=exam_date,
            time_slots=slots,
            diagnostic=diagnostic,
        )
    except (ValueError, KeyError) as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"Invalid request format: {e}")

    # 3. Generate plan (using Mock LLM for now)
    planner = HybridPlanner(llm=get_client())  # reads LLM_PROVIDER from env, defaults to mock
    plan = await planner.generate(profile, horizon_days=req.horizon_days, enrich=True)

    # 4. Serialize to wire format (same as export_plan.py)
    return GeneratePlanResponse(plan=plan_to_dict(plan))


@app.get("/api/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


if __name__ == "__main__":
    print("🚀 Starting KaoGuan AI API server...")
    print("📱 Set Android API_BASE_URL to http://<your-local-ip>:8000")
    print("🔑 API Key: dev_key_2024_mvp")
    print()
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
