package com.kaoguan.ai

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.kaoguan.ai.data.Lesson
import com.kaoguan.ai.data.PlanRepository
import com.kaoguan.ai.data.StudyPlan
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class PlanUiState(
    val loading: Boolean = true,
    val plan: StudyPlan? = null,
    val sequence: List<Lesson> = emptyList(),
    val completed: Int = 0,
    val error: String? = null,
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
                val plan = withContext(Dispatchers.IO) { repo.loadPlan() }
                val seq = repo.lessonSequence(plan)
                _state.value = PlanUiState(
                    loading = false,
                    plan = plan,
                    sequence = seq,
                    completed = repo.completedCount(seq),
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
}
