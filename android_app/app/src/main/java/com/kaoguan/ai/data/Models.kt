package com.kaoguan.ai.data

import kotlinx.serialization.Serializable

/**
 * Kotlin mirror of the JSON emitted by `scripts/export_plan.py`.
 * Field names use @SerialName-free camelCase because the exporter already
 * emits camelCase keys — keeping both sides in lockstep.
 */
@Serializable
data class StudyPlan(
    val userId: String,
    val generatedFor: String,
    val horizonDays: Int,
    val summary: String = "",
    val weakFocus: List<String> = emptyList(),
    val totalLessons: Int = 0,
    val days: List<DayPlan> = emptyList(),
)

@Serializable
data class DayPlan(
    val date: String,
    val weekday: Int,        // 0=Mon ... 6=Sun
    val totalMinutes: Int = 0,
    val slots: List<SlotAssignment> = emptyList(),
) {
    val lessonCount: Int get() = slots.sumOf { it.lessons.size }
}

@Serializable
data class SlotAssignment(
    val slotKind: String,
    val startTime: String,
    val durationMinutes: Int,
    val lessons: List<Lesson> = emptyList(),
)

@Serializable
data class Lesson(
    val lessonId: String,
    val kpId: String,
    val kpName: String,
    val module: String,
    val kind: String,        // learn | practice | review | weakness | mock
    val title: String,
    val rationale: String = "",
    val estimatedMinutes: Int,
    val questionCount: Int,
    val difficulty: Int,     // 1=easy 2=medium 3=hard
)

/** UI-facing label helpers, kept out of the wire model. */
object Labels {
    fun slot(kind: String): String = when (kind) {
        "morning_commute" -> "早通勤"
        "lunch_break" -> "午休"
        "evening_commute" -> "晚通勤"
        "evening_focus" -> "晚自习"
        "fragment" -> "碎片"
        else -> kind
    }

    fun kind(kind: String): String = when (kind) {
        "learn" -> "新学"
        "practice" -> "练习"
        "review" -> "复习"
        "weakness" -> "补弱"
        "mock" -> "小测"
        else -> kind
    }

    fun weekday(dow: Int): String =
        listOf("一", "二", "三", "四", "五", "六", "日").getOrElse(dow) { "?" }
}
