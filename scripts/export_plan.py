"""Export a generated plan to JSON for the Android client to consume.

This pins the client/engine contract: the Compose app reads exactly this shape.
The JSON is intentionally flattened a little (slot/lesson fields inlined) so the
Kotlin data classes stay simple.

Run:
    python -m scripts.export_plan                 # -> android_app/app/src/main/assets/sample_plan.json
    python -m scripts.export_plan path/to/out.json
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from ai_planner.knowledge import KP_INDEX
from ai_planner.llm import get_client
from ai_planner.models import StudyPlan
from ai_planner.planner import HybridPlanner
from scripts.demo import build_sample_profile

DEFAULT_OUT = Path("android_app/app/src/main/assets/sample_plan.json")


def plan_to_dict(plan: StudyPlan) -> dict:
    return {
        "userId": plan.user_id,
        "generatedFor": plan.generated_for.isoformat(),
        "horizonDays": plan.horizon_days,
        "summary": plan.summary,
        "weakFocus": [m.value for m in plan.weak_focus],
        "totalLessons": plan.total_lessons,
        "days": [
            {
                "date": d.day.isoformat(),
                "weekday": d.day.weekday(),
                "totalMinutes": d.total_minutes,
                "slots": [
                    {
                        "slotKind": sa.slot.kind.value,
                        "startTime": sa.slot.start.strftime("%H:%M"),
                        "durationMinutes": sa.slot.duration_minutes,
                        "lessons": [
                            {
                                "lessonId": l.lesson_id,
                                "kpId": l.kp_id,
                                "kpName": KP_INDEX[l.kp_id].name,
                                "module": l.module.value,
                                "kind": l.kind.value,
                                "title": l.title,
                                "rationale": l.rationale,
                                "estimatedMinutes": l.estimated_minutes,
                                "questionCount": l.question_count,
                                "difficulty": l.difficulty.value,
                            }
                            for l in sa.lessons
                        ],
                    }
                    for sa in d.slots
                ],
            }
            for d in plan.days
        ],
    }


async def main() -> None:
    load_dotenv()
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)

    profile = build_sample_profile()
    planner = HybridPlanner(llm=get_client())
    plan = await planner.generate(profile, horizon_days=7, enrich=True)

    out.write_text(
        json.dumps(plan_to_dict(plan), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote {plan.total_lessons} lessons across {len(plan.days)} days -> {out}")


if __name__ == "__main__":
    asyncio.run(main())
