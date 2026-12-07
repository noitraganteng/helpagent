package com.helpagent.app.overlay

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.core.OverlayStage
import com.helpagent.app.core.OverlayUiState
import com.helpagent.app.ui.components.InlineAlert
import com.helpagent.app.ui.components.MarkdownText
import com.helpagent.app.ui.components.PrimaryGlowButton
import com.helpagent.app.ui.components.PulsingDot
import com.helpagent.app.ui.components.SecondaryGlassButton
import com.helpagent.app.ui.components.ThinkingDots
import com.helpagent.app.ui.components.TopShimmerBar
import com.helpagent.app.ui.theme.BrandEyeMark
import com.helpagent.app.ui.theme.HelpColors
import com.helpagent.app.ui.theme.HelpGlyph
import kotlin.math.abs
import kotlin.math.min
import kotlin.math.roundToInt

@Composable
fun FloatingOverlayContent(
    state: OverlayUiState,
    onDragBy: (dx: Float, dy: Float) -> Unit,
    onScanFullscreen: () -> Unit,
    onScanRegion: () -> Unit,
    onCollapse: () -> Unit,
    onExpand: () -> Unit,
    onDismiss: () -> Unit,
    onSelectPrompt: (String) -> Unit,
    onToggleSource: () -> Unit,
    onResendSource: (String) -> Unit,
    onNewThread: () -> Unit,
    onStop: () -> Unit,
    onSubmitFollowup: (String) -> Unit,
    onTogglePrivacy: () -> Unit,
    onOpenApp: () -> Unit,
) {
    val bgAlpha = (state.opacityPercent.coerceIn(70, 100) / 100f)

    if (state.collapsed) {
        StandbyPill(
            bgAlpha = bgAlpha,
            animationsEnabled = state.animationsEnabled,
            busy = state.busy || state.answering,
            onDragBy = onDragBy,
            onScan = onScanFullscreen,
            onExpand = onExpand,
            onDismiss = onDismiss,
        )
    } else {
        FloatingAnswerCard(
            state = state,
            bgAlpha = bgAlpha,
            onDragBy = onDragBy,
            onScanFullscreen = onScanFullscreen,
            onScanRegion = onScanRegion,
            onCollapse = onCollapse,
            onDismiss = onDismiss,
            onSelectPrompt = onSelectPrompt,
            onToggleSource = onToggleSource,
            onResendSource = onResendSource,
            onNewThread = onNewThread,
            onStop = onStop,
            onSubmitFollowup = onSubmitFollowup,
            onTogglePrivacy = onTogglePrivacy,
            onOpenApp = onOpenApp,
        )
    }
}

