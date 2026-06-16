package com.kaoguan.ai.data

import kotlinx.serialization.Serializable

/**
 * Kotlin mirror of `ai_planner/diagnostic.py`. Question bank loads from
 * `assets/diagnostic_questions.json`; scoring is done locally so the
 * onboarding test works fully offline.
 *
 * Difficulty: 1=easy 2=medium 3=hard (matches Python enum values).
 */
@Serializable
data class DiagnosticBank(
    /** Map keyed by difficulty level as string ("1"/"2"/"3"). */
    val difficultyWeights: Map<String, Double>,
    val questions: List<DiagnosticQuestion>,
)

@Serializable
data class DiagnosticQuestion(
    val id: String,
    val module: String,
    val difficulty: Int,
    val prompt: String,
    val options: List<String>,
    val answerIndex: Int,
)

/** Persisted snapshot of a completed diagnostic. */
@Serializable
data class DiagnosticResult(
    /** module value (e.g. "言语理解") -> 0..1 accuracy. */
    val moduleScores: Map<String, Double>,
    /** ordered weakest-first, capped at 3. */
    val weakestModules: List<String>,
    val estimatedBaseline: Double,
)
