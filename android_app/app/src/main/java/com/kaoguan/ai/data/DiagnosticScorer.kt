package com.kaoguan.ai.data

import kotlin.math.min

/**
 * Pure-Kotlin mirror of `ai_planner.diagnostic.score_diagnostic`.
 *
 * Algorithm (kept in lockstep with Python so client and server agree):
 *   - Each question contributes its difficulty weight to its module's total;
 *     a correct answer adds the same weight to the module's correct sum.
 *   - Per-module accuracy = correct / total. If a module has no questions,
 *     it defaults to 0.5 (neutral) — defensive, currently unreachable.
 *   - Weak threshold = min(0.6, mean accuracy). Modules at or below the
 *     threshold are flagged "weak", sorted lowest-first, capped at 3.
 *   - Estimated baseline = overall weighted accuracy.
 *
 * Unanswered questions count as wrong (consistent with Python scorer).
 */
object DiagnosticScorer {

    fun score(bank: DiagnosticBank, answers: Map<String, Int>): DiagnosticResult {
        val correctByModule = mutableMapOf<String, Double>()
        val totalByModule = mutableMapOf<String, Double>()

        for (q in bank.questions) {
            val w = bank.difficultyWeights[q.difficulty.toString()] ?: 1.0
            totalByModule.merge(q.module, w, Double::plus)
            if (answers[q.id] == q.answerIndex) {
                correctByModule.merge(q.module, w, Double::plus)
            }
        }

        val moduleScores = totalByModule.mapValues { (m, total) ->
            if (total > 0.0) (correctByModule[m] ?: 0.0) / total else 0.5
        }

        val mean = if (moduleScores.isNotEmpty())
            moduleScores.values.sum() / moduleScores.size else 0.5
        val threshold = min(0.6, mean)
        val weakest = moduleScores
            .filterValues { it <= threshold }
            .entries
            .sortedBy { it.value }
            .take(3)
            .map { it.key }

        val totalW = totalByModule.values.sum()
        val correctW = correctByModule.values.sum()
        val baseline = if (totalW > 0.0) correctW / totalW else 0.5

        return DiagnosticResult(
            moduleScores = moduleScores,
            weakestModules = weakest,
            // Round to 3 dp to match Python's round(baseline, 3).
            estimatedBaseline = (baseline * 1000.0).toLong() / 1000.0,
        )
    }
}