@Composable
private fun StandbyPill(
    bgAlpha: Float,
    animationsEnabled: Boolean,
    busy: Boolean,
    onDragBy: (Float, Float) -> Unit,
    onScan: () -> Unit,
    onExpand: () -> Unit,
    onDismiss: () -> Unit,
) {
    val shape = RoundedCornerShape(26.dp)
    Row(
        modifier = Modifier
            .padding(6.dp)
            .shadow(14.dp, shape, ambientColor = HelpColors.Accent, spotColor = Color.Black)
            .clip(shape)
            .background(Color(0xFF0A101E).copy(alpha = bgAlpha))
            .border(
                width = 1.1.dp,
                brush = Brush.horizontalGradient(
                    listOf(
                        HelpColors.Accent.copy(alpha = 0.65f),
                        HelpColors.Cyan.copy(alpha = 0.55f),
                        HelpColors.Accent.copy(alpha = 0.55f),
                    )
                ),
                shape = shape,
            )
            .pointerInput(Unit) {
                detectDragGestures { change, dragAmount ->
                    change.consume()
                    onDragBy(dragAmount.x, dragAmount.y)
                }
            }
            .padding(start = 10.dp, end = 6.dp, top = 6.dp, bottom = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        BrandEyeMark(size = 20.dp)
        PulsingDot(
            color = if (busy) HelpColors.Cyan else HelpColors.Success,
            size = 9.dp,
            enabled = animationsEnabled,
        )
        Text(
            text = if (busy) "Working…" else "Standby",
            color = HelpColors.Text,
            fontSize = 12.5.sp,
            fontWeight = FontWeight.SemiBold,
        )
        PrimaryGlowButton(
            text = "Scan",
            onClick = onScan,
            compact = true,
        )
        Box(
            modifier = Modifier
                .size(28.dp)
                .clip(RoundedCornerShape(14.dp))
                .clickable(onClick = onExpand),
            contentAlignment = Alignment.Center,
        ) {
            HelpGlyph("expand", tint = HelpColors.TextMuted, size = 15.dp)
        }
        Box(
            modifier = Modifier
                .size(26.dp)
                .clip(RoundedCornerShape(13.dp))
                .clickable(onClick = onDismiss),
            contentAlignment = Alignment.Center,
        ) {
            HelpGlyph("close", tint = HelpColors.TextFaint, size = 13.dp)
        }
    }
}

@Composable
private fun FloatingAnswerCard(
    state: OverlayUiState,
    bgAlpha: Float,
    onDragBy: (Float, Float) -> Unit,
    onScanFullscreen: () -> Unit,
    onScanRegion: () -> Unit,
    onCollapse: () -> Unit,
    onDismiss: () -> Unit,
    onSelectPrompt: (String) -> Unit,
    onToggleSource: () -> Unit,
    onResendSource: (String) -> Unit,
    onNewThread: () -> Unit,
    onStop: () -> Unit,
    onSubmitFollowup: (String) -> Unit,
    onTogglePrivacy: () -> Unit,
    onOpenApp: () -> Unit,
) {
    val shape = RoundedCornerShape(18.dp)
    val active = state.busy || state.answering
    val clipboard = LocalClipboardManager.current
    var copiedAnswer by remember(state.answerText) { mutableStateOf(false) }
    var followup by remember { mutableStateOf("") }
    var editableSource by remember(state.sourceText) { mutableStateOf(state.sourceText) }

    Column(
        modifier = Modifier
            .padding(6.dp)
            .fillMaxWidth()
            .shadow(20.dp, shape, ambientColor = HelpColors.Accent, spotColor = Color.Black)
            .clip(shape)
            .background(Color(0xFF090F1D).copy(alpha = bgAlpha))
            .border(
                width = 1.2.dp,
                brush = Brush.verticalGradient(
                    listOf(
                        if (active) HelpColors.Cyan.copy(alpha = 0.8f) else HelpColors.Accent.copy(alpha = 0.65f),
                        HelpColors.Accent.copy(alpha = 0.30f),
                    )
                ),
                shape = shape,
            )
    ) {
        TopShimmerBar(active = active, animationsEnabled = state.animationsEnabled)

        // Draggable header bar
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(Color(0xFF0E1629).copy(alpha = 0.72f))
                .pointerInput(Unit) {
                    detectDragGestures { change, dragAmount ->
                        change.consume()
                        onDragBy(dragAmount.x, dragAmount.y)
                    }
                }
                .padding(horizontal = 12.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(7.dp),
        ) {
            BrandEyeMark(
                size = 20.dp,
                modifier = Modifier.clickable(onClick = onOpenApp),
            )
            Text(
                text = state.activePrompt.title,
                color = Color.White,
                fontSize = 12.5.sp,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            // Engine pill
            Box(
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .background(HelpColors.Accent.copy(alpha = 0.18f))
                    .border(1.dp, HelpColors.Accent.copy(alpha = 0.50f), RoundedCornerShape(8.dp))
                    .padding(horizontal = 6.dp, vertical = 2.5.dp),
            ) {
                Text(
                    text = if (state.captureEngine == "vision") "✦ AI" else "OCR",
                    fontFamily = FontFamily.Monospace,
                    fontSize = 9.5.sp,
                    fontWeight = FontWeight.Bold,
                    color = HelpColors.AccentText,
                )
            }
            // Region capture icon
            Box(
                modifier = Modifier
                    .size(28.dp)
                    .clip(RoundedCornerShape(8.dp))
                    .background(Color(0xFF131D33))
                    .border(1.dp, HelpColors.Border, RoundedCornerShape(8.dp))
                    .clickable(enabled = !active, onClick = onScanRegion),
                contentAlignment = Alignment.Center,
            ) {
                HelpGlyph("region", tint = if (active) HelpColors.TextFaint else HelpColors.AccentText, size = 14.dp)
            }
            PrimaryGlowButton(
                text = "Scan",
                onClick = onScanFullscreen,
                enabled = !active,
                compact = true,
            )
            Box(
                modifier = Modifier
                    .size(26.dp)
                    .clip(RoundedCornerShape(7.dp))
                    .clickable(onClick = onCollapse),
                contentAlignment = Alignment.Center,
            ) {
                HelpGlyph("minimize", tint = HelpColors.TextMuted, size = 14.dp)
            }
            Box(
                modifier = Modifier
                    .size(24.dp)
                    .clip(RoundedCornerShape(7.dp))
                    .clickable(onClick = onDismiss),
                contentAlignment = Alignment.Center,
            ) {
                HelpGlyph("close", tint = HelpColors.TextFaint, size = 13.dp)
            }
        }

        // Prompt chips strip
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 12.dp, vertical = 7.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            state.prompts.forEach { prompt ->
                val selected = prompt.id == state.activePrompt.id
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(10.dp))
                        .background(
                            if (selected) HelpColors.Accent.copy(alpha = 0.24f) else Color(0xFF10182B)
                        )
                        .border(
                            1.dp,
                            if (selected) HelpColors.Accent.copy(alpha = 0.7f) else HelpColors.Border,
                            RoundedCornerShape(10.dp),
                        )
                        .clickable { onSelectPrompt(prompt.id) }
                        .padding(horizontal = 9.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    HelpGlyph(
                        kind = prompt.icon,
                        tint = if (selected) HelpColors.Cyan else HelpColors.TextFaint,
                        size = 11.dp,
                    )
                    Text(
                        text = prompt.shortLabel,
                        fontSize = 11.sp,
                        fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                        color = if (selected) Color.White else HelpColors.TextMuted,
                    )
                }
            }
        }

        // Notice banner if present
        if (state.noticeText.isNotBlank()) {
            InlineAlert(
                message = state.noticeText,
                tone = state.noticeTone,
                modifier = Modifier.padding(horizontal = 12.dp, vertical = 3.dp),
            )
        }

        // Main stage body (Idle / Reading / Answer)
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 138.dp, max = 285.dp)
                .padding(horizontal = 12.dp, vertical = 4.dp)
        ) {
            AnimatedContent(
                targetState = state.stage,
                transitionSpec = {
                    if (state.animationsEnabled) {
                        fadeIn(tween(170)) togetherWith fadeOut(tween(110))
                    } else {
                        fadeIn(tween(0)) togetherWith fadeOut(tween(0))
                    }
                },
                label = "overlayStage",
            ) { stage ->
                when (stage) {
                    OverlayStage.IDLE -> {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 14.dp, horizontal = 6.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            Text(
                                text = "Ready to capture your screen",
                                color = Color.White,
                                fontSize = 14.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                            Text(
                                text = state.activePrompt.instruction,
                                color = HelpColors.TextMuted,
                                fontSize = 11.8.sp,
                                lineHeight = 16.5.sp,
                                maxLines = 3,
                                overflow = TextOverflow.Ellipsis,
                            )
                            Row(
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                PrimaryGlowButton(
                                    text = "Scan screen",
                                    icon = "scan",
                                    onClick = onScanFullscreen,
                                    compact = true,
                                )
                                SecondaryGlassButton(
                                    text = "Select region",
                                    icon = "region",
                                    onClick = onScanRegion,
                                    compact = true,
                                )
                            }
                        }
                    }

                    OverlayStage.READING -> {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 14.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            ThinkingDots(
                                label = state.thinkingLabel,
                                enabled = state.animationsEnabled,
                            )
                            if (state.readingHint.isNotBlank()) {
                                Text(
                                    text = state.readingHint,
                                    fontFamily = FontFamily.Monospace,
                                    fontSize = 11.sp,
                                    color = HelpColors.TextFaint,
                                )
                            }
                            if (state.answering) {
                                Spacer(Modifier.height(10.dp))
                                Box(modifier = Modifier.fillMaxWidth(), contentAlignment = Alignment.CenterEnd) {
                                    Text(
                                        text = "Stop",
                                        color = HelpColors.DangerText,
                                        fontSize = 11.5.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        modifier = Modifier
                                            .clip(RoundedCornerShape(8.dp))
                                            .background(Color(0x2AF87171))
                                            .border(1.dp, Color(0x70F87171), RoundedCornerShape(8.dp))
                                            .clickable(onClick = onStop)
                                            .padding(horizontal = 12.dp, vertical = 5.dp),
                                    )
                                }
                            }
                        }
                    }

                    OverlayStage.ANSWER -> {
                        Column(
                            modifier = Modifier.fillMaxWidth(),
                            verticalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                            ) {
                                Text(
                                    text = "✦ ANSWER",
                                    fontFamily = FontFamily.Monospace,
                                    fontSize = 10.sp,
                                    fontWeight = FontWeight.Bold,
                                    letterSpacing = 0.8.sp,
                                    color = HelpColors.AccentText,
                                    modifier = Modifier.weight(1f),
                                )
                                if (state.sourceText.isNotBlank()) {
                                    MiniOverlayAction(
                                        label = "Source",
                                        active = state.sourceOpen,
                                        onClick = onToggleSource,
                                    )
                                }
                                MiniOverlayAction(label = "New", onClick = onNewThread)
                                MiniOverlayAction(
                                    label = if (copiedAnswer) "Copied" else "Copy",
                                    active = copiedAnswer,
                                    onClick = {
                                        clipboard.setText(AnnotatedString(state.answerText))
                                        copiedAnswer = true
                                    },
                                )
                            }

                            AnimatedVisibility(
                                visible = state.sourceOpen && state.sourceText.isNotBlank(),
                                enter = if (state.animationsEnabled) expandVertically(tween(180)) + fadeIn(tween(150)) else fadeIn(tween(0)),
                                exit = if (state.animationsEnabled) shrinkVertically(tween(150)) + fadeOut(tween(120)) else fadeOut(tween(0)),
                            ) {
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clip(RoundedCornerShape(9.dp))
                                        .background(Color(0xFF070C16))
                                        .border(1.dp, HelpColors.Border, RoundedCornerShape(9.dp))
                                        .padding(8.dp),
                                    verticalArrangement = Arrangement.spacedBy(6.dp),
                                ) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically,
                                    ) {
                                        Text(
                                            text = state.ocrSummary.ifBlank { "Captured source" },
                                            fontFamily = FontFamily.Monospace,
                                            fontSize = 9.5.sp,
                                            color = HelpColors.TextFaint,
                                        )
                                        if (state.captureEngine == "ocr") {
                                            Text(
                                                text = "Re-send",
                                                fontSize = 10.5.sp,
                                                fontWeight = FontWeight.SemiBold,
                                                color = HelpColors.Cyan,
                                                modifier = Modifier.clickable { onResendSource(editableSource) },
                                            )
                                        }
                                    }
                                    BasicTextField(
                                        value = editableSource,
                                        onValueChange = { editableSource = it },
                                        readOnly = state.captureEngine != "ocr",
                                        textStyle = TextStyle(
                                            fontFamily = FontFamily.Monospace,
                                            fontSize = 11.sp,
                                            color = HelpColors.TextMuted,
                                            lineHeight = 15.sp,
                                        ),
                                        cursorBrush = SolidColor(HelpColors.Cyan),
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .heightIn(max = 78.dp)
                                            .verticalScroll(rememberScrollState()),
                                    )
                                }
                            }

                            if (state.answerStatus == "error" && state.answerError.isNotBlank()) {
                                InlineAlert(message = state.answerError, tone = "error")
                            }

                            val answerScroll = rememberScrollState()
                            LaunchedEffect(state.answerText.length, state.answering) {
                                if (state.answering) {
                                    answerScroll.scrollTo(answerScroll.maxValue)
                                }
                            }
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .heightIn(max = if (state.sourceOpen) 150.dp else 235.dp)
                                    .verticalScroll(answerScroll)
                                    .padding(bottom = 4.dp)
                            ) {
                                MarkdownText(
                                    markdown = state.answerText.ifBlank { "Waiting for reply…" },
                                    fontSize = 12.8.sp,
                                    lineHeight = 18.5.sp,
                                    selectable = false,
                                )
                            }

                            if (state.answering) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    ThinkingDots("streaming..", enabled = state.animationsEnabled)
                                    Text(
                                        text = "Stop",
                                        color = HelpColors.DangerText,
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        modifier = Modifier
                                            .clip(RoundedCornerShape(7.dp))
                                            .background(Color(0x28F87171))
                                            .border(1.dp, Color(0x66F87171), RoundedCornerShape(7.dp))
                                            .clickable(onClick = onStop)
                                            .padding(horizontal = 10.dp, vertical = 3.dp),
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }

        // Follow-up input box
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 12.dp, vertical = 6.dp)
                .clip(RoundedCornerShape(11.dp))
                .background(Color(0xFF0C1425))
                .border(1.dp, HelpColors.BorderStrong, RoundedCornerShape(11.dp))
                .padding(horizontal = 11.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Box(modifier = Modifier.weight(1f)) {
                if (followup.isEmpty()) {
                    Text(
                        text = "Ask a follow-up…",
                        color = HelpColors.TextFaint,
                        fontSize = 12.2.sp,
                    )
                }
                BasicTextField(
                    value = followup,
                    onValueChange = { followup = it },
                    singleLine = true,
                    textStyle = TextStyle(color = HelpColors.Text, fontSize = 12.4.sp),
                    cursorBrush = SolidColor(HelpColors.Cyan),
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                    keyboardActions = KeyboardActions(
                        onSend = {
                            if (followup.isNotBlank() && !active) {
                                onSubmitFollowup(followup)
                                followup = ""
                            }
                        }
                    ),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            Box(
                modifier = Modifier
                    .size(26.dp)
                    .clip(RoundedCornerShape(7.dp))
                    .background(
                        if (followup.isNotBlank() && !active) HelpColors.Accent else Color.Transparent
                    )
                    .clickable(enabled = followup.isNotBlank() && !active) {
                        onSubmitFollowup(followup)
                        followup = ""
                    },
                contentAlignment = Alignment.Center,
            ) {
                HelpGlyph(
                    kind = "send",
                    tint = if (followup.isNotBlank() && !active) Color.White else HelpColors.TextFaint,
                    size = 13.dp,
                )
            }
        }

        // Footer meta & FLAG_SECURE privacy toggle
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(Color(0xFF070C17).copy(alpha = 0.72f))
                .padding(horizontal = 12.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            val meta = buildString {
                if (state.lastDimensions.isNotBlank()) {
                    append("captured · ${state.lastDimensions}")
                } else {
                    append(if (state.captureEngine == "vision") "ready · vision" else "ready · local OCR")
                }
                if (state.turnCount > 0) append(" · ${state.turnCount}t")
            }
            Text(
                text = meta,
                fontFamily = FontFamily.Monospace,
                fontSize = 10.sp,
                color = HelpColors.TextFaint,
            )
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(7.dp))
                    .clickable(onClick = onTogglePrivacy)
                    .padding(horizontal = 4.dp, vertical = 1.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                HelpGlyph(
                    kind = if (state.privacyEnabled) "eye_off" else "eye",
                    tint = if (state.privacyEnabled) HelpColors.AccentText else HelpColors.Warning,
                    size = 12.dp,
                )
                Text(
                    text = if (state.privacyEnabled) "only you see this" else "screen visible",
                    fontFamily = FontFamily.Monospace,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.Medium,
                    color = if (state.privacyEnabled) HelpColors.AccentText else HelpColors.WarningText,
                )
            }
        }
    }
}

