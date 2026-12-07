package com.helpagent.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

object HelpColors {
    val Bg = Color(0xFF06080F)
    val BgDeep = Color(0xFF04060B)
    val Surface = Color(0xFF0C111E)
    val SurfaceTop = Color(0xFF111828)
    val SurfaceBottom = Color(0xFF0B101C)
    val SurfaceRaised = Color(0xFF161E32)
    val SurfaceMuted = Color(0xFF0E1424)
    val GlassCard = Color(0xF00B1120)
    val Border = Color(0x288CA5E1)
    val BorderStrong = Color(0x458CA5E1)

    val Accent = Color(0xFF3B82F6)
    val AccentBright = Color(0xFF5C9BFA)
    val AccentDeep = Color(0xFF2570EB)
    val AccentText = Color(0xFF93B4FD)
    val Cyan = Color(0xFF38CFFF)
    val CyanSoft = Color(0xFF7DD3FC)

    val Text = Color(0xFFF1F5F9)
    val TextMuted = Color(0xFF94A3B8)
    val TextFaint = Color(0xFF64748B)

    val Success = Color(0xFF34D399)
    val SuccessText = Color(0xFF6EE7B7)
    val Warning = Color(0xFFFBBF24)
    val WarningText = Color(0xFFFDE68A)
    val Danger = Color(0xFFF87171)
    val DangerText = Color(0xFFFCA5A5)
}

private val HelpDarkScheme = darkColorScheme(
    primary = HelpColors.Accent,
    onPrimary = Color.White,
    secondary = HelpColors.Cyan,
    onSecondary = Color(0xFF031524),
    tertiary = HelpColors.AccentText,
    background = HelpColors.Bg,
    onBackground = HelpColors.Text,
    surface = HelpColors.Surface,
    onSurface = HelpColors.Text,
    surfaceVariant = HelpColors.SurfaceRaised,
    onSurfaceVariant = HelpColors.TextMuted,
    outline = HelpColors.Border,
    error = HelpColors.Danger,
    onError = Color.White,
)

private val HelpTypography = Typography(
    displaySmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 28.sp,
        lineHeight = 34.sp,
        letterSpacing = (-0.6).sp,
        color = HelpColors.Text,
    ),
    headlineMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 22.sp,
        lineHeight = 28.sp,
        letterSpacing = (-0.4).sp,
        color = HelpColors.Text,
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 15.5.sp,
        lineHeight = 21.sp,
        color = HelpColors.Text,
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp,
        color = HelpColors.Text,
    ),
    bodySmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 12.5.sp,
        lineHeight = 18.sp,
        color = HelpColors.TextMuted,
    ),
    labelMedium = TextStyle(
        fontFamily = FontFamily.Monospace,
        fontWeight = FontWeight.SemiBold,
        fontSize = 11.sp,
        letterSpacing = 0.4.sp,
        color = HelpColors.TextMuted,
    ),
)

@Composable
fun HelpAgentTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = HelpDarkScheme,
        typography = HelpTypography,
        content = content,
    )
}
