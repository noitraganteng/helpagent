package com.helpagent.app.ui.theme

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * Glowing electric-blue & cyan eye brand mark echoing HelpAgent's desktop identity.
 */
@Composable
fun BrandEyeMark(
    modifier: Modifier = Modifier,
    size: Dp = 28.dp,
) {
    Canvas(modifier = modifier.size(size)) {
        val w = this.size.width
        val h = this.size.height
        val cx = w / 2f
        val cy = h / 2f

        // Ambient electric-blue/cyan aura
        drawCircle(
            brush = Brush.radialGradient(
                colors = listOf(
                    HelpColors.Cyan.copy(alpha = 0.34f),
                    HelpColors.Accent.copy(alpha = 0.16f),
                    Color.Transparent,
                ),
                center = Offset(cx, cy),
                radius = w * 0.56f,
            ),
            radius = w * 0.56f,
            center = Offset(cx, cy),
        )

        val eyePath = Path().apply {
            moveTo(w * 0.10f, cy)
            cubicTo(w * 0.25f, h * 0.22f, w * 0.40f, h * 0.18f, cx, h * 0.18f)
            cubicTo(w * 0.60f, h * 0.18f, w * 0.75f, h * 0.22f, w * 0.90f, cy)
            cubicTo(w * 0.75f, h * 0.78f, w * 0.60f, h * 0.82f, cx, h * 0.82f)
            cubicTo(w * 0.40f, h * 0.82f, w * 0.25f, h * 0.78f, w * 0.10f, cy)
            close()
        }
        drawPath(eyePath, color = Color(0xFF0C1528))
        drawPath(
            eyePath,
            brush = Brush.linearGradient(
                colors = listOf(HelpColors.Accent, HelpColors.Cyan, HelpColors.AccentBright),
                start = Offset(0f, 0f),
                end = Offset(w, h),
            ),
            style = Stroke(width = w * 0.085f, cap = StrokeCap.Round, join = StrokeJoin.Round),
        )

        // Iris
        drawCircle(
            color = HelpColors.Cyan.copy(alpha = 0.24f),
            radius = w * 0.19f,
            center = Offset(cx, cy),
        )
        drawCircle(
            color = HelpColors.Cyan,
            radius = w * 0.19f,
            center = Offset(cx, cy),
            style = Stroke(width = w * 0.055f),
        )

        // Pupil + specular highlight
        drawCircle(
            color = Color(0xFFE0F2FE),
            radius = w * 0.088f,
            center = Offset(cx, cy),
        )
        drawCircle(
            color = Color.White,
            radius = w * 0.036f,
            center = Offset(cx + w * 0.06f, cy - h * 0.055f),
        )
    }
}

/**
 * Lightweight, ultra-crisp vector glyph renderer eliminating the heavy material-icons-extended artifact.
 */
