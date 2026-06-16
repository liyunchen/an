"""Plan quality evaluator.

This is how we *validate AI planning quality* objectively instead of by vibes.
Each check returns a 0..1 sub-score plus human-readable findings. The aggregate
is a weighted average. Use it in two ways:
  - regression gate: assert overall >= threshold in tests
  - A/B: compare rule-only vs LLM-enriched, or DeepSeek vs Claude prompts
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .knowledge import KP_INDEX
from .models import LessonKind, Module, StudyPlan, UserProfile


@dataclass
class CheckResult:
    name: str
    score: float          # 0..1
    weight: float
    findings: list[str] = field(default_factory=list)


@dataclass
class EvaluationReport:
    checks: list[CheckResult]

    @property
    def overall(self) -> float:
        tw = sum(c.weight for c in self.checks)
        if tw == 0:
            return 0.0
        return sum(c.score * c.weight for c in self.checks) / tw

    def as_dict(self) -> dict:
        return {
            "overall": round(self.overall, 3),
            "checks": [
                {
                    "name": c.name,
                    "score": round(c.score, 3),
                    "weight": c.weight,
                    "findings": c.findings,
                }
                for c in self.checks
            ],
        }


class PlanEvaluator:
    def evaluate(self, profile: UserProfile, plan: StudyPlan) -> EvaluationReport:
        checks = [
            self._check_prerequisites(plan),
            self._check_time_budget(profile, plan),
            self._check_weakness_coverage(profile, plan),
            self._check_spaced_review(plan),
            self._check_learn_review_balance(plan),
            self._check_fragment_fit(plan),
        ]
        return EvaluationReport(checks=checks)

    # ---- 1. prerequisites never appear after their dependents (per learning order)

    def _check_prerequisites(self, plan: StudyPlan) -> CheckResult:
        first_seen: dict[str, int] = {}
        order = 0
        violations: list[str] = []
        for d in plan.days:
            for s in d.slots:
                for l in s.lessons:
                    if l.kind in (LessonKind.LEARN, LessonKind.WEAKNESS):
                        kp = KP_INDEX[l.kp_id]
                        for pre in kp.prerequisites:
                            if pre in first_seen and first_seen[pre] > order:
                                violations.append(f"{kp.id} 在其前置 {pre} 之前出现")
                        first_seen.setdefault(l.kp_id, order)
                        order += 1
        score = 1.0 if not violations else max(0.0, 1.0 - 0.2 * len(violations))
        return CheckResult(
            "前置依赖", score, weight=2.0,
            findings=violations or ["所有前置知识点都先于其依赖出现"],
        )

    # ---- 2. no slot is overloaded beyond its minute budget

    def _check_time_budget(self, profile: UserProfile, plan: StudyPlan) -> CheckResult:
        overloaded = 0
        total_slots = 0
        for d in plan.days:
            for s in d.slots:
                total_slots += 1
                if s.total_minutes > s.slot.duration_minutes:
                    overloaded += 1
        if total_slots == 0:
            return CheckResult("时间预算", 0.0, 2.0, ["规划为空，没有任何时段被安排"])
        score = 1.0 - (overloaded / total_slots)
        findings = (
            [f"{overloaded}/{total_slots} 个时段超出可用时长"]
            if overloaded else [f"全部 {total_slots} 个时段都在时间预算内"]
        )
        return CheckResult("时间预算", score, 2.0, findings)

    # ---- 3. weak modules get disproportionate attention

    def _check_weakness_coverage(self, profile: UserProfile, plan: StudyPlan) -> CheckResult:
        weak = set(profile.diagnostic.weakest_modules)
        if not weak:
            return CheckResult("薄弱覆盖", 1.0, 1.5, ["无明确薄弱模块，跳过该项"])
        counts: dict[Module, int] = {}
        total = 0
        for d in plan.days:
            for s in d.slots:
                for l in s.lessons:
                    counts[l.module] = counts.get(l.module, 0) + 1
                    total += 1
        if total == 0:
            return CheckResult("薄弱覆盖", 0.0, 1.5, ["规划为空"])
        weak_share = sum(counts.get(m, 0) for m in weak) / total
        # Expect weak modules to take more than their proportional share.
        fair_share = len(weak) / len(Module)
        score = min(1.0, weak_share / fair_share) if fair_share else 1.0
        findings = [
            f"薄弱模块占比 {weak_share:.0%}（均分基准 {fair_share:.0%}）：" +
            "、".join(f"{m.value}×{counts.get(m,0)}" for m in weak)
        ]
        return CheckResult("薄弱覆盖", score, 1.5, findings)

    # ---- 4. newly learned points actually get reviewed later

    def _check_spaced_review(self, plan: StudyPlan) -> CheckResult:
        # Track the day-offset each point was first learned, so we only hold
        # the plan accountable for reviewing points that had a real chance to
        # be reviewed inside the horizon (first interval is 1 day).
        learned_on: dict[str, int] = {}
        reviewed: set[str] = set()
        for offset, d in enumerate(plan.days):
            for s in d.slots:
                for l in s.lessons:
                    if l.kind in (LessonKind.LEARN, LessonKind.WEAKNESS):
                        learned_on.setdefault(l.kp_id, offset)
                    elif l.kind == LessonKind.REVIEW:
                        reviewed.add(l.kp_id)
        if not learned_on:
            return CheckResult("间隔复习", 0.5, 1.5, ["本期没有新学知识点"])
        last_offset = plan.horizon_days - 1
        # Reviewable = learned at least 1 day before the horizon ends.
        reviewable = {kp for kp, off in learned_on.items() if off < last_offset}
        if not reviewable:
            return CheckResult("间隔复习", 0.5, 1.5, ["新学知识点均在最后一天，无复习窗口"])
        covered = len(reviewable & reviewed) / len(reviewable)
        findings = [
            f"{len(reviewable & reviewed)}/{len(reviewable)} 个有复习窗口的新学点已安排复习"
            f"（另有 {len(learned_on) - len(reviewable)} 个学于末日，不计入）"
        ]
        return CheckResult("间隔复习", covered, 1.5, findings)

    # ---- 5. healthy ratio of new content vs review (not all-new, not all-review)

    def _check_learn_review_balance(self, plan: StudyPlan) -> CheckResult:
        learn = review = 0
        for d in plan.days:
            for s in d.slots:
                for l in s.lessons:
                    if l.kind in (LessonKind.LEARN, LessonKind.WEAKNESS, LessonKind.PRACTICE):
                        learn += 1
                    elif l.kind == LessonKind.REVIEW:
                        review += 1
        total = learn + review
        if total == 0:
            return CheckResult("学复配比", 0.0, 1.0, ["规划为空"])
        review_ratio = review / total
        # Sweet spot for a spaced-repetition sprint: each new point is reviewed
        # ~twice within the horizon, so a healthy review share sits higher than
        # a naive intuition would suggest. Score peaks across 25%-50%.
        if 0.25 <= review_ratio <= 0.50:
            score = 1.0
        elif review_ratio < 0.25:
            score = review_ratio / 0.25
        else:
            score = max(0.0, 1.0 - (review_ratio - 0.50) / 0.30)
        return CheckResult(
            "学复配比", score, 1.0,
            [f"新学/练习 {learn}，复习 {review}，复习占比 {review_ratio:.0%}（理想 25%-50%）"],
        )

    # ---- 6. lessons fit fragmented attention (each lesson <= ~7 min)

    def _check_fragment_fit(self, plan: StudyPlan) -> CheckResult:
        too_long = 0
        total = 0
        for d in plan.days:
            for s in d.slots:
                for l in s.lessons:
                    total += 1
                    if l.estimated_minutes > 7:
                        too_long += 1
        if total == 0:
            return CheckResult("碎片适配", 0.0, 1.0, ["规划为空"])
        score = 1.0 - (too_long / total)
        findings = (
            [f"{too_long}/{total} 个关卡超过 7 分钟，不利于碎片化"]
            if too_long else [f"全部 {total} 个关卡都≤7分钟，适合碎片场景"]
        )
        return CheckResult("碎片适配", score, 1.0, findings)