@Composable
private fun MiniOverlayAction(
    label: String,
    active: Boolean = false,
    onClick: () -> Unit,
) {
    Text(
        text = label,
        fontSize = 10.5.sp,
        fontWeight = FontWeight.Medium,
        color = if (active) HelpColors.CyanSoft else HelpColors.TextMuted,
        modifier = Modifier
            .clip(RoundedCornerShape(6.dp))
            .background(if (active) HelpColors.Accent.copy(alpha = 0.25f) else Color(0xFF121B2F))
            .border(
                1.dp,
                if (active) HelpColors.Accent.copy(alpha = 0.65f) else HelpColors.Border,
                RoundedCornerShape(6.dp),
            )
            .clickable(onClick = onClick)
            .padding(horizontal = 7.dp, vertical = 2.5.dp),
    )
}

/**
 * Full-screen sweeping cyan laser beam shown briefly on full-screen capture.
 */
@Composable
fun ScanBeamOverlay(onFinished: () -> Unit) {
    val progress = remember { Animatable(0f) }
    LaunchedEffect(Unit) {
        progress.animateTo(1f, tween(durationMillis = 420, easing = FastOutSlowInEasing))
        onFinished()
    }
    Canvas(modifier = Modifier.fillMaxSize()) {
        val w = size.width
        val h = size.height
        val y = h * progress.value
        val trail = h * 0.14f
        drawRect(
            brush = Brush.verticalGradient(
                colors = listOf(
                    Color.Transparent,
                    HelpColors.Accent.copy(alpha = 0.18f),
                    HelpColors.Cyan.copy(alpha = 0.42f),
                ),
                startY = (y - trail).coerceAtLeast(0f),
                endY = y,
            ),
            topLeft = Offset(0f, (y - trail).coerceAtLeast(0f)),
            size = Size(w, min(trail, y)),
        )
        drawLine(
            brush = Brush.horizontalGradient(
                listOf(HelpColors.Accent, HelpColors.Cyan, Color.White, HelpColors.Cyan, HelpColors.Accent)
            ),
            start = Offset(0f, y),
            end = Offset(w, y),
            strokeWidth = 3.5.dp.toPx(),
        )
        // Subtle glowing cyan screen frame
        drawRect(
            color = HelpColors.Cyan.copy(alpha = (1f - progress.value) * 0.55f),
            style = Stroke(width = 3.dp.toPx()),
        )
    }
}

