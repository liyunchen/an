"""End-to-end demo: 10-question entry test -> DiagnosticResult -> StudyPlan.

This shows the *real* product input loop: a candidate answers a short calibration
test, the engine scores it deterministically, and the resulting weakness profile
drives the generated plan. Useful as a contract demo for the front-end (the
question payload + scoring rules live entirely on the engine side).

Run:
    PYTHONIOENCODING=utf-8 python -m scripts.demo_diagnostic
"""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import date, time, timedelta

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ai_planner.diagnostic import DIAGNOSTIC_QUESTIONS, score_diagnostic
from ai_planner.evaluator import PlanEvaluator
from ai_planner.llm import get_client
from ai_planner.models import (
    DiagnosticResult,
    Module,
    SlotKind,
    TimeSlot,
    UserProfile,
)
from ai_planner.planner import HybridPlanner

console = Console()


# A simulated candidate's answers — strong in 言语 / 资料, shaky on 数量 / 判断,
# uneven on 常识. This is the kind of profile in-service candidates often have.
SIMULATED_ANSWERS: dict[str, int] = {
    "diag.yanyu.1": 1,        # correct
    "diag.yanyu.2": 0,        # correct
    "diag.shuliang.1": 1,     # WRONG (correct=2)
    "diag.shuliang.2": 0,     # WRONG (correct=1)
    "diag.panduan.1": 0,      # WRONG (correct=2)
    "diag.panduan.2": 2,      # correct
    "diag.ziliao.1": 1,       # correct
    "diag.ziliao.2": 0,       # correct
    "diag.changshi.1": 2,     # correct
    "diag.changshi.2": 1,     # WRONG (correct=2)
}


def render_test(answers: dict[str, int]) -> None:
    """Show what the candidate just answered (for transparency in the demo)."""
    table = Table(title="📝 入门诊断测试 · 10 题", title_style="bold blue", show_lines=False)
    table.add_column("#", style="dim", justify="right")
    table.add_column("模块", style="cyan", no_wrap=True)
    table.add_column("难度", style="magenta", no_wrap=True)
    table.add_column("题目", style="white")
    table.add_column("作答", justify="center")
    diff_label = {1: "易", 2: "中", 3: "难"}
    for i, q in enumerate(DIAGNOSTIC_QUESTIONS, 1):
        chosen = answers.get(q.id)
        ok = chosen == q.answer_index
        mark = f"[green]✓[/green]" if ok else f"[red]✗[/red]"
        chosen_text = q.options[chosen] if chosen is not None else "(未答)"
        table.add_row(
            str(i),
            q.module.value,
            diff_label[q.difficulty.value],
            q.prompt,
            f"{mark} {chosen_text}",
        )
    console.print(table)


def render_diagnostic(result: DiagnosticResult) -> None:
    table = Table(title="🎯 诊断结果", title_style="bold yellow")
    table.add_column("模块", style="cyan", no_wrap=True)
    table.add_column("正确率", justify="right")
    table.add_column("评定", justify="center")
    weak_set = set(result.weakest_modules)
    for m in Module:
        score = result.module_scores[m]
        color = "red" if score < 0.4 else "yellow" if score < 0.7 else "green"
        tag = "[red]薄弱[/red]" if m in weak_set else "[dim]正常[/dim]"
        table.add_row(m.value, f"[{color}]{score:.0%}[/{color}]", tag)
    console.print(table)
    console.print(Panel.fit(
        f"[bold]整体基线[/bold] {result.estimated_baseline:.0%}  ·  "
        f"[bold]规划聚焦[/bold] {'、'.join(m.value for m in result.weakest_modules) or '（无）'}",
        border_style="yellow",
    ))


def build_profile_from_diagnostic(result: DiagnosticResult) -> UserProfile:
    """Glue: turn raw diagnostic output into a planner-ready UserProfile.

    In the real app, time_slots come from the user's onboarding form. Here we
    use a representative in-service-candidate schedule.
    """
    return UserProfile(
        user_id="user_diag_demo",
        exam_type="国考行测",
        exam_date=date.today() + timedelta(days=45),
        time_slots=[
            TimeSlot(kind=SlotKind.MORNING_COMMUTE, start=time(8, 0), duration_minutes=20,
                     days_of_week=[0, 1, 2, 3, 4]),
            TimeSlot(kind=SlotKind.LUNCH_BREAK, start=time(12, 30), duration_minutes=20,
                     days_of_week=[0, 1, 2, 3, 4]),
            TimeSlot(kind=SlotKind.EVENING_FOCUS, start=time(21, 0), duration_minutes=30),
        ],
        diagnostic=result,
        target_score=75.0,
        motivation_note="刚做完入门诊断，希望按薄弱项定制计划。",
    )


async def main() -> None:
    load_dotenv()
    provider = os.getenv("LLM_PROVIDER", "mock")
    console.print(f"[dim]LLM provider: {provider}[/dim]\n")

    # Step 1: candidate answers the test (simulated here).
    render_test(SIMULATED_ANSWERS)

    # Step 2: score it.
    diagnostic = score_diagnostic(SIMULATED_ANSWERS)
    render_diagnostic(diagnostic)

    # Step 3: feed it into the planner.
    profile = build_profile_from_diagnostic(diagnostic)
    planner = HybridPlanner(llm=get_client(provider))
    plan = await planner.generate(profile, horizon_days=7, enrich=False)

    # Step 4: show the plan + quality score.
    weak_share = 0
    total = 0
    for d in plan.days:
        for s in d.slots:
            for l in s.lessons:
                total += 1
                if l.module in diagnostic.weakest_modules:
                    weak_share += 1
    console.print(Panel.fit(
        f"生成 [bold]{plan.total_lessons}[/bold] 个关卡 · "
        f"薄弱模块占比 [bold]{(weak_share / max(total, 1)):.0%}[/bold] "
        f"(公平基线 {len(diagnostic.weakest_modules) / len(Module):.0%})",
        title="📋 规划输出", border_style="green",
    ))

    report = PlanEvaluator().evaluate(profile, plan)
    color = "green" if report.overall >= 0.8 else "yellow" if report.overall >= 0.6 else "red"
    console.print(Panel.fit(
        f"[bold {color}]规划质量分 {report.overall:.2f} / 1.00[/bold {color}]",
        border_style=color,
    ))


if __name__ == "__main__":
    asyncio.run(main())
