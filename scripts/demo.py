"""End-to-end demo: build a realistic in-service candidate, generate a 7-day
plan, render it, then score it with the evaluator.

Run:
    python -m scripts.demo                 # uses LLM_PROVIDER from env (default mock)
    LLM_PROVIDER=deepseek python -m scripts.demo
"""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import date, time, timedelta

# Windows consoles default to GBK and choke on emoji/rich output. Force UTF-8.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ai_planner.evaluator import PlanEvaluator
from ai_planner.llm import get_client
from ai_planner.models import (
    DiagnosticResult,
    Module,
    SlotKind,
    StudyPlan,
    TimeSlot,
    UserProfile,
)
from ai_planner.planner import HybridPlanner

console = Console()


def build_sample_profile() -> UserProfile:
    """A typical in-service candidate: weak in 数量关系 & 判断推理,
    three fragmented slots a day, exam in ~45 days."""
    diagnostic = DiagnosticResult(
        module_scores={
            Module.YANYU: 0.68,
            Module.SHULIANG: 0.32,     # weak
            Module.PANDUAN: 0.45,      # weak
            Module.ZILIAO: 0.70,
            Module.CHANGSHI: 0.55,
        },
        weakest_modules=[Module.SHULIANG, Module.PANDUAN],
        estimated_baseline=0.54,
    )
    return UserProfile(
        user_id="user_demo_001",
        exam_type="国考行测",
        exam_date=date.today() + timedelta(days=45),
        time_slots=[
            TimeSlot(kind=SlotKind.MORNING_COMMUTE, start=time(8, 0), duration_minutes=20,
                     days_of_week=[0, 1, 2, 3, 4]),
            TimeSlot(kind=SlotKind.LUNCH_BREAK, start=time(12, 30), duration_minutes=20,
                     days_of_week=[0, 1, 2, 3, 4]),
            TimeSlot(kind=SlotKind.EVENING_FOCUS, start=time(21, 0), duration_minutes=30,
                     days_of_week=[0, 1, 2, 3, 4, 5, 6]),
        ],
        diagnostic=diagnostic,
        target_score=75.0,
        motivation_note="工作三年想上岸换个稳定生活，时间很碎，主要靠通勤和午休。",
    )


def render_plan(plan: StudyPlan) -> None:
    console.print(Panel.fit(
        f"[bold]用户[/bold] {plan.user_id}  |  [bold]周期[/bold] {plan.horizon_days} 天  |  "
        f"[bold]总关卡[/bold] {plan.total_lessons}  |  "
        f"[bold]薄弱聚焦[/bold] {'、'.join(m.value for m in plan.weak_focus)}",
        title="📋 备考规划概览", border_style="cyan",
    ))
    if plan.summary:
        console.print(Panel(plan.summary, title="🤖 AI 规划寄语", border_style="green"))

    for d in plan.days:
        if d.total_lessons == 0:
            continue
        weekday = "一二三四五六日"[d.day.weekday()]
        table = Table(
            title=f"{d.day.isoformat()} 周{weekday}  ·  {d.total_lessons} 关 / {d.total_minutes} 分钟",
            show_lines=False, title_style="bold yellow",
        )
        table.add_column("时段", style="magenta", no_wrap=True)
        table.add_column("关卡", style="white")
        table.add_column("模块", style="cyan", no_wrap=True)
        table.add_column("类型", no_wrap=True)
        table.add_column("时长", justify="right")
        kind_label = {
            "learn": "新学", "practice": "练习", "review": "复习",
            "weakness": "补弱", "mock": "小测",
        }
        slot_label = {
            "morning_commute": "早通勤", "lunch_break": "午休",
            "evening_commute": "晚通勤", "evening_focus": "晚自习", "fragment": "碎片",
        }
        for sa in d.slots:
            for i, l in enumerate(sa.lessons):
                table.add_row(
                    slot_label.get(sa.slot.kind.value, sa.slot.kind.value) if i == 0 else "",
                    f"{l.title}\n[dim]{l.rationale}[/dim]" if l.rationale else l.title,
                    l.module.value,
                    kind_label.get(l.kind.value, l.kind.value),
                    f"{l.estimated_minutes}′",
                )
        console.print(table)


def render_evaluation(profile: UserProfile, plan: StudyPlan) -> None:
    report = PlanEvaluator().evaluate(profile, plan)
    table = Table(title="🔍 规划质量评估", title_style="bold red")
    table.add_column("检查项", style="bold")
    table.add_column("得分", justify="right")
    table.add_column("权重", justify="right")
    table.add_column("说明", style="dim")
    for c in report.checks:
        color = "green" if c.score >= 0.8 else "yellow" if c.score >= 0.6 else "red"
        table.add_row(c.name, f"[{color}]{c.score:.2f}[/{color}]", f"{c.weight}",
                      "；".join(c.findings))
    console.print(table)
    overall = report.overall
    color = "green" if overall >= 0.8 else "yellow" if overall >= 0.6 else "red"
    console.print(Panel.fit(
        f"[bold {color}]综合质量分：{overall:.2f} / 1.00[/bold {color}]",
        border_style=color,
    ))


async def main() -> None:
    load_dotenv()
    provider = os.getenv("LLM_PROVIDER", "mock")
    console.print(f"[dim]LLM provider: {provider}[/dim]\n")

    profile = build_sample_profile()
    console.print(Panel.fit(
        f"在职考生画像：{profile.motivation_note}\n"
        f"距考试 {profile.days_until_exam} 天，每日可学 {profile.daily_minutes} 分钟，"
        f"基线正确率 {profile.diagnostic.estimated_baseline:.0%}",
        title="👤 输入", border_style="blue",
    ))

    planner = HybridPlanner(llm=get_client(provider))
    plan = await planner.generate(profile, horizon_days=7, enrich=True)

    render_plan(plan)
    render_evaluation(profile, plan)


if __name__ == "__main__":
    asyncio.run(main())
