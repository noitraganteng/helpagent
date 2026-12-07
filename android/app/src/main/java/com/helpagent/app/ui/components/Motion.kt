package com.helpagent.app.ui.components

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateIntAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.ui.theme.HelpColors
import com.helpagent.app.ui.theme.HelpGlyph
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.math.PI
import kotlin.math.sin

/**
 * Staggered fade + gentle upward float entrance mirroring desktop stagger_fade_in.
 */
@Composable
fun StaggeredEntrance(
    index: Int,
    enabled: Boolean,
    animKey: Any = Unit,
    stepMs: Int = 36,
    durationMs: Int = 240,
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    val alpha = remember(animKey, enabled) { Animatable(if (enabled) 0f else 1f) }
    val offsetY = remember(animKey, enabled) { Animatable(if (enabled) 16f else 0f) }

    LaunchedEffect(animKey, enabled) {
        if (!enabled) {
            alpha.snapTo(1f)
            offsetY.snapTo(0f)
            return@LaunchedEffect
        }
        delay((index * stepMs).toLong())
        launch {
            alpha.animateTo(1f, tween(durationMs, easing = FastOutSlowInEasing))
        }
        launch {
            offsetY.animateTo(0f, tween(durationMs, easing = FastOutSlowInEasing))
        }
    }

    Box(
        modifier = modifier.graphicsLayer {
            this.alpha = alpha.value
            this.translationY = offsetY.value
        }
    ) {
        content()
    }
}

@Composable
fun PulsingDot(
    color: Color = HelpColors.Success,
    size: Dp = 10.dp,
    enabled: Boolean = true,
) {
    val pulse = if (enabled) {
        val t = rememberInfiniteTransition(label = "pulse")
        val v by t.animateFloat(
            initialValue = 0f,
            targetValue = 1f,
            animationSpec = infiniteRepeatable(
                animation = tween(1600, easing = FastOutSlowInEasing),
                repeatMode = RepeatMode.Reverse,
            ),
            label = "pulseVal",
        )
        v
    } else {
        0.5f
    }

    Canvas(modifier = Modifier.size(size)) {
        val c = Offset(this.size.width / 2f, this.size.height / 2f)
        val r = this.size.minDimension / 2f
        drawCircle(
            color = color.copy(alpha = 0.16f + 0.24f * pulse),
            radius = r * (0.72f + 0.28f * pulse),
            center = c,
        )
        drawCircle(
            color = color,
            radius = r * 0.48f,
            center = c,
        )
    }
}

@Composable
fun ThinkingDots(
    label: String,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
) {
    val phase = if (enabled) {
        val t = rememberInfiniteTransition(label = "dots")
        val v by t.animateFloat(
            initialValue = 0f,
            targetValue = (2.0 * PI).toFloat(),
            animationSpec = infiniteRepeatable(
                animation = tween(1150, easing = LinearEasing),
                repeatMode = RepeatMode.Restart,
            ),
            label = "dotsPhase",
        )
        v
    } else {
        0.8f
    }
    val colors = remember { listOf(HelpColors.Accent, HelpColors.Cyan, HelpColors.AccentText) }

    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Canvas(modifier = Modifier.size(width = 36.dp, height = 14.dp)) {
            val cy = size.height / 2f
            colors.forEachIndexed { idx, col ->
                val wave = 0.5f + 0.5f * sin(phase - idx * 0.95f)
                val alpha = 0.26f + 0.74f * wave
                val rad = (2.5f + 1.3f * wave).dp.toPx()
                drawCircle(
                    color = col.copy(alpha = alpha),
                    radius = rad,
                    center = Offset((6f + idx * 12f).dp.toPx(), cy),
                )
            }
        }
        Text(
            text = label,
            fontFamily = FontFamily.Monospace,
            fontSize = 12.sp,
            color = HelpColors.TextMuted,
        )
    }
}

/**
 * Animated travelling electric-blue/cyan shimmer along the top edge of the overlay while active.
 */
@Composable
fun TopShimmerBar(
    active: Boolean,
    animationsEnabled: Boolean,
    modifier: Modifier = Modifier,
) {
    if (!active) return
    val pos = if (animationsEnabled) {
        val t = rememberInfiniteTransition(label = "shimmer")
        val v by t.animateFloat(
            initialValue = -0.35f,
            targetValue = 1.35f,
            animationSpec = infiniteRepeatable(
                animation = tween(1250, easing = FastOutSlowInEasing),
                repeatMode = RepeatMode.Restart,
            ),
            label = "shimmerPos",
        )
        v
    } else {
        0.5f
    }

    Canvas(
        modifier = modifier
            .fillMaxWidth()
            .height(2.8.dp)
    ) {
        val w = size.width
        val span = w * 0.48f
        val cx = w * pos
        drawRect(
            brush = Brush.horizontalGradient(
                colors = listOf(
                    Color.Transparent,
                    HelpColors.Accent.copy(alpha = 0.75f),
                    HelpColors.Cyan,
                    HelpColors.Accent.copy(alpha = 0.75f),
                    Color.Transparent,
                ),
                startX = cx - span / 2f,
                endX = cx + span / 2f,
            )
        )
    }
}

