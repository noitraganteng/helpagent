package com.helpagent.app.ui.components

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.helpagent.app.ui.theme.HelpColors

/**
 * Obsidian-navy ScreenHelp backdrop with drawWithCache GPU-cached gradients & grid lines,
 * plus an optional gliding cyan/blue aurora hairline beneath the top app bar.
 */
@Composable
fun ObsidianBackdrop(
    animationsEnabled: Boolean,
    auroraSeamOffset: Dp = 0.dp,
    modifier: Modifier = Modifier,
    content: @Composable BoxScope.() -> Unit,
) {
    val phase = if (animationsEnabled) {
        val transition = rememberInfiniteTransition(label = "aurora")
        val value by transition.animateFloat(
            initialValue = 0f,
            targetValue = 1f,
            animationSpec = infiniteRepeatable(
                animation = tween(durationMillis = 7200, easing = LinearEasing),
                repeatMode = RepeatMode.Reverse,
            ),
            label = "auroraPhase",
        )
        value
    } else {
        0.5f
    }

    Box(
        modifier = modifier
            .fillMaxSize()
            .drawWithCache {
                val w = size.width
                val h = size.height
                val topGlow = Brush.radialGradient(
                    colors = listOf(
                        Color(0x2A3B82F6),
                        Color(0x1238CFFF),
                        Color.Transparent,
                    ),
                    center = Offset(w * 0.5f, h * 0.08f),
                    radius = maxOf(w, h) * 0.58f,
                )
                val sideGlow = Brush.radialGradient(
                    colors = listOf(
                        Color(0x161D4ED8),
                        Color.Transparent,
                    ),
                    center = Offset(w * 0.92f, h * 0.78f),
                    radius = w * 0.65f,
                )
                val step = 36.dp.toPx()
                val gridColor = Color(0x0D8CA5E1)
                onDrawBehind {
                    drawRect(HelpColors.Bg)
                    drawRect(topGlow)
                    drawRect(sideGlow)
                    var x = 0f
                    while (x < w) {
                        drawLine(gridColor, Offset(x, 0f), Offset(x, h), strokeWidth = 1f)
                        x += step
                    }
                    var y = 0f
                    while (y < h) {
                        drawLine(gridColor, Offset(0f, y), Offset(w, y), strokeWidth = 1f)
                        y += step
                    }
                }
            }
    ) {
        if (auroraSeamOffset > 0.dp) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                val y = auroraSeamOffset.toPx()
                val w = size.width
                drawLine(
                    color = Color(0x248CA5E1),
                    start = Offset(0f, y),
                    end = Offset(w, y),
                    strokeWidth = 1f,
                )
                val cx = w * (0.18f + 0.64f * phase)
                val span = w * 0.42f
                val brush = Brush.horizontalGradient(
                    colors = listOf(
                        Color.Transparent,
                        HelpColors.Accent.copy(alpha = 0.55f),
                        HelpColors.Cyan.copy(alpha = 0.85f),
                        HelpColors.Accent.copy(alpha = 0.55f),
                        Color.Transparent,
                    ),
                    startX = cx - span / 2f,
                    endX = cx + span / 2f,
                )
                drawLine(brush = brush, start = Offset(cx - span / 2f, y), end = Offset(cx + span / 2f, y), strokeWidth = 2.2f)
            }
        }
        content()
    }
}
