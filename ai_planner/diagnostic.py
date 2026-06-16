"""Entry diagnostic test: 10 questions -> DiagnosticResult.

This closes the planner's input loop. Today the demo hand-builds a
DiagnosticResult; in the real product a candidate answers a short test and we
derive their per-module accuracy, weakest areas, and an overall baseline.

Design:
- 2 calibration questions per module (10 total) — enough signal for a cold
  start without fatiguing the user. Each question is tagged with its module
  and a difficulty so we can weight harder misses slightly less harshly.
- Scoring is deterministic and explainable (no LLM): per-module accuracy is a
  difficulty-weighted ratio of correct answers. Weakest modules are those at or
  below a relative threshold, capped at 3 so the plan stays focused.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import DiagnosticResult, Difficulty, Module


@dataclass(frozen=True)
class DiagnosticQuestion:
    """One calibration question. `answer_index` is the 0-based correct option."""
    id: str
    module: Module
    difficulty: Difficulty
    prompt: str
    options: tuple[str, ...]
    answer_index: int


# A compact, balanced 10-question bank: 2 per module, mixed difficulty.
# Content is illustrative calibration material, not real exam items.
DIAGNOSTIC_QUESTIONS: list[DiagnosticQuestion] = [
    DiagnosticQuestion(
        "diag.yanyu.1", Module.YANYU, Difficulty.EASY,
        "“釜底抽薪”最恰当的近义成语是？",
        ("扬汤止沸", "正本清源", "雪上加霜", "隔靴搔痒"), 1,
    ),
    DiagnosticQuestion(
        "diag.yanyu.2", Module.YANYU, Difficulty.MEDIUM,
        "下列句子衔接最连贯的排序是？①因此②技术普及③需要时间④任何新事物",
        ("④③①②", "④②③①", "①④②③", "④③②①"), 0,
    ),
    DiagnosticQuestion(
        "diag.shuliang.1", Module.SHULIANG, Difficulty.MEDIUM,
        "甲乙两地相距240公里，两车相向而行3小时相遇，速度比3:5，快车速度？",
        ("30", "48", "50", "60"), 2,
    ),
    DiagnosticQuestion(
        "diag.shuliang.2", Module.SHULIANG, Difficulty.HARD,
        "5个人排成一排，甲乙必须相邻的排法有多少种？",
        ("24", "48", "96", "120"), 1,
    ),
    DiagnosticQuestion(
        "diag.panduan.1", Module.PANDUAN, Difficulty.MEDIUM,
        "所有的天鹅都是白色的。由此可以推出？",
        ("有的天鹅不是白色", "存在白色的非天鹅", "没有不是白色的天鹅", "黑天鹅是天鹅"), 2,
    ),
    DiagnosticQuestion(
        "diag.panduan.2", Module.PANDUAN, Difficulty.HARD,
        "“缓刑”定义：对判处一定刑罚的犯罪分子暂不执行。下列属于缓刑的是？",
        ("张某被判无罪", "李某被判罚款", "王某被判3年暂不执行考验2年", "赵某假释出狱"), 2,
    ),
    DiagnosticQuestion(
        "diag.ziliao.1", Module.ZILIAO, Difficulty.EASY,
        "某年GDP为100亿，同比增长25%，则上年GDP约为？",
        ("75亿", "80亿", "125亿", "133亿"), 1,
    ),
    DiagnosticQuestion(
        "diag.ziliao.2", Module.ZILIAO, Difficulty.MEDIUM,
        "现期比重为40%，部分增速高于整体增速，则比重相比基期？",
        ("上升", "下降", "不变", "无法判断"), 0,
    ),
    DiagnosticQuestion(
        "diag.changshi.1", Module.CHANGSHI, Difficulty.EASY,
        "我国现行宪法是哪一年颁布的？",
        ("1949年", "1954年", "1982年", "1999年"), 2,
    ),
    DiagnosticQuestion(
        "diag.changshi.2", Module.CHANGSHI, Difficulty.MEDIUM,
        "下列属于宏观经济政策中财政政策工具的是？",
        ("存款准备金率", "公开市场操作", "政府税收", "再贴现率"), 2,
    ),
]

# Harder questions count for slightly less when missed (they're meant to stretch).
_DIFFICULTY_WEIGHT = {
    Difficulty.EASY: 1.0,
    Difficulty.MEDIUM: 0.9,
    Difficulty.HARD: 0.75,
}


def score_diagnostic(answers: dict[str, int]) -> DiagnosticResult:
    """Turn a {question_id: chosen_index} map into a DiagnosticResult.

    Unanswered questions count as incorrect. Per-module accuracy is a
    difficulty-weighted correct-ratio. Weakest modules are those scoring at or
    below max(0.5, mean_accuracy) — i.e. relatively weak — capped at 3.
    """
    # Accumulate weighted correct / weighted total per module.
    weighted_correct: dict[Module, float] = {m: 0.0 for m in Module}
    weighted_total: dict[Module, float] = {m: 0.0 for m in Module}

    for q in DIAGNOSTIC_QUESTIONS:
        w = _DIFFICULTY_WEIGHT[q.difficulty]
        weighted_total[q.module] += w
        if answers.get(q.id) == q.answer_index:
            weighted_correct[q.module] += w

    module_scores: dict[Module, float] = {}
    for m in Module:
        total = weighted_total[m]
        module_scores[m] = (weighted_correct[m] / total) if total > 0 else 0.5

    mean_acc = sum(module_scores.values()) / len(module_scores)
    # Relative threshold: a module is "weak" if it lags the candidate's own mean.
    threshold = min(0.6, mean_acc)
    weak = sorted(
        (m for m, s in module_scores.items() if s <= threshold),
        key=lambda m: module_scores[m],
    )[:3]

    # Overall baseline: simple weighted accuracy across all questions.
    total_w = sum(weighted_total.values())
    correct_w = sum(weighted_correct.values())
    baseline = (correct_w / total_w) if total_w > 0 else 0.5

    return DiagnosticResult(
        module_scores=module_scores,
        weakest_modules=weak,
        estimated_baseline=round(baseline, 3),
    )
