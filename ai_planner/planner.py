"""Hybrid planner: deterministic rule engine + LLM copy enrichment.

Pipeline:
  1. score_knowledge_points  -> priority = f(exam_weight, user weakness, difficulty)
  2. topological_order        -> respect prerequisites
  3. schedule_into_slots      -> pack lessons into the user's daily TimeSlots,
                                 matching lesson kind to slot character, and
                                 injecting spaced-repetition REVIEW lessons.
  4. enrich_with_llm          -> titles, rationale, weekly summary (optional).

Steps 1-3 are pure, synchronous, unit-testable. Step 4 is async and best-effort:
if the LLM fails, we fall back to template copy and the plan is still valid.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from .knowledge import KNOWLEDGE_GRAPH, KP_INDEX
from .llm import LLMClient, MockClient
from .models import (
    DayPlan,
    Difficulty,
    KnowledgePoint,
    Lesson,
    LessonKind,
    Module,
    SlotAssignment,
    SlotKind,
    StudyPlan,
    TimeSlot,
    UserProfile,
)
from .prompts import (
    LESSON_ENRICH_SYSTEM,
    PLAN_SUMMARY_SYSTEM,
    build_lesson_enrich_prompt,
    build_summary_prompt,
)

# Which lesson kinds suit which slot. Drives content placement.
SLOT_AFFINITY: dict[SlotKind, list[LessonKind]] = {
    SlotKind.MORNING_COMMUTE: [LessonKind.REVIEW, LessonKind.PRACTICE],   # warm up, low risk
    SlotKind.LUNCH_BREAK: [LessonKind.LEARN, LessonKind.PRACTICE],        # prime time, new content
    SlotKind.EVENING_COMMUTE: [LessonKind.REVIEW, LessonKind.WEAKNESS],   # consolidate
    SlotKind.EVENING_FOCUS: [LessonKind.LEARN, LessonKind.WEAKNESS, LessonKind.MOCK],
    SlotKind.FRAGMENT: [LessonKind.REVIEW, LessonKind.PRACTICE],          # single quick drill
}

# Spaced-repetition intervals (days) after first learning a point.
REVIEW_INTERVALS = [1, 3, 7]


class HybridPlanner:
    def __init__(self, llm: LLMClient | None = None, *, graph: list[KnowledgePoint] | None = None):
        self.llm = llm or MockClient()
        self.graph = graph or KNOWLEDGE_GRAPH

    # ------------------------------------------------------------ public API

    async def generate(
        self, profile: UserProfile, *, horizon_days: int = 7, enrich: bool = True
    ) -> StudyPlan:
        ordered_kps = self._ordered_knowledge_points(profile)
        days = self._schedule(profile, ordered_kps, horizon_days)
        plan = StudyPlan(
            user_id=profile.user_id,
            generated_for=date.today(),
            horizon_days=horizon_days,
            days=days,
            weak_focus=profile.diagnostic.weakest_modules,
        )
        if enrich:
            await self._enrich(profile, plan)
        return plan

    # ------------------------------------------------------------ step 1: scoring

    def _weakness_factor(self, profile: UserProfile, module: Module) -> float:
        """Lower module accuracy -> higher factor. Range ~[1.0, 4.0].

        Strong signal on purpose: a candidate's weak areas should dominate the
        early schedule even when those areas are the hardest to learn.
        """
        acc = profile.diagnostic.module_scores.get(module, 0.5)
        return 1.0 + 3.0 * (1.0 - acc)

    def _priority(self, profile: UserProfile, kp: KnowledgePoint) -> float:
        """Higher = study sooner. Weak high-frequency points float to the top."""
        weakness = self._weakness_factor(profile, kp.module)
        # Difficulty only breaks ties (tiny nudge toward easier-first for
        # momentum). It must never outweigh weakness — a hard weak point still
        # needs to come before an easy strong one.
        difficulty_penalty = 1.0 + 0.05 * (kp.difficulty.value - 1)
        return (kp.exam_weight * weakness) / difficulty_penalty

    def _ordered_knowledge_points(self, profile: UserProfile) -> list[KnowledgePoint]:
        """Priority sort, then stable topological pass so prerequisites lead."""
        scored = sorted(
            self.graph,
            key=lambda kp: self._priority(profile, kp),
            reverse=True,
        )
        return self._topological_stable(scored)

    def _topological_stable(self, kps: list[KnowledgePoint]) -> list[KnowledgePoint]:
        """Reorder so every prerequisite appears before its dependents,
        while preserving the priority order as much as possible (Kahn's
        algorithm seeded by the incoming priority sequence)."""
        order_index = {kp.id: i for i, kp in enumerate(kps)}
        present = set(order_index)
        # indegree counts only prerequisites that are in our set.
        indegree: dict[str, int] = {}
        dependents: dict[str, list[str]] = defaultdict(list)
        for kp in kps:
            prereqs = [p for p in kp.prerequisites if p in present]
            indegree[kp.id] = len(prereqs)
            for p in prereqs:
                dependents[p].append(kp.id)

        # Ready set ordered by original priority.
        ready = sorted([k for k, d in indegree.items() if d == 0], key=lambda k: order_index[k])
        result: list[KnowledgePoint] = []
        while ready:
            cur = ready.pop(0)
            result.append(KP_INDEX[cur])
            newly_ready = []
            for dep in dependents[cur]:
                indegree[dep] -= 1
                if indegree[dep] == 0:
                    newly_ready.append(dep)
            # keep priority order in the ready queue
            ready = sorted(ready + newly_ready, key=lambda k: order_index[k])
        # Safety: if a cycle ever sneaks in, append leftovers in priority order.
        if len(result) < len(kps):
            seen = {kp.id for kp in result}
            result += [kp for kp in kps if kp.id not in seen]
        return result

    # ------------------------------------------------------------ step 2/3: scheduling

    def _usable_minutes(self, slot: TimeSlot) -> int:
        """Minute budget for a slot, leaving a little breathing room."""
        return max(1, int(slot.duration_minutes * 0.9))

    def _make_lesson(self, kp: KnowledgePoint, kind: LessonKind, day: date, seq: int) -> Lesson:
        # Fewer questions for harder points to keep the 5-min budget.
        qcount = 5 if kp.difficulty == Difficulty.EASY else 4 if kp.difficulty == Difficulty.MEDIUM else 3
        if kind == LessonKind.REVIEW:
            qcount = max(2, qcount - 1)
        return Lesson(
            lesson_id=f"{day.isoformat()}::{kp.id}::{kind.value}::{seq}",
            kp_id=kp.id,
            module=kp.module,
            kind=kind,
            title=f"{kp.name}",  # placeholder, LLM may overwrite
            estimated_minutes=min(kp.estimated_minutes, 7),
            question_count=qcount,
            difficulty=kp.difficulty,
            rationale="",
        )

    def _schedule(
        self, profile: UserProfile, ordered_kps: list[KnowledgePoint], horizon_days: int
    ) -> list[DayPlan]:
        start = date.today()
        # Queue of new KPs to introduce, in priority/topo order.
        learn_queue = list(ordered_kps)
        # review_schedule[day_offset] -> list of kp_ids due for review
        review_schedule: dict[int, list[str]] = defaultdict(list)
        days: list[DayPlan] = []

        # Pace new-content introduction across the *full* runway to the exam,
        # not just this view window. Front-loading every concept into week one
        # generates more reviews than the daily minutes can service, starving
        # spaced repetition. Spreading new points leaves room to reinforce.
        runway = max(profile.days_until_exam, horizon_days, 1)
        # Leave the last ~20% of the runway for pure consolidation (no new content).
        learn_days = max(1, int(runway * 0.8))
        daily_new_cap = max(2, -(-len(learn_queue) // learn_days))  # ceil div

        # Reviews that became due but couldn't be placed yesterday. Spaced
        # repetition is time-sensitive, so we carry them forward rather than
        # drop them — an overdue review is far better than a skipped one.
        carryover_reviews: list[str] = []

        # Points already introduced — the pool we draw PRACTICE from to fill
        # leftover capacity once new content is capped and reviews are done.
        learned_pool: list[str] = []
        practice_counts: dict[str, int] = {}

        for offset in range(horizon_days):
            cur_day = start + timedelta(days=offset)
            dow = cur_day.weekday()
            day_slots = [s for s in profile.time_slots if dow in s.days_of_week]
            assignments: list[SlotAssignment] = []
            seq = 0
            new_today = 0  # new KPs introduced this day (capped)

            # Carried-over reviews first (most overdue), then today's due ones.
            due_reviews = carryover_reviews + list(review_schedule.get(offset, []))
            carryover_reviews = []

            for slot in sorted(day_slots, key=lambda s: s.start):
                budget = self._usable_minutes(slot)
                used = 0
                lessons: list[Lesson] = []
                affinities = SLOT_AFFINITY[slot.kind]
                # Reserve up to ~35% of every slot's minutes for due reviews so
                # spaced repetition always has a home, without letting review
                # crowd out new-content progress over a multi-week runway.
                # Affinity still decides what *new* content a slot prefers.
                review_minute_quota = int(budget * 0.35)
                review_used = 0

                def _fits(kp: KnowledgePoint) -> bool:
                    return used + min(kp.estimated_minutes, 7) <= budget

                while True:
                    placed = False
                    # 1) Place due reviews until this slot's review-minute quota is hit.
                    if due_reviews and review_used < review_minute_quota:
                        kp = KP_INDEX[due_reviews[0]]
                        if _fits(kp):
                            due_reviews.pop(0)
                            lesson = self._make_lesson(kp, LessonKind.REVIEW, cur_day, seq)
                            lessons.append(lesson)
                            used += lesson.estimated_minutes
                            review_used += lesson.estimated_minutes
                            seq += 1
                            placed = True
                    # 2) Introduce / practice a new KP (respecting daily cap).
                    if not placed and learn_queue and new_today < daily_new_cap:
                        kp = learn_queue[0]
                        if _fits(kp):
                            learn_queue.pop(0)
                            kind = (
                                LessonKind.WEAKNESS
                                if kp.module in profile.diagnostic.weakest_modules
                                and LessonKind.WEAKNESS in affinities
                                else LessonKind.LEARN
                                if LessonKind.LEARN in affinities
                                else LessonKind.PRACTICE
                            )
                            lesson = self._make_lesson(kp, kind, cur_day, seq)
                            lessons.append(lesson)
                            used += lesson.estimated_minutes
                            seq += 1
                            new_today += 1
                            placed = True
                            learned_pool.append(kp.id)
                            # Register spaced reviews for this newly-learned KP.
                            for iv in REVIEW_INTERVALS:
                                if offset + iv < horizon_days:
                                    review_schedule[offset + iv].append(kp.id)
                    # 3) Fill any remaining minutes with outstanding reviews,
                    #    even past the quota (better than wasting the slot).
                    if not placed and due_reviews:
                        kp = KP_INDEX[due_reviews[0]]
                        if _fits(kp):
                            due_reviews.pop(0)
                            lesson = self._make_lesson(kp, LessonKind.REVIEW, cur_day, seq)
                            lessons.append(lesson)
                            used += lesson.estimated_minutes
                            seq += 1
                            placed = True
                    # 4) Still room? Drill an already-learned point as PRACTICE so
                    #    the carved-out time is never wasted. Prefer weak-module
                    #    points (and least-practiced within them) so leftover
                    #    capacity reinforces weaknesses rather than spreading flat.
                    if not placed and learned_pool:
                        weak = profile.diagnostic.weakest_modules
                        candidates = sorted(
                            set(learned_pool),
                            key=lambda kid: (
                                0 if KP_INDEX[kid].module in weak else 1,  # weak first
                                practice_counts.get(kid, 0),                # least drilled
                            ),
                        )
                        for kid in candidates:
                            cand = KP_INDEX[kid]
                            if _fits(cand):
                                lesson = self._make_lesson(cand, LessonKind.PRACTICE, cur_day, seq)
                                lessons.append(lesson)
                                used += lesson.estimated_minutes
                                seq += 1
                                practice_counts[kid] = practice_counts.get(kid, 0) + 1
                                placed = True
                                break

                    if not placed:
                        break

                if lessons:
                    assignments.append(SlotAssignment(slot=slot, lessons=lessons))

            # Any reviews still unplaced roll into the next day.
            carryover_reviews = due_reviews
            days.append(DayPlan(day=cur_day, slots=assignments))

        return days

    # ------------------------------------------------------------ step 4: LLM enrichment

    async def _enrich(self, profile: UserProfile, plan: StudyPlan) -> None:
        # Collect all lessons across the plan.
        all_lessons = [l for d in plan.days for s in d.slots for l in s.lessons]
        if not all_lessons:
            return

        stubs = [
            {
                "lesson_id": l.lesson_id,
                "module": l.module.value,
                "kp_name": KP_INDEX[l.kp_id].name,
                "kind": l.kind.value,
            }
            for l in all_lessons
        ]

        # 4a. Lesson copy (best-effort).
        try:
            res = await self.llm.complete_json(
                LESSON_ENRICH_SYSTEM, build_lesson_enrich_prompt(stubs), temperature=0.5
            )
            copy_by_id = {item["lesson_id"]: item for item in res.get("lessons", [])}
            for l in all_lessons:
                c = copy_by_id.get(l.lesson_id)
                if c:
                    l.title = c.get("title", l.title) or l.title
                    l.rationale = c.get("rationale", l.rationale) or l.rationale
        except Exception:
            pass  # keep template titles; plan stays valid

        # 4b. Weekly summary (best-effort).
        try:
            res = await self.llm.complete_json(
                PLAN_SUMMARY_SYSTEM, build_summary_prompt(profile, plan), temperature=0.6
            )
            plan.summary = res.get("summary", "") or plan.summary
        except Exception:
            pass
