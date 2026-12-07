package com.helpagent.app.ui.components

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.ui.theme.HelpColors
import com.helpagent.app.ui.theme.HelpGlyph

@Composable
fun GlassCard(
    modifier: Modifier = Modifier,
    padding: Dp = 16.dp,
    cornerRadius: Dp = 16.dp,
    highlighted: Boolean = false,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val shape = RoundedCornerShape(cornerRadius)
    val borderColor = if (highlighted) HelpColors.Accent.copy(alpha = 0.62f) else HelpColors.Border
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (onClick != null && pressed) 0.985f else 1f,
        animationSpec = tween(90),
        label = "cardScale",
    )

    Column(
        modifier = modifier
            .graphicsLayer { scaleX = scale; scaleY = scale }
            .clip(shape)
            .background(
                Brush.verticalGradient(
                    if (highlighted) {
                        listOf(Color(0xFF14213A), Color(0xFF0B1324))
                    } else {
                        listOf(HelpColors.SurfaceTop, HelpColors.SurfaceBottom)
                    }
                )
            )
            .border(1.dp, borderColor, shape)
            .then(
                if (onClick != null) {
                    Modifier.clickable(interactionSource = interaction, indication = null, onClick = onClick)
                } else {
                    Modifier
                }
            )
            .padding(padding),
        content = content,
    )
}

@Composable
fun EyebrowLabel(text: String, modifier: Modifier = Modifier, color: Color = HelpColors.AccentText) {
    Text(
        text = text.uppercase(),
        fontFamily = FontFamily.Monospace,
        fontSize = 10.5.sp,
        fontWeight = FontWeight.SemiBold,
        letterSpacing = 1.2.sp,
        color = color,
        modifier = modifier,
    )
}

@Composable
fun FieldLabel(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text,
        fontSize = 11.5.sp,
        fontWeight = FontWeight.SemiBold,
        letterSpacing = 0.2.sp,
        color = HelpColors.TextMuted,
        modifier = modifier,
    )
}

