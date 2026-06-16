package com.kaoguan.ai

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.kaoguan.ai.data.DiagnosticBank
import com.kaoguan.ai.data.DiagnosticResult
import com.kaoguan.ai.data.DiagnosticScorer
import com.kaoguan.ai.data.Lesson
import com.kaoguan.ai.data.PlanRepository
import com.kaoguan.ai.data.StudyPlan
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Top-level UI state. The screen the user sees is derived from these flags:
 *   - loading: still pulling assets / prefs
 *   - diagnostic == null: needs to take the test
 *   - showResultPreview != null: just finished, showing the summary
 *   - otherwise: into the level map
 *
 * Holding `showResultPreview` separately from the persisted `diagnostic` lets
 * us show the result screen on first completion AND on explicit retake,
 * without showing it on every cold start (which would be annoying).
 */
data class PlanUiState(
    val loading: Boolean = true,
    val plan: StudyPlan? = null,
    val sequence: List<Lesson> = emptyList(),
    val completed: Int = 0,
    val error: String? = null,
    val diagnosticBank: DiagnosticBank? = null,
    val diagnostic: DiagnosticResult? = null,
    val showResultPreview: DiagnosticResult? = null,
)

/**
 * Owns the loaded plan + a revision counter so Compose recomposes after a
 * lesson is completed (progress is stored in prefs, outside the model).
 */
class PlanViewModel(app: Application) : AndroidViewModel(app) {

    private val repo = PlanRepository(app)
    private val _state = MutableStateFlow(PlanUiState())
    val state: StateFlow<PlanUiState> = _state.asStateFlow()

    init { load() }

    fun load() {
        viewModelScope.launch {
            _state.value = PlanUiState(loading = true)
            try {
                val (plan, bank, diagnostic) = withContext(Dispatchers.IO) {
                    Triple(repo.loadPlan(), repo.loadDiagnosticBank(), repo.loadDiagnostic())
                }
                val seq = repo.lessonSequence(plan)
                _state.value = PlanUiState(
                    loading = false,
                    plan = plan,
                    sequence = seq,
                    completed = repo.completedCount(seq),
                    diagnosticBank = bank,
                    diagnostic = diagnostic,
                )
            } catch (e: Exception) {
                _state.value = PlanUiState(loading = false, error = e.message ?: "加载失败")
            }
        }
    }

    fun starsFor(lessonId: String): Int = repo.starsFor(lessonId)

    fun isUnlocked(index: Int): Boolean = repo.isUnlocked(_state.value.sequence, index)

    /** Called when a lesson is finished; persists stars and refreshes progress. */
    fun completeLesson(lessonId: String, stars: Int) {
        repo.setStars(lessonId, stars)
        val seq = _state.value.sequence
        _state.value = _state.value.copy(completed = repo.completedCount(seq))
    }

    // ---- diagnostic flow

    /** Score the answers, persist, call API to generate plan, and queue the result-preview screen. */
    fun submitDiagnostic(answers: Map<String, Int>) {
        val bank = _state.value.diagnosticBank ?: return
        val result = DiagnosticScorer.score(bank, answers)
        repo.saveDiagnostic(result)

        // Mark as loading while we hit the API.
        _state.value = _state.value.copy(loading = true, diagnostic = result)

        viewModelScope.launch {
            val planResult = repo.generatePlanFromDiagnostic(result)
            planResult.fold(
                onSuccess = { plan ->
                    val seq = repo.lessonSequence(plan)
                    _state.value = PlanUiState(
                        loading = false,
                        plan = plan,
                        sequence = seq,
                        completed = repo.completedCount(seq),
                        diagnosticBank = bank,
                        diagnostic = result,
                        showResultPreview = result,
                    )
                },
                onFailure = { e ->
                    _state.value = _state.value.copy(
                        loading = false,
                        error = "生成计划失败：${e.message}",
                    )
                }
            )
        }
    }

    /** User tapped "开始备考" — drop the preview overlay, level map shows next. */
    fun acknowledgeDiagnosticResult() {
        _state.value = _state.value.copy(showResultPreview = null)
    }

    /** Settings entry point — wipes the persisted result and re-enters the test. */
    fun retakeDiagnostic() {
        repo.clearDiagnostic()
        _state.value = _state.value.copy(diagnostic = null, showResultPreview = null)
    }
}