@Composable
fun AnimatedStatNumber(
    target: Int,
    suffix: String = "",
    animationsEnabled: Boolean,
    modifier: Modifier = Modifier,
) {
    val value by animateIntAsState(
        targetValue = target,
        animationSpec = if (animationsEnabled) {
            tween(durationMillis = 460, easing = FastOutSlowInEasing)
        } else {
            tween(durationMillis = 0)
        },
        label = "statNumber",
    )
    Text(
        text = "$value$suffix",
        fontSize = 26.sp,
        fontWeight = FontWeight.Bold,
        letterSpacing = (-0.6).sp,
        color = HelpColors.Text,
        modifier = modifier,
    )
}

data class NavTabItem(
    val id: Int,
    val label: String,
    val icon: String,
)

/**
 * Floating obsidian bottom navigation bar with a gliding electric-blue pill & cyan glow underline.
 */
@Composable
fun SlidingBottomNavBar(
    tabs: List<NavTabItem>,
    selectedIndex: Int,
    animationsEnabled: Boolean,
    onSelect: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 14.dp, vertical = 10.dp)
            .clip(RoundedCornerShape(18.dp))
            .background(Color(0xEC0A101D))
            .border(1.dp, HelpColors.BorderStrong, RoundedCornerShape(18.dp))
            .padding(5.dp)
    ) {
        BoxWithConstraints(
            modifier = Modifier
                .fillMaxWidth()
                .height(50.dp)
        ) {
            val count = maxOf(1, tabs.size)
            val tabWidth = maxWidth / count
            val safeIndex = selectedIndex.coerceIn(0, count - 1)
            val pillOffset by animateDpAsState(
                targetValue = tabWidth * safeIndex,
                animationSpec = if (animationsEnabled) {
                    spring(dampingRatio = 0.80f, stiffness = Spring.StiffnessMediumLow)
                } else {
                    tween(0)
                },
                label = "navPillOffset",
            )

            // Gliding electric-blue pill + bottom cyan highlight
            Box(
                modifier = Modifier
                    .offset(x = pillOffset)
                    .width(tabWidth)
                    .fillMaxHeight()
                    .clip(RoundedCornerShape(13.dp))
                    .background(
                        Brush.verticalGradient(
                            listOf(
                                HelpColors.Accent.copy(alpha = 0.24f),
                                HelpColors.AccentDeep.copy(alpha = 0.14f),
                            )
                        )
                    )
                    .border(
                        1.dp,
                        HelpColors.Accent.copy(alpha = 0.54f),
                        RoundedCornerShape(13.dp),
                    )
            ) {
                Canvas(
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .fillMaxWidth()
                        .height(3.dp)
                ) {
                    val bw = minOf(size.width * 0.44f, 34.dp.toPx())
                    val cx = size.width / 2f
                    drawLine(
                        brush = Brush.horizontalGradient(
                            colors = listOf(Color.Transparent, HelpColors.Cyan, Color.Transparent),
                            startX = cx - bw / 2f,
                            endX = cx + bw / 2f,
                        ),
                        start = Offset(cx - bw / 2f, size.height - 1.dp.toPx()),
                        end = Offset(cx + bw / 2f, size.height - 1.dp.toPx()),
                        strokeWidth = 2.dp.toPx(),
                    )
                }
            }

            Row(modifier = Modifier.fillMaxWidth().fillMaxHeight()) {
                tabs.forEachIndexed { idx, tab ->
                    val selected = idx == safeIndex
                    Column(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight()
                            .clip(RoundedCornerShape(13.dp))
                            .clickable(
                                interactionSource = remember { MutableInteractionSource() },
                                indication = null,
                            ) { onSelect(idx) },
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center,
                    ) {
                        HelpGlyph(
                            kind = tab.icon,
                            tint = if (selected) Color.White else HelpColors.TextMuted,
                            size = 17.dp,
                        )
                        Spacer(Modifier.height(2.dp))
                        Text(
                            text = tab.label,
                            fontSize = 10.5.sp,
                            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                            color = if (selected) Color.White else HelpColors.TextMuted,
                            maxLines = 1,
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun SpringToastBanner(
    message: String?,
    animationsEnabled: Boolean,
    modifier: Modifier = Modifier,
) {
    AnimatedVisibility(
        visible = !message.isNullOrBlank(),
        modifier = modifier,
        enter = if (animationsEnabled) {
            slideInVertically(
                initialOffsetY = { it / 2 },
                animationSpec = spring(dampingRatio = 0.68f, stiffness = Spring.StiffnessMedium),
            ) + fadeIn(tween(150))
        } else {
            fadeIn(tween(0))
        },
        exit = if (animationsEnabled) {
            slideOutVertically(targetOffsetY = { it / 2 }, animationSpec = tween(160)) + fadeOut(tween(140))
        } else {
            fadeOut(tween(0))
        },
    ) {
        Row(
            modifier = Modifier
                .clip(RoundedCornerShape(14.dp))
                .background(Color(0xF5111B30))
                .border(1.dp, HelpColors.Accent.copy(alpha = 0.55f), RoundedCornerShape(14.dp))
                .padding(horizontal = 14.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            PulsingDot(color = HelpColors.Cyan, size = 8.dp, enabled = animationsEnabled)
            Text(
                text = message.orEmpty(),
                color = HelpColors.Text,
                fontSize = 12.5.sp,
                fontWeight = FontWeight.Medium,
            )
        }
    }
}