@Composable
fun HelpGlyph(
    kind: String,
    tint: Color,
    modifier: Modifier = Modifier,
    size: Dp = 18.dp,
    strokeWidth: Float = 1.85f,
) {
    Canvas(modifier = modifier.size(size)) {
        val u = this.size.minDimension / 24f
        val stroke = Stroke(
            width = strokeWidth * u,
            cap = StrokeCap.Round,
            join = StrokeJoin.Round,
        )
        when (kind) {
            "eye" -> {
                val p = Path().apply {
                    moveTo(2.2f * u, 12f * u)
                    cubicTo(5f * u, 6.8f * u, 8.2f * u, 5.2f * u, 12f * u, 5.2f * u)
                    cubicTo(15.8f * u, 5.2f * u, 19f * u, 6.8f * u, 21.8f * u, 12f * u)
                    cubicTo(19f * u, 17.2f * u, 15.8f * u, 18.8f * u, 12f * u, 18.8f * u)
                    cubicTo(8.2f * u, 18.8f * u, 5f * u, 17.2f * u, 2.2f * u, 12f * u)
                    close()
                }
                drawPath(p, tint, style = stroke)
                drawCircle(tint, radius = 2.9f * u, center = Offset(12f * u, 12f * u), style = stroke)
            }
            "eye_off" -> {
                val p = Path().apply {
                    moveTo(3f * u, 12f * u)
                    cubicTo(6f * u, 7f * u, 9f * u, 5.5f * u, 12f * u, 5.5f * u)
                    cubicTo(15f * u, 5.5f * u, 18f * u, 7f * u, 21f * u, 12f * u)
                    cubicTo(18f * u, 17f * u, 15f * u, 18.5f * u, 12f * u, 18.5f * u)
                    cubicTo(9f * u, 18.5f * u, 6f * u, 17f * u, 3f * u, 12f * u)
                }
                drawPath(p, tint.copy(alpha = 0.85f), style = stroke)
                drawLine(tint, Offset(4f * u, 4f * u), Offset(20f * u, 20f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "scan" -> {
                // Four corner brackets + horizontal scan line
                val corners = Path().apply {
                    moveTo(4f * u, 8.5f * u); lineTo(4f * u, 5.5f * u); quadraticTo(4f * u, 4f * u, 5.5f * u, 4f * u); lineTo(8.5f * u, 4f * u)
                    moveTo(15.5f * u, 4f * u); lineTo(18.5f * u, 4f * u); quadraticTo(20f * u, 4f * u, 20f * u, 5.5f * u); lineTo(20f * u, 8.5f * u)
                    moveTo(20f * u, 15.5f * u); lineTo(20f * u, 18.5f * u); quadraticTo(20f * u, 20f * u, 18.5f * u, 20f * u); lineTo(15.5f * u, 20f * u)
                    moveTo(8.5f * u, 20f * u); lineTo(5.5f * u, 20f * u); quadraticTo(4f * u, 20f * u, 4f * u, 18.5f * u); lineTo(4f * u, 15.5f * u)
                }
                drawPath(corners, tint, style = stroke)
                drawLine(tint, Offset(6.5f * u, 12f * u), Offset(17.5f * u, 12f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "region" -> {
                drawRoundRect(
                    tint,
                    topLeft = Offset(4f * u, 5f * u),
                    size = Size(13f * u, 11f * u),
                    cornerRadius = CornerRadius(2f * u, 2f * u),
                    style = stroke,
                )
                drawLine(tint, Offset(17f * u, 19f * u), Offset(21f * u, 19f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                drawLine(tint, Offset(19f * u, 17f * u), Offset(19f * u, 21f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "spark" -> {
                val p = Path().apply {
                    moveTo(12f * u, 2.8f * u)
                    quadraticTo(12.6f * u, 11.4f * u, 21.2f * u, 12f * u)
                    quadraticTo(12.6f * u, 12.6f * u, 12f * u, 21.2f * u)
                    quadraticTo(11.4f * u, 12.6f * u, 2.8f * u, 12f * u)
                    quadraticTo(11.4f * u, 11.4f * u, 12f * u, 2.8f * u)
                    close()
                }
                drawPath(p, tint, style = stroke)
            }
            "bolt" -> {
                val p = Path().apply {
                    moveTo(13.2f * u, 2.8f * u)
                    lineTo(5.5f * u, 13.2f * u)
                    lineTo(11.6f * u, 13.2f * u)
                    lineTo(10.8f * u, 21.2f * u)
                    lineTo(18.5f * u, 10.8f * u)
                    lineTo(12.4f * u, 10.8f * u)
                    close()
                }
                drawPath(p, tint, style = stroke)
            }
            "list" -> {
                for (row in listOf(7f, 12f, 17f)) {
                    drawCircle(tint, radius = 1.2f * u, center = Offset(4.8f * u, row * u))
                    drawLine(tint, Offset(8.5f * u, row * u), Offset(19.5f * u, row * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                }
            }
            "chat" -> {
                val p = Path().apply {
                    moveTo(4f * u, 6.5f * u)
                    quadraticTo(4f * u, 4.5f * u, 6f * u, 4.5f * u)
                    lineTo(18f * u, 4.5f * u)
                    quadraticTo(20f * u, 4.5f * u, 20f * u, 6.5f * u)
                    lineTo(20f * u, 15.2f * u)
                    quadraticTo(20f * u, 17.2f * u, 18f * u, 17.2f * u)
                    lineTo(9.4f * u, 17.2f * u)
                    lineTo(5.2f * u, 20.2f * u)
                    lineTo(5.2f * u, 17.2f * u)
                    quadraticTo(4f * u, 17.2f * u, 4f * u, 15.2f * u)
                    close()
                }
                drawPath(p, tint, style = stroke)
            }
            "pin" -> {
                drawLine(tint, Offset(8f * u, 4f * u), Offset(16f * u, 4f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                val p = Path().apply {
                    moveTo(9.5f * u, 4f * u)
                    lineTo(8.5f * u, 11f * u)
                    lineTo(6.2f * u, 13.8f * u)
                    lineTo(17.8f * u, 13.8f * u)
                    lineTo(15.5f * u, 11f * u)
                    lineTo(14.5f * u, 4f * u)
                }
                drawPath(p, tint, style = stroke)
                drawLine(tint, Offset(12f * u, 13.8f * u), Offset(12f * u, 20.5f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "grid" -> {
                val s = 6.4f * u
                val cr = CornerRadius(1.7f * u, 1.7f * u)
                drawRoundRect(tint, Offset(4f * u, 4f * u), Size(s, s), cr, style = stroke)
                drawRoundRect(tint, Offset(13.6f * u, 4f * u), Size(s, s), cr, style = stroke)
                drawRoundRect(tint, Offset(4f * u, 13.6f * u), Size(s, s), cr, style = stroke)
                drawRoundRect(tint, Offset(13.6f * u, 13.6f * u), Size(s, s), cr, style = stroke)
            }
            "settings" -> {
                // Three sleek horizontal sliders
                val rows = listOf(Pair(6.5f, 9f), Pair(12f, 15f), Pair(17.5f, 10.5f))
                for ((y, kx) in rows) {
                    drawLine(tint, Offset(3.5f * u, y * u), Offset((kx - 2.3f) * u, y * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                    drawLine(tint, Offset((kx + 2.3f) * u, y * u), Offset(20.5f * u, y * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                    drawCircle(tint, radius = 2.1f * u, center = Offset(kx * u, y * u), style = stroke)
                }
            }
            "send" -> {
                val p = Path().apply {
                    moveTo(20.5f * u, 3.8f * u)
                    lineTo(10.6f * u, 13.7f * u)
                    moveTo(20.5f * u, 3.8f * u)
                    lineTo(14.2f * u, 20.5f * u)
                    lineTo(10.6f * u, 13.7f * u)
                    lineTo(3.5f * u, 9.8f * u)
                    close()
                }
                drawPath(p, tint, style = stroke)
            }
            "paperclip" -> {
                val p = Path().apply {
                    moveTo(19.5f * u, 11.2f * u)
                    lineTo(11.3f * u, 19.4f * u)
                    cubicTo(9.1f * u, 21.6f * u, 5.5f * u, 21.6f * u, 3.4f * u, 19.4f * u)
                    cubicTo(1.2f * u, 17.2f * u, 1.2f * u, 13.6f * u, 3.4f * u, 11.4f * u)
                    lineTo(12.2f * u, 2.6f * u)
                    cubicTo(13.7f * u, 1.1f * u, 16.2f * u, 1.1f * u, 17.7f * u, 2.6f * u)
                    cubicTo(19.2f * u, 4.1f * u, 19.2f * u, 6.6f * u, 17.7f * u, 8.1f * u)
                    lineTo(9.1f * u, 16.7f * u)
                    cubicTo(8.3f * u, 17.5f * u, 7f * u, 17.5f * u, 6.2f * u, 16.7f * u)
                    cubicTo(5.4f * u, 15.9f * u, 5.4f * u, 14.6f * u, 6.2f * u, 13.8f * u)
                    lineTo(13.8f * u, 6.2f * u)
                }
                drawPath(p, tint, style = stroke)
            }
            "copy" -> {
                drawRoundRect(tint, Offset(9f * u, 9f * u), Size(11f * u, 11f * u), CornerRadius(2f * u, 2f * u), style = stroke)
                val p = Path().apply {
                    moveTo(6f * u, 15f * u)
                    lineTo(5f * u, 15f * u)
                    quadraticTo(4f * u, 15f * u, 4f * u, 14f * u)
                    lineTo(4f * u, 5f * u)
                    quadraticTo(4f * u, 4f * u, 5f * u, 4f * u)
                    lineTo(14f * u, 4f * u)
                    quadraticTo(15f * u, 4f * u, 15f * u, 5f * u)
                    lineTo(15f * u, 6f * u)
                }
                drawPath(p, tint, style = stroke)
            }
            "plus" -> {
                drawLine(tint, Offset(12f * u, 5f * u), Offset(12f * u, 19f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                drawLine(tint, Offset(5f * u, 12f * u), Offset(19f * u, 12f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "close" -> {
                drawLine(tint, Offset(6f * u, 6f * u), Offset(18f * u, 18f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                drawLine(tint, Offset(18f * u, 6f * u), Offset(6f * u, 18f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "minimize" -> {
                drawLine(tint, Offset(5.5f * u, 12f * u), Offset(18.5f * u, 12f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "expand" -> {
                val p = Path().apply {
                    moveTo(7f * u, 14f * u)
                    lineTo(12f * u, 8.5f * u)
                    lineTo(17f * u, 14f * u)
                }
                drawPath(p, tint, style = stroke)
            }
            "menu" -> {
                drawLine(tint, Offset(4f * u, 7f * u), Offset(20f * u, 7f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                drawLine(tint, Offset(4f * u, 12f * u), Offset(15.5f * u, 12f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                drawLine(tint, Offset(4f * u, 17f * u), Offset(20f * u, 17f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "clock" -> {
                drawCircle(tint, radius = 8.5f * u, center = Offset(12f * u, 12f * u), style = stroke)
                drawLine(tint, Offset(12f * u, 7.5f * u), Offset(12f * u, 12f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                drawLine(tint, Offset(12f * u, 12f * u), Offset(15.5f * u, 14f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
            }
            "check" -> {
                val p = Path().apply {
                    moveTo(4.8f * u, 12.5f * u)
                    lineTo(9.8f * u, 17.5f * u)
                    lineTo(19.2f * u, 7f * u)
                }
                drawPath(p, tint, style = stroke)
            }
            "trash" -> {
                drawLine(tint, Offset(4f * u, 6.5f * u), Offset(20f * u, 6.5f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                drawLine(tint, Offset(9f * u, 4f * u), Offset(15f * u, 4f * u), strokeWidth = stroke.width, cap = StrokeCap.Round)
                val p = Path().apply {
                    moveTo(6.5f * u, 6.5f * u)
                    lineTo(7.6f * u, 19.2f * u)
                    quadraticTo(7.8f * u, 20.5f * u, 9.2f * u, 20.5f * u)
                    lineTo(14.8f * u, 20.5f * u)
                    quadraticTo(16.2f * u, 20.5f * u, 16.4f * u, 19.2f * u)
                    lineTo(17.5f * u, 6.5f * u)
                }
                drawPath(p, tint, style = stroke)
            }
            "shield" -> {
                val p = Path().apply {
                    moveTo(12f * u, 3f * u)
                    lineTo(19.5f * u, 6f * u)
                    lineTo(19.5f * u, 11.8f * u)
                    cubicTo(19.5f * u, 16.5f * u, 16.2f * u, 19.8f * u, 12f * u, 21.2f * u)
                    cubicTo(7.8f * u, 19.8f * u, 4.5f * u, 16.5f * u, 4.5f * u, 11.8f * u)
                    lineTo(4.5f * u, 6f * u)
                    close()
                }
                drawPath(p, tint, style = stroke)
            }
            "chevron_right" -> {
                val p = Path().apply {
                    moveTo(9.5f * u, 6.5f * u)
                    lineTo(15f * u, 12f * u)
                    lineTo(9.5f * u, 17.5f * u)
                }
                drawPath(p, tint, style = stroke)
            }
            "chevron_left" -> {
                val p = Path().apply {
                    moveTo(14.5f * u, 6.5f * u)
                    lineTo(9f * u, 12f * u)
                    lineTo(14.5f * u, 17.5f * u)
                }
                drawPath(p, tint, style = stroke)
            }
            "tile" -> {
                drawRoundRect(tint, Offset(4f * u, 5f * u), Size(16f * u, 14f * u), CornerRadius(2.6f * u, 2.6f * u), style = stroke)
                drawLine(tint, Offset(4f * u, 10f * u), Offset(20f * u, 10f * u), strokeWidth = stroke.width)
                drawCircle(tint, radius = 1.2f * u, center = Offset(8f * u, 7.5f * u))
            }
            else -> {
                drawCircle(tint, radius = 6f * u, center = Offset(12f * u, 12f * u), style = stroke)
            }
        }
    }
}