/**
 * Full-screen finger-drag region cropper overlay.
 */
@Composable
fun RegionSelectorOverlay(
    onSelected: (android.graphics.Rect) -> Unit,
    onCancel: () -> Unit,
) {
    var start by remember { mutableStateOf<Offset?>(null) }
    var current by remember { mutableStateOf<Offset?>(null) }

    val selectionRect: Rect? = remember(start, current) {
        val s = start ?: return@remember null
        val c = current ?: return@remember null
        Rect(
            left = min(s.x, c.x),
            top = min(s.y, c.y),
            right = maxOf(s.x, c.x),
            bottom = maxOf(s.y, c.y),
        )
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .pointerInput(Unit) {
                detectDragGestures(
                    onDragStart = { offset ->
                        start = offset
                        current = offset
                    },
                    onDrag = { change, _ ->
                        change.consume()
                        current = change.position
                    },
                    onDragEnd = {
                        val r = selectionRect
                        if (r != null && abs(r.width) >= 24f && abs(r.height) >= 24f) {
                            onSelected(
                                android.graphics.Rect(
                                    r.left.roundToInt(),
                                    r.top.roundToInt(),
                                    r.right.roundToInt(),
                                    r.bottom.roundToInt(),
                                )
                            )
                        } else {
                            start = null
                            current = null
                        }
                    },
                    onDragCancel = {
                        start = null
                        current = null
                    },
                )
            }
    ) {
        Canvas(
            modifier = Modifier
                .fillMaxSize()
                .graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }
        ) {
            drawRect(Color(0x96040710))
            selectionRect?.let { r ->
                drawRect(
                    color = Color.Transparent,
                    topLeft = r.topLeft,
                    size = r.size,
                    blendMode = BlendMode.Clear,
                )
                drawRect(
                    brush = Brush.linearGradient(listOf(HelpColors.Accent, HelpColors.Cyan)),
                    topLeft = r.topLeft,
                    size = r.size,
                    style = Stroke(width = 2.4.dp.toPx()),
                )
            }
        }

        // Top instruction pill + Cancel
        Row(
            modifier = Modifier
                .align(Alignment.TopCenter)
                .padding(top = 48.dp)
                .clip(RoundedCornerShape(14.dp))
                .background(Color(0xEB0A101E))
                .border(1.dp, HelpColors.Cyan.copy(alpha = 0.6f), RoundedCornerShape(14.dp))
                .padding(horizontal = 14.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            HelpGlyph("region", tint = HelpColors.Cyan, size = 15.dp)
            val hint = selectionRect?.let {
                "${it.width.roundToInt()} × ${it.height.roundToInt()} px — release to scan"
            } ?: "Drag across the area to scan"
            Text(text = hint, color = Color.White, fontSize = 12.5.sp, fontWeight = FontWeight.Medium)
            Text(
                text = "Cancel",
                color = HelpColors.DangerText,
                fontSize = 12.sp,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier
                    .clip(RoundedCornerShape(7.dp))
                    .background(Color(0x26F87171))
                    .clickable(onClick = onCancel)
                    .padding(horizontal = 8.dp, vertical = 3.dp),
            )
        }
    }
}
