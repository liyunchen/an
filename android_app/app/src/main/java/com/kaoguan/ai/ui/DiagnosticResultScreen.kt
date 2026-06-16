package com.kaoguan.ai.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.kaoguan.ai.data.DiagnosticResult

/**
 * Post-test summary. Shows per-module accuracy bars + a one-line motivational
 * note that names the candidate's weak modules so they immediately understand
 * how the upcoming plan was tailored.
 *
 * Acts as the bridge between onboarding and the level map: tapping the CTA
 * commits the result to persistence and reveals the gameplay loop.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiagnosticResultScreen(
    result: DiagnosticResult,
    onContinue: () -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(title = { Text("诊断结果", fontWeight = FontWeight.Bold) })
        },
    ) { padding ->
        Column(
            Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 16.dp, vertical = 12.dp),
        ) {
            BaselineCard(result)
            Spacer(Modifier.height(12.dp))
            MotivationCard(result)
            Spacer(Modifier.height(20.dp))
            Text("各模块表现", fontWeight = FontWeight.Bold, fontSize = 16.sp)
            Spacer(Modifier.height(10.dp))
            // Render each known module — falls back to 0 if (somehow) absent
            // from the scoring map. Stable order matches the rest of the UI.
            val ordered = listOf("言语理解", "数量关系", "判断推理", "资料分析", "常识判断")
            val weakSet = result.weakestModules.toSet()
            ordered.forEach { m ->
                ModuleBar(
                    module = m,
                    score = result.moduleScores[m] ?: 0.0,
                    isWeak = m in weakSet,
                )
                Spacer(Modifier.height(10.dp))
            }
            Spacer(Modifier.weight(1f))
            Button(
                onClick = onContinue,
                modifier = Modifier.fillMaxWidth().height(50.dp),
                shape = RoundedCornerShape(12.dp),
            ) { Text("开始备考", fontSize = 16.sp, fontWeight = FontWeight.SemiBold) }
        }
    }
}

@Composable
private fun BaselineCard(result: DiagnosticResult) {
    Card(
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.08f),
        ),
    ) {
        Row(
            Modifier.padding(16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.weight(1f)) {
                Text("整体基线正确率", fontSize = 13.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(2.dp))
                Text(
                    "${(result.estimatedBaseline * 100).toInt()}%",
                    fontSize = 32.sp, fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary,
                )
            }
            Text("🎯", fontSize = 36.sp)
        }
    }
}

@Composable
private fun MotivationCard(result: DiagnosticResult) {
    val msg = if (result.weakestModules.isEmpty()) {
        "你的各模块表现都不错。计划会均衡覆盖五大模块，重点冲刺高频考点。"
    } else {
        val joined = result.weakestModules.joinToString("、")
        "你的薄弱项是$joined。备考重心会向${
            if (result.weakestModules.size == 1) "这块" else "这几块"
        }倾斜，由易到难逐步攻克。"
    }
    Card(
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.secondary.copy(alpha = 0.10f),
        ),
    ) {
        Row(Modifier.padding(14.dp), verticalAlignment = Alignment.Top) {
            Text("🤖", fontSize = 20.sp)
            Spacer(Modifier.width(10.dp))
            Text(msg, fontSize = 14.sp, lineHeight = 20.sp)
        }
    }
}

@Composable
private fun ModuleBar(module: String, score: Double, isWeak: Boolean) {
    val color = ModuleColors[module] ?: MaterialTheme.colorScheme.primary
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(module, fontSize = 14.sp, modifier = Modifier.width(80.dp))
        Box(
            Modifier
                .weight(1f)
                .height(20.dp)
                .clip(RoundedCornerShape(10.dp))
                .background(Color(0x11000000)),
        ) {
            Box(
                Modifier
                    .fillMaxHeight()
                    .fillMaxWidth(score.coerceIn(0.0, 1.0).toFloat())
                    .background(color),
            )
        }
        Spacer(Modifier.width(10.dp))
        Text(
            "${(score * 100).toInt()}%",
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.width(40.dp),
        )
        if (isWeak) {
            Text(
                "薄弱",
                fontSize = 11.sp,
                color = Color(0xFFD32F2F),
                fontWeight = FontWeight.Bold,
                modifier = Modifier
                    .clip(RoundedCornerShape(4.dp))
                    .background(Color(0x22D32F2F))
                    .padding(horizontal = 6.dp, vertical = 2.dp),
            )
        }
    }
}
