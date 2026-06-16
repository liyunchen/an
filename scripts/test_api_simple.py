"""Test the simplified snake_case API."""
from __future__ import annotations

import asyncio
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import httpx

API_BASE = "http://localhost:8001"
API_KEY = "dev_key_2024_mvp"


async def main() -> None:
    payload = {
        "diagnostic_result": {
            "module_scores": {
                "言语理解": 1.0,
                "数量关系": 0.0,
                "判断推理": 0.4545,
                "资料分析": 1.0,
                "常识判断": 0.5263,
            },
            "weakest_modules": ["数量关系", "判断推理", "常识判断"],
            "estimated_baseline": 0.617,
        },
        "available_slots": [
            {"kind": "morning_commute", "start_hour": 7, "start_minute": 30, "duration_minutes": 40},
            {"kind": "lunch_break", "start_hour": 12, "start_minute": 0, "duration_minutes": 30},
            {"kind": "evening_commute", "start_hour": 18, "start_minute": 0, "duration_minutes": 40},
        ],
        "exam_date": "2025-03-15",
        "horizon_days": 7,
    }

    async with httpx.AsyncClient() as client:
        print("🔍 Health check...")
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
        print(f"✅ Plan generated:")
        print(f"   Total lessons: {plan['totalLessons']}")
        print(f"   Weak focus: {', '.join(plan['weakFocus'])}")
        print(f"   Days: {len(plan['days'])}")
        day0 = plan["days"][0]
        print(f"   Day 1: {day0['date']} — {len(day0['slots'])} slots, {sum(len(s['lessons']) for s in day0['slots'])} lessons")


if __name__ == "__main__":
    asyncio.run(main())
