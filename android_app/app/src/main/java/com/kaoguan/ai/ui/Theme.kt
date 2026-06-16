package com.kaoguan.ai.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Module accent colors — used to tint level nodes by 行测 module.
val ModuleColors = mapOf(
    "言语理解" to Color(0xFF4F8CFF),
    "数量关系" to Color(0xFFFF6B6B),
    "判断推理" to Color(0xFF9B6BFF),
    "资料分析" to Color(0xFF21B573),
    "常识判断" to Color(0xFFFFA63D),
)

private val LightColors = lightColorScheme(
    primary = Color(0xFF4F8CFF),
    secondary = Color(0xFF21B573),
    background = Color(0xFFF6F8FC),
    surface = Color(0xFFFFFFFF),
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF7AA8FF),
    secondary = Color(0xFF4FD39A),
    background = Color(0xFF12141A),
    surface = Color(0xFF1C1F27),
)

@Composable
fun KaoGuanTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        content = content,
    )
}
