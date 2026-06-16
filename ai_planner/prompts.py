"""Prompt templates.

Division of labor (this is the whole design philosophy):
  RULE ENGINE  -> *what* to study, *when*, *in what order* (deterministic, testable)
  LLM          -> *how to say it*: motivating titles, per-lesson rationale, the
                  weekly pep-talk summary. Personalized by the user's note + weak areas.

Keeping the LLM out of the scheduling decision means:
  - plans are reproducible and verifiable
  - a bad/slow LLM degrades copy, never correctness
  - token cost is bounded (we send compact lesson stubs, not the whole graph)
"""
from __future__ import annotations

import json

from .models import StudyPlan, UserProfile

PLAN_SUMMARY_SYSTEM = """你是一位资深公考行测备考规划师，服务对象是时间紧张的在职考生。
你的语言风格：务实、鼓励、不打鸡血、不堆砌套话。
你只输出 JSON。"""

LESSON_ENRICH_SYSTEM = """你是公考行测的关卡文案设计师。
为每个学习关卡写一个吸引人的标题（≤12字）和一句行动理由（≤30字），
让在职考生愿意在碎片时间打开。语言口语化、有动力感，禁止空话套话。
你只输出 JSON。"""


def build_summary_prompt(profile: UserProfile, plan: StudyPlan) -> str:
    """User-message for the weekly pep-talk summary."""
    weak = "、".join(m.value for m in plan.weak_focus) or "暂无明显短板"
    payload = {
        "考试类型": profile.exam_type,
        "距考试天数": profile.days_until_exam,
        "每日可学分钟": profile.daily_minutes,
        "薄弱模块": [m.value for m in plan.weak_focus],
        "基线正确率": round(profile.diagnostic.estimated_baseline, 2),
        "本期天数": plan.horizon_days,
        "总关卡数": plan.total_lessons,
        "用户自述": profile.motivation_note or "（无）",
    }
    return (
        "根据下面这位在职考生的情况，写一段 80-120 字的备考规划开场白，"
        "说明本周策略重点（先提分快的、后啃硬骨头），点到薄弱模块，给到信心。\n\n"
        f"考生情况：\n{json.dumps(payload, ensure_ascii=False, indent=2)}\n\n"
        '输出 JSON：{"summary": "..."}'
    )


def build_lesson_enrich_prompt(lesson_stubs: list[dict]) -> str:
    """User-message for batch lesson copywriting.

    `lesson_stubs` carry the marker ENRICH_LESSONS so the MockClient can
    recognize the call. Each stub: {lesson_id, module, kp_name, kind, slot_kind}.
    """
    return (
        "ENRICH_LESSONS\n"
        "为下列关卡分别生成 title 和 rationale。\n"
        "kind 含义：learn=新学, practice=练习, review=复习, weakness=补弱, mock=小测。\n"
        "slot 含义：morning_commute=早通勤, lunch_break=午休, evening_commute=晚通勤, "
        "evening_focus=晚自习, fragment=碎片。\n\n"
        f"关卡列表：\n{json.dumps(lesson_stubs, ensure_ascii=False, indent=2)}\n\n"
        '输出 JSON：{"lessons":[{"lesson_id":"...","title":"...","rationale":"..."}, ...]}'
    )
