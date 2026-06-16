"""Tests for the entry diagnostic test scoring.

These lock in the contract: a {question_id: chosen_index} map deterministically
produces a DiagnosticResult that the planner can consume. We test the obvious
cases (all right / all wrong / partial) plus edge cases (unanswered questions,
weak-module ranking, baseline accuracy) so future tweaks to the scoring weights
don't silently change planner inputs.
"""
from __future__ import annotations

import pytest

from ai_planner.diagnostic import (
    DIAGNOSTIC_QUESTIONS,
    _DIFFICULTY_WEIGHT,
    score_diagnostic,
)
from ai_planner.models import DiagnosticResult, Difficulty, Module


# ---------------------------------------------------------------- bank shape


def test_bank_has_two_questions_per_module():
    """Every module gets two calibration questions — keeps signal balanced."""
    counts: dict[Module, int] = {}
    for q in DIAGNOSTIC_QUESTIONS:
        counts[q.module] = counts.get(q.module, 0) + 1
    for m in Module:
        assert counts.get(m, 0) == 2, f"{m} has {counts.get(m, 0)} questions, expected 2"


def test_bank_question_ids_are_unique():
    ids = [q.id for q in DIAGNOSTIC_QUESTIONS]
    assert len(ids) == len(set(ids))


def test_bank_answer_index_in_range():
    for q in DIAGNOSTIC_QUESTIONS:
        assert 0 <= q.answer_index < len(q.options)


# ---------------------------------------------------------------- scoring


def _all_correct() -> dict[str, int]:
    return {q.id: q.answer_index for q in DIAGNOSTIC_QUESTIONS}


def _all_wrong() -> dict[str, int]:
    # Pick any non-correct index; (answer_index + 1) % len(options) always works.
    return {q.id: (q.answer_index + 1) % len(q.options) for q in DIAGNOSTIC_QUESTIONS}


def test_perfect_score_yields_baseline_one_and_no_weak_modules():
    result = score_diagnostic(_all_correct())
    assert isinstance(result, DiagnosticResult)
    assert result.estimated_baseline == 1.0
    for m in Module:
        assert result.module_scores[m] == pytest.approx(1.0)
    # When everyone scores 1.0, threshold = min(0.6, 1.0) = 0.6 → no module is "weak".
    assert result.weakest_modules == []


def test_zero_score_yields_baseline_zero_and_three_weak_modules():
    result = score_diagnostic(_all_wrong())
    assert result.estimated_baseline == 0.0
    for m in Module:
        assert result.module_scores[m] == pytest.approx(0.0)
    # All five modules tie at 0.0 — capped at 3.
    assert len(result.weakest_modules) == 3


def test_unanswered_questions_count_as_wrong():
    """No answer for question X must be treated identically to a wrong answer."""
    empty = score_diagnostic({})
    wrong = score_diagnostic(_all_wrong())
    assert empty.estimated_baseline == wrong.estimated_baseline
    for m in Module:
        assert empty.module_scores[m] == pytest.approx(wrong.module_scores[m])


def test_weakest_modules_sorted_by_lowest_score_first():
    """Weak module #1 should be the lowest-scoring module."""
    # Get every YANYU and SHULIANG question wrong, others right.
    answers: dict[str, int] = {}
    for q in DIAGNOSTIC_QUESTIONS:
        if q.module in (Module.YANYU, Module.SHULIANG):
            answers[q.id] = (q.answer_index + 1) % len(q.options)
        else:
            answers[q.id] = q.answer_index

    result = score_diagnostic(answers)
    # Two weak modules tie at 0.0; the weak list must contain exactly those two.
    assert set(result.weakest_modules) == {Module.YANYU, Module.SHULIANG}
    # Stronger modules score 1.0 and must NOT be flagged.
    for m in (Module.PANDUAN, Module.ZILIAO, Module.CHANGSHI):
        assert m not in result.weakest_modules


def test_weak_modules_capped_at_three():
    """Even if 4+ modules are weak, the list never exceeds 3 to keep plans focused."""
    # Get everything wrong → all 5 modules are equally weak; output capped at 3.
    result = score_diagnostic(_all_wrong())
    assert len(result.weakest_modules) <= 3


def test_difficulty_weighting_reduces_hard_miss_penalty():
    """Missing a HARD question should hurt less than missing an EASY one in the same module."""
    # CHANGSHI has one EASY (.1) and one MEDIUM (.2) question; YANYU has EASY+MEDIUM too.
    # Find one EASY question and one HARD question in different modules.
    easy_q = next(q for q in DIAGNOSTIC_QUESTIONS if q.difficulty == Difficulty.EASY)
    hard_q = next(q for q in DIAGNOSTIC_QUESTIONS if q.difficulty == Difficulty.HARD)
    assert easy_q.module != hard_q.module  # sanity: comparing different modules

    # Scenario A: get the EASY one wrong, everything else right.
    answers_a = _all_correct()
    answers_a[easy_q.id] = (easy_q.answer_index + 1) % len(easy_q.options)

    # Scenario B: get the HARD one wrong, everything else right.
    answers_b = _all_correct()
    answers_b[hard_q.id] = (hard_q.answer_index + 1) % len(hard_q.options)

    res_a = score_diagnostic(answers_a)
    res_b = score_diagnostic(answers_b)

    # The module containing the missed EASY question should score lower than
    # the module containing the missed HARD question — easy misses hurt more.
    easy_module_score = res_a.module_scores[easy_q.module]
    hard_module_score = res_b.module_scores[hard_q.module]
    assert easy_module_score < hard_module_score


def test_difficulty_weights_are_monotonic():
    """Sanity-check the weight table: easier questions count for more, not less."""
    assert _DIFFICULTY_WEIGHT[Difficulty.EASY] >= _DIFFICULTY_WEIGHT[Difficulty.MEDIUM]
    assert _DIFFICULTY_WEIGHT[Difficulty.MEDIUM] >= _DIFFICULTY_WEIGHT[Difficulty.HARD]


def test_result_feeds_user_profile_contract():
    """The DiagnosticResult must populate every field the planner reads."""
    result = score_diagnostic(_all_correct())
    # planner.py reads: diagnostic.module_scores, diagnostic.weakest_modules, baseline.
    assert set(result.module_scores.keys()) == set(Module)
    assert all(0.0 <= s <= 1.0 for s in result.module_scores.values())
    assert 0.0 <= result.estimated_baseline <= 1.0
    assert all(m in Module for m in result.weakest_modules)
