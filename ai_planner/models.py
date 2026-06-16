"""Domain models for the AI study planner.

Design principles:
- A Lesson is the atomic gameplay unit: 3-5 questions, fits a 5-minute slot.
- A KnowledgePoint is a node in the syllabus graph with prerequisites.
- A StudyPlan is a sequence of dated Lessons, packed into the user's TimeSlots.
- Everything is JSON-serializable so it can be cached / persisted / shipped to client.
"""
from __future__ import annotations

from datetime import date, time
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------- Enums


class Module(str, Enum):
    """Top-level 行测 modules."""
    YANYU = "言语理解"
    SHULIANG = "数量关系"
    PANDUAN = "判断推理"
    ZILIAO = "资料分析"
    CHANGSHI = "常识判断"


class Difficulty(int, Enum):
    EASY = 1
    MEDIUM = 2
    HARD = 3


class SlotKind(str, Enum):
    """When in the day a study slot occurs. Drives content selection."""
    MORNING_COMMUTE = "morning_commute"   # short, focused, easy warm-up
    LUNCH_BREAK = "lunch_break"           # medium length, sweet spot for new content
    EVENING_COMMUTE = "evening_commute"   # review-friendly, lower cognitive load
    EVENING_FOCUS = "evening_focus"       # longer block, hard topics
    FRAGMENT = "fragment"                 # < 5 min, single-question drills


class LessonKind(str, Enum):
    LEARN = "learn"           # introduce a new knowledge point
    PRACTICE = "practice"     # drill an already-learned point
    REVIEW = "review"         # spaced-repetition revisit
    MOCK = "mock"             # mini-mock exam across modules
    WEAKNESS = "weakness"     # targeted remediation on a weak area


# ---------------------------------------------------------------- Core entities


class KnowledgePoint(BaseModel):
    """A single teachable concept. Forms the syllabus graph."""
    id: str = Field(..., description="Stable slug, e.g. 'yanyu.cijuxuanci'")
    module: Module
    name: str
    description: str = ""
    difficulty: Difficulty = Difficulty.MEDIUM
    estimated_minutes: int = Field(5, ge=1, le=30, description="Expected lesson length")
    prerequisites: list[str] = Field(default_factory=list, description="KP ids that must come first")
    exam_weight: float = Field(1.0, ge=0, le=10, description="Relative frequency in real exams")
    tags: list[str] = Field(default_factory=list)


class TimeSlot(BaseModel):
    """A recurring window of available study time."""
    kind: SlotKind
    start: time
    duration_minutes: int = Field(..., ge=3, le=180)
    days_of_week: list[int] = Field(
        default_factory=lambda: [0, 1, 2, 3, 4, 5, 6],
        description="0=Monday ... 6=Sunday",
    )

    @field_validator("days_of_week")
    @classmethod
    def _validate_dow(cls, v: list[int]) -> list[int]:
        if not v or any(d < 0 or d > 6 for d in v):
            raise ValueError("days_of_week must be non-empty and within 0..6")
        return sorted(set(v))


class DiagnosticResult(BaseModel):
    """Output of the 10-question entry test."""
    module_scores: dict[Module, float] = Field(
        ..., description="Per-module accuracy 0..1"
    )
    weakest_modules: list[Module] = Field(default_factory=list)
    estimated_baseline: float = Field(0.5, ge=0, le=1, description="Overall accuracy")


class UserProfile(BaseModel):
    """Everything the planner needs about one candidate."""
    user_id: str
    exam_type: str = "国考行测"
    exam_date: date
    time_slots: list[TimeSlot]
    diagnostic: DiagnosticResult
    target_score: Optional[float] = Field(None, ge=0, le=100)
    motivation_note: str = Field(
        "",
        description="Free-text user note: 'I want to switch jobs' / 'first attempt'. Used as LLM context.",
    )

    @property
    def daily_minutes(self) -> int:
        return sum(s.duration_minutes for s in self.time_slots)

    @property
    def days_until_exam(self) -> int:
        return max(0, (self.exam_date - date.today()).days)


# ---------------------------------------------------------------- Plan output


class Lesson(BaseModel):
    """One playable level in the gamified app."""
    lesson_id: str
    kp_id: str
    module: Module
    kind: LessonKind
    title: str
    estimated_minutes: int = Field(5, ge=1, le=30)
    question_count: int = Field(4, ge=1, le=20)
    difficulty: Difficulty = Difficulty.MEDIUM
    rationale: str = Field("", description="Why this lesson, now (shown to user)")


class DayPlan(BaseModel):
    day: date
    slots: list["SlotAssignment"] = Field(default_factory=list)

    @property
    def total_minutes(self) -> int:
        return sum(s.total_minutes for s in self.slots)

    @property
    def total_lessons(self) -> int:
        return sum(len(s.lessons) for s in self.slots)


class SlotAssignment(BaseModel):
    slot: TimeSlot
    lessons: list[Lesson] = Field(default_factory=list)

    @property
    def total_minutes(self) -> int:
        return sum(l.estimated_minutes for l in self.lessons)


class StudyPlan(BaseModel):
    user_id: str
    generated_for: date
    horizon_days: int = Field(7, ge=1, le=90)
    days: list[DayPlan]
    summary: str = Field("", description="LLM-written one-paragraph pep talk + roadmap")
    weak_focus: list[Module] = Field(default_factory=list)

    @property
    def total_lessons(self) -> int:
        return sum(d.total_lessons for d in self.days)


DayPlan.model_rebuild()
