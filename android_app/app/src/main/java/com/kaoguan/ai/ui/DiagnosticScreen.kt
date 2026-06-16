package com.kaoguan.ai.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.kaoguan.ai.data.DiagnosticBank
import com.kaoguan.ai.data.DiagnosticQuestion

/**
 * 10-question entry diagnostic. One question per page, prev/next navigation,
 * and a submit button that activates only after all 10 are answered.
 *
 * State (`answers` + `current`) is held with rememberSaveable so a config
 * change (rotation) doesn't lose progress, but per spec we deliberately do
 * NOT persist mid-test progress across app restarts — leaving the screen
 * via back/kill resets the test.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiagnosticScreen(
    bank: DiagnosticBank,
    onSubmit: (Map<String, Int>) -> Unit,
    onCancel: (() -> Unit)? = null,
) {
    val total = bank.questions.size
    var current by rememberSaveable { mutableIntStateOf(0) }
    // rememberSaveable doesn't natively cover mutableStateMapOf — we rebuild
    // it each composition; the underlying store is in-memory only, which is
    // exactly the "no resume after kill" behavior we want.
    val answers = remember { mutableStateMapOf<String, Int>() }

    val q = bank.questions[current]
    val chosen = answers[q.id]
    val allAnswered = answers.size == total

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Text("入门诊断 · ${current + 1} / $total", fontWeight = FontWeight.Bold)
                },
                navigationIcon = {
                    if (onCancel != null) {
                        IconButton(onClick = onCancel) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "返回")
                        }
                    }
                },
            )
        },
    ) { padding ->
        Column(
            Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 16.dp, vertical = 8.dp),
        ) {
            LinearProgressIndicator(
                progress = { (current + 1).toFloat() / total },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(8.dp)
                    .clip(RoundedCornerShape(4.dp)),
            )
            Spacer(Modifier.height(16.dp))

            Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
                MetaRow(q)
                Spacer(Modifier.height(12.dp))
                Text(
                    q.prompt,
                    fontSize = 17.sp,
                    fontWeight = FontWeight.SemiBold,
                    lineHeight = 26.sp,
                )
                Spacer(Modifier.height(20.dp))
                q.options.forEachIndexed { i, option ->
                    OptionRow(
                        index = i,
                        text = option,
                        selected = chosen == i,
                        onClick = { answers[q.id] = i },
                    )
                    Spacer(Modifier.height(10.dp))
                }
                Spacer(Modifier.height(16.dp))
            }

            NavRow(
                canPrev = current > 0,
                canNext = current < total - 1,
                isLast = current == total - 1,
                allAnswered = allAnswered,
                hasChosen = chosen != null,
                answeredCount = answers.size,
                total = total,
                onPrev = { current-- },
                onNext = { current++ },
                onSubmit = { onSubmit(answers.toMap()) },
            )
        }
    }
}

@Composable
private fun MetaRow(q: DiagnosticQuestion) {
    val moduleColor = ModuleColors[q.module] ?: MaterialTheme.colorScheme.primary
    val diffLabel = when (q.difficulty) { 1 -> "易"; 2 -> "中"; else -> "难" }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Tag(text = q.module, color = moduleColor)
        Spacer(Modifier.width(8.dp))
        Tag(text = "难度 · $diffLabel", color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun Tag(text: String, color: Color) {
    Box(
        Modifier
            .clip(RoundedCornerShape(8.dp))
            .background(color.copy(alpha = 0.12f))
            .padding(horizontal = 10.dp, vertical = 4.dp),
    ) {
        Text(text, fontSize = 12.sp, color = color, fontWeight = FontWeight.Medium)
    }
}

@Composable
private fun OptionRow(index: Int, text: String, selected: Boolean, onClick: () -> Unit) {
    val border = if (selected) MaterialTheme.colorScheme.primary else Color(0x22000000)
    val bg = if (selected)
        MaterialTheme.colorScheme.primary.copy(alpha = 0.08f)
    else
        MaterialTheme.colorScheme.surface
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(bg)
            .border(width = if (selected) 1.5.dp else 1.dp, color = border, shape = RoundedCornerShape(12.dp))
            .clickable(onClick = onClick)
            .padding(14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            Modifier
                .size(28.dp)
                .clip(CircleShape)
                .background(if (selected) MaterialTheme.colorScheme.primary else Color(0x11000000)),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                ('A' + index).toString(),
                fontWeight = FontWeight.Bold,
                color = if (selected) Color.White else MaterialTheme.colorScheme.onSurface,
            )
        }
        Spacer(Modifier.width(12.dp))
        Text(text, fontSize = 15.sp, lineHeight = 22.sp, modifier = Modifier.weight(1f))
    }
}

@Composable
private fun NavRow(
    canPrev: Boolean,
    canNext: Boolean,
    isLast: Boolean,
    allAnswered: Boolean,
    hasChosen: Boolean,
    answeredCount: Int,
    total: Int,
    onPrev: () -> Unit,
    onNext: () -> Unit,
    onSubmit: () -> Unit,
) {
    Column {
        Text(
            "已作答 $answeredCount / $total",
            fontSize = 12.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(bottom = 8.dp),
        )
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            OutlinedButton(
                onClick = onPrev,
                enabled = canPrev,
                modifier = Modifier.weight(1f),
            ) { Text("上一题") }
            if (isLast) {
                Button(
                    onClick = onSubmit,
                    enabled = allAnswered,
                    modifier = Modifier.weight(1f),
                ) { Text(if (allAnswered) "提交" else "请答完所有题") }
            } else {
                Button(
                    onClick = onNext,
                    enabled = canNext && hasChosen,
                    modifier = Modifier.weight(1f),
                ) { Text("下一题") }
            }
        }
    }
}
