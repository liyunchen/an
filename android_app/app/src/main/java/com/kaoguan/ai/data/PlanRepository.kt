package com.kaoguan.ai.data

import android.content.Context
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.time.LocalDate
import java.time.format.DateTimeFormatter

/**
 * Loads the study plan shipped in assets and tracks per-lesson completion.
 *
 * MVP persistence: completion lives in SharedPreferences as a set of lesson
 * ids plus an int star rating. This is enough to validate the gameplay loop
 * (unlock-next-on-complete) without a backend. Swap for Room/remote later.
 *
 * Diagnostic state lives in the same prefs file under a separate key so we
 * can reset it independently when the user retakes the test.
 *
 * API-generated plans: after the user completes the diagnostic, the ViewModel
 * calls generatePlanFromDiagnostic() which hits the backend and returns a
 * StudyPlan. For now we still support loading the bundled sample plan as a
 * fallback (useful for offline dev/testing).
 */
class PlanRepository(private val context: Context) {

    private val json = Json { ignoreUnknownKeys = true }
    private val prefs = context.getSharedPreferences("progress", Context.MODE_PRIVATE)
    private val apiClient = PlanApiClient()

    fun loadPlan(assetName: String = "sample_plan.json"): StudyPlan {
        val text = context.assets.open(assetName).bufferedReader().use { it.readText() }
        return json.decodeFromString(StudyPlan.serializer(), text)
    }

    fun loadDiagnosticBank(assetName: String = "diagnostic_questions.json"): DiagnosticBank {
        val text = context.assets.open(assetName).bufferedReader().use { it.readText() }
        return json.decodeFromString(DiagnosticBank.serializer(), text)
    }

    /**
     * Calls the backend to generate a personalized plan based on the
     * diagnostic result. Hardcoded time slots + exam date for MVP; a settings
     * screen would let users customize these.
     */
    suspend fun generatePlanFromDiagnostic(
        diagnostic: DiagnosticResult,
        examDate: LocalDate = LocalDate.now().plusMonths(3),
        horizonDays: Int = 7,
    ): Result<StudyPlan> {
        // MVP: hardcoded commuter schedule. In production this would come from
        // a user profile or settings screen.
        val slots = listOf(
            TimeSlotReq(kind = "morning_commute", start_hour = 7, start_minute = 30, duration_minutes = 40),
            TimeSlotReq(kind = "lunch_break", start_hour = 12, start_minute = 0, duration_minutes = 30),
            TimeSlotReq(kind = "evening_commute", start_hour = 18, start_minute = 0, duration_minutes = 40),
        )

        val req = GeneratePlanRequest(
            diagnostic_result = DiagnosticResultReq(
                module_scores = diagnostic.moduleScores,
                weakest_modules = diagnostic.weakestModules,
                estimated_baseline = diagnostic.estimatedBaseline,
            ),
            available_slots = slots,
            exam_date = examDate.format(DateTimeFormatter.ISO_LOCAL_DATE),
            horizon_days = horizonDays,
        )

        return apiClient.generatePlan(req)
    }

    // ---- diagnostic persistence

    /**
     * Schema-versioned key. Bumping the suffix invalidates old results when
     * the result shape changes — safer than silent migration in MVP.
     */
    private val diagnosticKey = "diagnostic_result_v1"

    fun loadDiagnostic(): DiagnosticResult? {
        val raw = prefs.getString(diagnosticKey, null) ?: return null
        return runCatching { json.decodeFromString<DiagnosticResult>(raw) }.getOrNull()
    }

    fun saveDiagnostic(result: DiagnosticResult) {
        prefs.edit().putString(diagnosticKey, json.encodeToString(result)).apply()
    }

    /** Drops the stored result so the next launch re-runs the test. */
    fun clearDiagnostic() {
        prefs.edit().remove(diagnosticKey).apply()
    }

    /** Flattened lesson order across the whole plan — the "level sequence". */
    fun lessonSequence(plan: StudyPlan): List<Lesson> =
        plan.days.flatMap { d -> d.slots.flatMap { it.lessons } }

    // ---- progress

    fun starsFor(lessonId: String): Int = prefs.getInt("star_$lessonId", 0)

    fun isCompleted(lessonId: String): Boolean = starsFor(lessonId) > 0

    fun setStars(lessonId: String, stars: Int) {
        prefs.edit().putInt("star_$lessonId", stars.coerceIn(0, 3)).apply()
    }

    /**
     * A lesson is unlocked if it's the first one, or the previous lesson in the
     * sequence is completed. This is the core闯关 gating rule.
     */
    fun isUnlocked(sequence: List<Lesson>, index: Int): Boolean {
        if (index <= 0) return true
        return isCompleted(sequence[index - 1].lessonId)
    }

    fun completedCount(sequence: List<Lesson>): Int =
        sequence.count { isCompleted(it.lessonId) }
}
