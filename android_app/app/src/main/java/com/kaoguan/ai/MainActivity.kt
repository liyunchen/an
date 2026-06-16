package com.kaoguan.ai

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import com.kaoguan.ai.ui.KaoGuanTheme
import com.kaoguan.ai.ui.LessonScreen
import com.kaoguan.ai.ui.LevelMapScreen

/**
 * Single-activity app. Navigation is intentionally tiny (two destinations) for
 * the MVP: the level map and an open lesson. Holding the open-lesson index in
 * state keeps the unlock-gating logic centralized in the ViewModel/repository.
 */
class MainActivity : ComponentActivity() {

    private val vm: PlanViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            KaoGuanTheme {
                Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                    val state by vm.state.collectAsState()
                    var openIndex by remember { mutableStateOf<Int?>(null) }

                    when {
                        state.loading -> LoadingBox()
                        state.error != null -> Box(
                            Modifier.fillMaxSize(), contentAlignment = Alignment.Center
                        ) { Text("加载失败：${state.error}") }
                        state.plan != null -> {
                            val plan = state.plan!!
                            val idx = openIndex
                            if (idx != null && idx in state.sequence.indices) {
                                val lesson = state.sequence[idx]
                                LessonScreen(
                                    lesson = lesson,
                                    onFinish = { stars ->
                                        vm.completeLesson(lesson.lessonId, stars)
                                        openIndex = null
                                    },
                                    onExit = { openIndex = null },
                                )
                            } else {
                                LevelMapScreen(
                                    plan = plan,
                                    sequence = state.sequence,
                                    completed = state.completed,
                                    starsOf = vm::starsFor,
                                    isUnlocked = vm::isUnlocked,
                                    onLessonClick = { openIndex = it },
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@androidx.compose.runtime.Composable
private fun LoadingBox() {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        CircularProgressIndicator()
    }
}
