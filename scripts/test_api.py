"""Test the local API server with a simulated Android request.

Run (with api_server.py already running in another terminal):
    PYTHONIOENCODING=utf-8 python scripts/test_api.py
"""
from __future__ import annotations

import asyncio
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import httpx

API_BASE = "http://localhost:8000"
API_KEY = "dev_key_2024_mvp"


async def main() -> None:
    # Simulate the payload Android would send after diagnostic
    payload = {
        "diagnosticResult": {
            "moduleScores": {
                "言语理解": 1.0,
                "数量关系": 0.0,
                "判断推理": 0.4545,
                "资料分析": 1.0,
                "常识判断": 0.5263,
            },
            "weakestModules": ["数量关系", "判断推理", "常识判断"],
            "estimatedBaseline": 0.617,
        },
        "availableSlots": [
            {"kind": "morning_commute", "startHour": 7, "startMinute": 30, "durationMinutes": 40},
            {"kind": "lunch_break", "startHour": 12, "startMinute": 0, "durationMinutes": 30},
            {"kind": "evening_commute", "startHour": 18, "startMinute": 0, "durationMinutes": 40},
        ],
        "examDate": "2025-03-15",
        "horizonDays": 7,
    }

    async with httpx.AsyncClient() as client:
        print("🔍 Testing health endpoint...")
        health = await client.get(f"{API_BASE}/api/health")
        print(f"   {health.json()}\n")

        print("📊 Generating plan...")
        resp = await client.post(
            f"{API_BASE}/api/plan/generate",
            json=payload,
            headers={"X-API-Key": API_KEY},
            timeout=30.0,
        )
        resp.raise_for_status()
        data = resp.json()

        plan = data["plan"]
        print(f"✅ Generated plan:")
        print(f"   User: {plan['userId']}")
        print(f"   Horizon: {plan['horizonDays']} days")
        print(f"   Total lessons: {plan['totalLessons']}")
        print(f"   Weak focus: {', '.join(plan['weakFocus'])}")
        print(f"   Days: {len(plan['days'])}")
        print(f"\n   First day breakdown:")
        day0 = plan["days"][0]
        print(f"     Date: {day0['date']}")
        print(f"     Slots: {len(day0['slots'])}")
        for slot in day0["slots"]:
            print(f"       {slot['slotKind']}: {len(slot['lessons'])} lessons")


if __name__ == "__main__":
    asyncio.run(main())
