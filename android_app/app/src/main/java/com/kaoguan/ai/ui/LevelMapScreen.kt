package com.kaoguan.ai.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.kaoguan.ai.data.DayPlan
import com.kaoguan.ai.data.Labels
import com.kaoguan.ai.data.Lesson
import com.kaoguan.ai.data.StudyPlan

/**
 * The level-map screen. Lessons render as a vertical sequence of nodes grouped
 * by day. Each node shows lock state, module color, and earned stars. Tapping
 * an unlocked node opens the lesson.
 *
 * `globalIndex` maps each lesson to its position in the flattened sequence so
 * unlock-gating matches the ViewModel/repository rule exactly.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LevelMapScreen(
    plan: StudyPlan,
    sequence: List<Lesson>,
    completed: Int,
    starsOf: (String) -> Int,
    isUnlocked: (Int) -> Boolean,
    onLessonClick: (Int) -> Unit,
    topBarAction: @Composable () -> Unit = {},
) {
    val indexOf = remember(sequence) {
        sequence.withIndex().associate { (i, l) -> l.lessonId to i }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("考关 AI · 备考闯关", fontWeight = FontWeight.Bold) },
                actions = { topBarAction() },
            )
        },
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item { Spacer(Modifier.height(8.dp)) }
            item { ProgressHeader(plan, completed, sequence.size) }
            if (plan.summary.isNotBlank()) {
                item { SummaryCard(plan.summary) }
            }
            plan.days.forEach { day ->
                if (day.lessonCount == 0) return@forEach
                item(key = "header_${day.date}") { DayHeader(day) }
                val dayLessons = day.slots.flatMap { it.lessons }
                items(dayLessons, key = { it.lessonId }) { lesson ->
                    val gi = indexOf[lesson.lessonId] ?: 0
                    LevelNode(
                        lesson = lesson,
                        stars = starsOf(lesson.lessonId),
                        unlocked = isUnlocked(gi),
                        onClick = { onLessonClick(gi) },
                    )
                }
            }
            item { Spacer(Modifier.height(24.dp)) }
        }
    }
}

@Composable
private fun ProgressHeader(plan: StudyPlan, completed: Int, total: Int) {
    val ratio = if (total == 0) 0f else completed.toFloat() / total
    Card(
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.08f)
        ),
    ) {
        Column(Modifier.padding(16.dp)) {
            Text("本期进度", fontWeight = FontWeight.Bold, fontSize = 16.sp)
            Spacer(Modifier.height(8.dp))
            LinearProgressIndicator(
                progress = { ratio },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(10.dp)
                    .clip(RoundedCornerShape(6.dp)),
            )
            Spacer(Modifier.height(6.dp))
            Text(
                "$completed / $total 关已通关 · 薄弱聚焦：${plan.weakFocus.joinToString("、")}",
                fontSize = 13.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun SummaryCard(summary: String) {
    Card(
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.secondary.copy(alpha = 0.10f)
        ),
    ) {
        Row(Modifier.padding(14.dp), verticalAlignment = Alignment.Top) {
            Text("🤖", fontSize = 20.sp)
            Spacer(Modifier.width(10.dp))
            Text(summary, fontSize = 14.sp, lineHeight = 20.sp)
        }
    }
}

@Composable
private fun DayHeader(day: DayPlan) {
    Row(
        Modifier.fillMaxWidth().padding(top = 16.dp, bottom = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            "周${Labels.weekday(day.weekday)} · ${day.date.takeLast(5)}",
            fontWeight = FontWeight.Bold, fontSize = 15.sp,
        )
        Spacer(Modifier.weight(1f))
        Text(
            "${day.lessonCount} 关 / ${day.totalMinutes} 分钟",
            fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun LevelNode(lesson: Lesson, stars: Int, unlocked: Boolean, onClick: () -> Unit) {
    val moduleColor = ModuleColors[lesson.module] ?: MaterialTheme.colorScheme.primary
    val completed = stars > 0
    Card(
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        modifier = Modifier.fillMaxWidth().clickable(enabled = unlocked, onClick = onClick),
    ) {
        Row(
            Modifier.fillMaxWidth().padding(12.dp).alpha(if (unlocked) 1f else 0.45f),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier.size(44.dp).clip(CircleShape)
                    .background(moduleColor.copy(alpha = if (completed) 1f else 0.18f)),
                contentAlignment = Alignment.Center,
            ) {
                if (!unlocked) {
                    Icon(Icons.Filled.Lock, contentDescription = "未解锁",
                        tint = Color.Gray, modifier = Modifier.size(20.dp))
                } else {
                    Text(Labels.kind(lesson.kind), fontSize = 11.sp, fontWeight = FontWeight.Bold,
                        color = if (completed) Color.White else moduleColor)
                }
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(lesson.title, fontWeight = FontWeight.SemiBold, fontSize = 15.sp)
                Text(
                    "${lesson.module} · ${lesson.estimatedMinutes}′ · ${lesson.questionCount}题",
                    fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Row {
                repeat(3) { i ->
                    Icon(Icons.Filled.Star, contentDescription = null,
                        tint = if (i < stars) Color(0xFFFFC107) else Color(0x33000000),
                        modifier = Modifier.size(18.dp))
                }
            }
        }
    }
}
