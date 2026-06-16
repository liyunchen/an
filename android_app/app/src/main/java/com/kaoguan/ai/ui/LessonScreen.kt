package com.kaoguan.ai.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.kaoguan.ai.data.Lesson

/**
 * The gameplay screen for one level. For the MVP scaffold the questions are
 * generated as placeholders from the lesson's metadata (questionCount). The
 * real app swaps `samplePlaceholderQuestions()` for questions fetched by kpId.
 *
 * Scoring -> stars: this is the gamification feedback loop.
 *   3 stars: all correct
 *   2 stars: >= 70% correct
 *   1 star : finished at all
 */
data class QuizQuestion(
    val prompt: String,
    val options: List<String>,
    val correctIndex: Int,
)

private fun samplePlaceholderQuestions(lesson: Lesson): List<QuizQuestion> =
    (1..lesson.questionCount).map { i ->
        QuizQuestion(
            prompt = "【${lesson.kpName}】示例第 $i 题：选出最符合考点的选项。",
            options = listOf("选项 A", "选项 B", "选项 C", "选项 D"),
            correctIndex = i % 4,
        )
    }

private fun starsFor(correct: Int, total: Int): Int = when {
    total == 0 -> 1
    correct == total -> 3
    correct.toFloat() / total >= 0.7f -> 2
    else -> 1
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LessonScreen(
    lesson: Lesson,
    onFinish: (stars: Int) -> Unit,
    onExit: () -> Unit,
) {
    val questions = remember(lesson.lessonId) { samplePlaceholderQuestions(lesson) }
    var index by remember { mutableStateOf(0) }
    var selected by remember { mutableStateOf<Int?>(null) }
    var correctCount by remember { mutableStateOf(0) }
    var finished by remember { mutableStateOf(false) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(lesson.title, fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    TextButton(onClick = onExit) { Text("退出") }
                },
            )
        },
    ) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).padding(16.dp),
        ) {
            if (!finished) {
                val q = questions[index]
                LinearProgressIndicator(
                    progress = { (index + 1f) / questions.size },
                    modifier = Modifier.fillMaxWidth().height(8.dp).clip(RoundedCornerShape(4.dp)),
                )
                Spacer(Modifier.height(6.dp))
                Text(
                    "第 ${index + 1} / ${questions.size} 题 · ${lesson.module}",
                    fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(16.dp))
                Text(q.prompt, fontSize = 17.sp, fontWeight = FontWeight.Medium, lineHeight = 24.sp)
                Spacer(Modifier.height(20.dp))

                q.options.forEachIndexed { i, opt ->
                    val isSel = selected == i
                    val showResult = selected != null
                    val correct = i == q.correctIndex
                    val borderColor = when {
                        !showResult -> Color(0x22000000)
                        correct -> Color(0xFF21B573)
                        isSel -> Color(0xFFFF6B6B)
                        else -> Color(0x22000000)
                    }
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .padding(vertical = 6.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .border(1.5.dp, borderColor, RoundedCornerShape(12.dp))
                            .background(
                                if (showResult && correct) Color(0x1421B573)
                                else if (isSel) Color(0x14FF6B6B) else Color.Transparent
                            )
                            .selectable(selected = isSel, enabled = selected == null) {
                                selected = i
                                if (i == q.correctIndex) correctCount++
                            }
                            .padding(16.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(opt, fontSize = 15.sp)
                    }
                }

                Spacer(Modifier.weight(1f))
                AnimatedVisibility(visible = selected != null) {
                    Button(
                        onClick = {
                            if (index + 1 < questions.size) {
                                index++; selected = null
                            } else {
                                finished = true
                            }
                        },
                        modifier = Modifier.fillMaxWidth().height(52.dp),
                        shape = RoundedCornerShape(14.dp),
                    ) {
                        Text(if (index + 1 < questions.size) "下一题" else "完成闯关", fontSize = 16.sp)
                    }
                }
            } else {
                ResultPanel(
                    correct = correctCount,
                    total = questions.size,
                    onContinue = { onFinish(starsFor(correctCount, questions.size)) },
                )
            }
        }
    }
}

@Composable
private fun ResultPanel(correct: Int, total: Int, onContinue: () -> Unit) {
    val stars = starsFor(correct, total)
    Column(
        Modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text("闯关完成！", fontSize = 24.sp, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(16.dp))
        Row {
            repeat(3) { i ->
                Icon(
                    Icons.Filled.Star, contentDescription = null,
                    tint = if (i < stars) Color(0xFFFFC107) else Color(0x33000000),
                    modifier = Modifier.size(48.dp),
                )
            }
        }
        Spacer(Modifier.height(16.dp))
        Text("答对 $correct / $total 题", fontSize = 16.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.height(32.dp))
        Button(
            onClick = onContinue,
            modifier = Modifier.fillMaxWidth(0.7f).height(52.dp),
            shape = RoundedCornerShape(14.dp),
        ) { Text("收下奖励，继续", fontSize = 16.sp) }
    }
}
