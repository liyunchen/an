"""Regression tests that lock in plan quality.

These run the *deterministic* path (no LLM enrichment) so they're fast, free,
and reproducible. The evaluator is our oracle: every generated plan must clear
quality thresholds across a spread of realistic profiles. If a future tuning
change regresses scheduling, these fail.

Run:  pytest -q
"""
from __future__ import annotations

from datetime import date, time, timedelta

import pytest

from ai_planner.evaluator import PlanEvaluator
from ai_planner.knowledge import KNOWLEDGE_GRAPH, KP_INDEX
from ai_planner.models import (
    DiagnosticResult,
    Module,
    SlotKind,
    TimeSlot,
    UserProfile,
)
from ai_planner.planner import HybridPlanner


# ---------------------------------------------------------------- fixtures


def _profile(
    *,
    days_to_exam: int,
    slots: list[TimeSlot],
    weak: list[Module],
    scores: dict[Module, float] | None = None,
) -> UserProfile:
    base = {m: 0.6 for m in Module}
    if scores:
        base.update(scores)
    for m in weak:
        base.setdefault(m, 0.35)
    return UserProfile(
        user_id="t",
        exam_date=date.today() + timedelta(days=days_to_exam),
        time_slots=slots,
        diagnostic=DiagnosticResult(
            module_scores=base,
            weakest_modules=weak,
            estimated_baseline=sum(base.values()) / len(base),
        ),
    )


# Three personas an in-service candidate might actually have.
PROFILES = {
    "commuter_45d": _profile(
        days_to_exam=45,
        slots=[
            TimeSlot(kind=SlotKind.MORNING_COMMUTE, start=time(8, 0), duration_minutes=20,
                     days_of_week=[0, 1, 2, 3, 4]),
            TimeSlot(kind=SlotKind.LUNCH_BREAK, start=time(12, 30), duration_minutes=20,
                     days_of_week=[0, 1, 2, 3, 4]),
            TimeSlot(kind=SlotKind.EVENING_FOCUS, start=time(21, 0), duration_minutes=30),
        ],
        weak=[Module.SHULIANG, Module.PANDUAN],
    ),
    "fragment_only_30d": _profile(
        days_to_exam=30,
        slots=[
            TimeSlot(kind=SlotKind.FRAGMENT, start=time(10, 0), duration_minutes=10),
            TimeSlot(kind=SlotKind.FRAGMENT, start=time(15, 0), duration_minutes=10),
            TimeSlot(kind=SlotKind.LUNCH_BREAK, start=time(12, 30), duration_minutes=15),
        ],
        weak=[Module.ZILIAO],
    ),
    "heavy_weekend_90d": _profile(
        days_to_exam=90,
        slots=[
            TimeSlot(kind=SlotKind.EVENING_FOCUS, start=time(20, 0), duration_minutes=40,
                     days_of_week=[5, 6]),
            TimeSlot(kind=SlotKind.MORNING_COMMUTE, start=time(7, 30), duration_minutes=15,
                     days_of_week=[0, 1, 2, 3, 4]),
        ],
        weak=[Module.YANYU, Module.CHANGSHI],
    ),
}


@pytest.fixture
def planner() -> HybridPlanner:
    return HybridPlanner()  # MockClient, enrich disabled in tests


# ---------------------------------------------------------------- tests


@pytest.mark.parametrize("name", list(PROFILES))
async def test_overall_quality_threshold(planner: HybridPlanner, name: str):
    profile = PROFILES[name]
    plan = await planner.generate(profile, horizon_days=7, enrich=False)
    report = PlanEvaluator().evaluate(profile, plan)
    assert report.overall >= 0.85, (
        f"[{name}] overall {report.overall:.2f} below 0.85\n"
        + "\n".join(f"  {c.name}={c.score:.2f}: {c.findings}" for c in report.checks)
    )


@pytest.mark.parametrize("name", list(PROFILES))
async def test_no_slot_overflow(planner: HybridPlanner, name: str):
    profile = PROFILES[name]
    plan = await planner.generate(profile, horizon_days=7, enrich=False)
    for d in plan.days:
        for s in d.slots:
            assert s.total_minutes <= s.slot.duration_minutes, (
                f"[{name}] {d.day} slot {s.slot.kind} overflowed: "
                f"{s.total_minutes} > {s.slot.duration_minutes}"
            )


@pytest.mark.parametrize("name", list(PROFILES))
async def test_prerequisites_respected(planner: HybridPlanner, name: str):
    profile = PROFILES[name]
    plan = await planner.generate(profile, horizon_days=7, enrich=False)
    first_learn_order: dict[str, int] = {}
    order = 0
    for d in plan.days:
        for s in d.slots:
            for l in s.lessons:
                if l.kp_id not in first_learn_order:
                    first_learn_order[l.kp_id] = order
                    order += 1
    for kp_id, idx in first_learn_order.items():
        for pre in KP_INDEX[kp_id].prerequisites:
            if pre in first_learn_order:
                assert first_learn_order[pre] <= idx, (
                    f"[{name}] {kp_id} appears before prerequisite {pre}"
                )


@pytest.mark.parametrize("name", list(PROFILES))
async def test_weak_modules_get_priority(planner: HybridPlanner, name: str):
    profile = PROFILES[name]
    plan = await planner.generate(profile, horizon_days=7, enrich=False)
    weak = set(profile.diagnostic.weakest_modules)
    counts: dict[Module, int] = {}
    total = 0
    for d in plan.days:
        for s in d.slots:
            for l in s.lessons:
                counts[l.module] = counts.get(l.module, 0) + 1
                total += 1
    weak_share = sum(counts.get(m, 0) for m in weak) / total
    fair_share = len(weak) / len(Module)
    assert weak_share >= fair_share, (
        f"[{name}] weak share {weak_share:.0%} below fair {fair_share:.0%}"
    )


async def test_lessons_fit_fragment_window(planner: HybridPlanner):
    profile = PROFILES["commuter_45d"]
    plan = await planner.generate(profile, horizon_days=7, enrich=False)
    for d in plan.days:
        for s in d.slots:
            for l in s.lessons:
                assert l.estimated_minutes <= 7


async def test_plan_is_nonempty_and_deterministic(planner: HybridPlanner):
    profile = PROFILES["commuter_45d"]
    p1 = await planner.generate(profile, horizon_days=7, enrich=False)
    p2 = await planner.generate(profile, horizon_days=7, enrich=False)
    assert p1.total_lessons > 0
    # Deterministic: same input -> same lesson sequence.
    ids1 = [l.lesson_id for d in p1.days for s in d.slots for l in s.lessons]
    ids2 = [l.lesson_id for d in p2.days for s in d.slots for l in s.lessons]
    assert ids1 == ids2


def test_knowledge_graph_integrity():
    """Every prerequisite must reference an existing KP, and no cycles."""
    ids = {kp.id for kp in KNOWLEDGE_GRAPH}
    for kp in KNOWLEDGE_GRAPH:
        for pre in kp.prerequisites:
            assert pre in ids, f"{kp.id} references unknown prerequisite {pre}"

    # cycle check via DFS
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {kp.id: WHITE for kp in KNOWLEDGE_GRAPH}

    def visit(node: str) -> None:
        color[node] = GRAY
        for nxt in KP_INDEX[node].prerequisites:
            if color[nxt] == GRAY:
                raise AssertionError(f"cycle through {node} -> {nxt}")
            if color[nxt] == WHITE:
                visit(nxt)
        color[node] = BLACK

    for kp in KNOWLEDGE_GRAPH:
        if color[kp.id] == WHITE:
            visit(kp.id)
