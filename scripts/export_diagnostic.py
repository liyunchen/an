"""Export the diagnostic question bank as JSON for the Android client.

Output shape stays minimal — Android does its own scoring (mirror of
score_diagnostic) so it can run fully offline. Field names are camelCase to
match the rest of the export contract.

Run:
    PYTHONIOENCODING=utf-8 python -m scripts.export_diagnostic
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from ai_planner.diagnostic import DIAGNOSTIC_QUESTIONS, _DIFFICULTY_WEIGHT
from ai_planner.models import Difficulty

DEFAULT_OUT = Path("android_app/app/src/main/assets/diagnostic_questions.json")


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        # Mirror the difficulty weights so Kotlin scoring stays in lockstep.
        "difficultyWeights": {
            "1": _DIFFICULTY_WEIGHT[Difficulty.EASY],
            "2": _DIFFICULTY_WEIGHT[Difficulty.MEDIUM],
            "3": _DIFFICULTY_WEIGHT[Difficulty.HARD],
        },
        "questions": [
            {
                "id": q.id,
                "module": q.module.value,
                "difficulty": q.difficulty.value,
                "prompt": q.prompt,
                "options": list(q.options),
                "answerIndex": q.answer_index,
            }
            for q in DIAGNOSTIC_QUESTIONS
        ],
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(DIAGNOSTIC_QUESTIONS)} questions -> {out}")


if __name__ == "__main__":
    main()