@Composable
fun StatusBadge(
    text: String,
    tone: String = "accent",
    modifier: Modifier = Modifier,
) {
    val (bg, border, fg) = when (tone) {
        "success" -> Triple(Color(0x2234D399), Color(0x6634D399), HelpColors.SuccessText)
        "warning" -> Triple(Color(0x22FBBF24), Color(0x66FBBF24), HelpColors.WarningText)
        "danger", "error" -> Triple(Color(0x22F87171), Color(0x66F87171), HelpColors.DangerText)
        "cyan" -> Triple(Color(0x2238CFFF), Color(0x6638CFFF), HelpColors.CyanSoft)
        "neutral" -> Triple(Color(0xB4131A2B), Color(0x348CA5E1), HelpColors.TextMuted)
        else -> Triple(Color(0x2A3B82F6), Color(0x703B82F6), HelpColors.AccentText)
    }
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(10.dp))
            .background(bg)
            .border(1.dp, border, RoundedCornerShape(10.dp))
            .padding(horizontal = 9.dp, vertical = 3.5.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = text,
            fontFamily = FontFamily.Monospace,
            fontSize = 10.5.sp,
            fontWeight = FontWeight.SemiBold,
            color = fg,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
fun IconTile(
    icon: String,
    tone: String = "accent",
    size: Dp = 36.dp,
    iconSize: Dp = 17.dp,
    modifier: Modifier = Modifier,
) {
    val (bg, border, tint) = when (tone) {
        "cyan" -> Triple(Color(0x2238CFFF), Color(0x5A38CFFF), HelpColors.Cyan)
        "success" -> Triple(Color(0x2034D399), Color(0x5534D399), HelpColors.Success)
        else -> Triple(Color(0x223B82F6), Color(0x5C3B82F6), HelpColors.AccentText)
    }
    Box(
        modifier = modifier
            .size(size)
            .clip(RoundedCornerShape(10.dp))
            .background(bg)
            .border(1.dp, border, RoundedCornerShape(10.dp)),
        contentAlignment = Alignment.Center,
    ) {
        HelpGlyph(kind = icon, tint = tint, size = iconSize)
    }
}

@Composable
fun PrimaryGlowButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    icon: String? = null,
    enabled: Boolean = true,
    compact: Boolean = false,
) {
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val scale by animateFloatAsState(
        targetValue = if (enabled && pressed) 0.96f else 1f,
        animationSpec = tween(80),
        label = "btnScale",
    )
    val shape = RoundedCornerShape(if (compact) 10.dp else 11.dp)

    Row(
        modifier = modifier
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
                alpha = if (enabled) 1f else 0.45f
            }
            .then(
                if (enabled) {
                    Modifier.shadow(
                        elevation = if (compact) 6.dp else 12.dp,
                        shape = shape,
                        ambientColor = HelpColors.Accent,
                        spotColor = HelpColors.Accent,
                    )
                } else {
                    Modifier
                }
            )
            .clip(shape)
            .background(
                Brush.verticalGradient(
                    listOf(Color(0xFF4A8DF8), Color(0xFF2B74EE))
                )
            )
            .border(1.dp, Color(0xFF6BA4FA), shape)
            .clickable(enabled = enabled, interactionSource = interaction, indication = null, onClick = onClick)
            .padding(
                horizontal = if (compact) 12.dp else 16.dp,
                vertical = if (compact) 7.dp else 10.dp,
            ),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Center,
    ) {
        if (icon != null) {
            HelpGlyph(kind = icon, tint = Color.White, size = if (compact) 14.dp else 15.dp)
            Spacer(Modifier.width(6.dp))
        }
        Text(
            text = text,
            color = Color.White,
            fontSize = if (compact) 12.sp else 13.sp,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
fun SecondaryGlassButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    icon: String? = null,
    iconTint: Color = HelpColors.AccentText,
    enabled: Boolean = true,
    compact: Boolean = false,
) {
    val shape = RoundedCornerShape(if (compact) 10.dp else 11.dp)
    Row(
        modifier = modifier
            .graphicsLayer { alpha = if (enabled) 1f else 0.45f }
            .clip(shape)
            .background(Color(0xCC11192B))
            .border(1.dp, HelpColors.BorderStrong, shape)
            .clickable(enabled = enabled, onClick = onClick)
            .padding(
                horizontal = if (compact) 11.dp else 14.dp,
                vertical = if (compact) 7.dp else 10.dp,
            ),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Center,
    ) {
        if (icon != null) {
            HelpGlyph(kind = icon, tint = iconTint, size = if (compact) 13.dp else 15.dp)
            Spacer(Modifier.width(6.dp))
        }
        Text(
            text = text,
            color = HelpColors.Text,
            fontSize = if (compact) 12.sp else 13.sp,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
fun InlineAlert(
    message: String,
    tone: String = "info",
    actionLabel: String? = null,
    onAction: (() -> Unit)? = null,
    modifier: Modifier = Modifier,
) {
    if (message.isBlank()) return
    val (bg, border, fg) = when (tone) {
        "success" -> Triple(Color(0x1E34D399), Color(0x5534D399), HelpColors.SuccessText)
        "warning" -> Triple(Color(0x1EFBBF24), Color(0x55FBBF24), HelpColors.WarningText)
        "error", "danger" -> Triple(Color(0x1EF87171), Color(0x55F87171), HelpColors.DangerText)
        else -> Triple(Color(0x1E3B82F6), Color(0x553B82F6), HelpColors.AccentText)
    }
    Row(
        modifier = modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(11.dp))
            .background(bg)
            .border(1.dp, border, RoundedCornerShape(11.dp))
            .padding(horizontal = 12.dp, vertical = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(
            text = message,
            color = fg,
            fontSize = 12.sp,
            lineHeight = 16.5.sp,
            modifier = Modifier.weight(1f),
        )
        if (!actionLabel.isNullOrBlank() && onAction != null) {
            Text(
                text = actionLabel,
                color = Color.White,
                fontSize = 11.5.sp,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier
                    .clip(RoundedCornerShape(7.dp))
                    .background(HelpColors.Accent.copy(alpha = 0.35f))
                    .border(1.dp, HelpColors.Accent.copy(alpha = 0.65f), RoundedCornerShape(7.dp))
                    .clickable(onClick = onAction)
                    .padding(horizontal = 9.dp, vertical = 4.dp),
            )
        }
    }
}

@Composable
fun KeyCapChip(text: String, accent: Boolean = false) {
    val bg = if (accent) HelpColors.Accent.copy(alpha = 0.22f) else HelpColors.SurfaceRaised
    val border = if (accent) HelpColors.Accent.copy(alpha = 0.65f) else HelpColors.BorderStrong
    val fg = if (accent) HelpColors.AccentText else HelpColors.Text
    Box(
        modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .background(bg)
            .border(1.dp, border, RoundedCornerShape(6.dp))
            .padding(horizontal = 7.dp, vertical = 2.5.dp),
    ) {
        Text(
            text = text,
            fontFamily = FontFamily.Monospace,
            fontSize = 10.sp,
            fontWeight = FontWeight.SemiBold,
            color = fg,
        )
    }
}
