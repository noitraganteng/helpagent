package com.helpagent.app.ui.screens

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.core.AppSettings
import com.helpagent.app.core.PromptEngine
import com.helpagent.app.core.QuizAttempt
import com.helpagent.app.core.QuizSet
import com.helpagent.app.overlay.LibraryUiState
import com.helpagent.app.ui.components.AnimatedStatNumber
import com.helpagent.app.ui.components.EyebrowLabel
import com.helpagent.app.ui.components.GlassCard
import com.helpagent.app.ui.components.IconTile
import com.helpagent.app.ui.components.PrimaryGlowButton
import com.helpagent.app.ui.components.SecondaryGlassButton
import com.helpagent.app.ui.components.StaggeredEntrance
import com.helpagent.app.ui.components.StatusBadge
import com.helpagent.app.ui.theme.HelpColors
import com.helpagent.app.ui.theme.HelpGlyph

private sealed interface LibraryViewMode {
    data object Overview : LibraryViewMode
    data class Playing(val quiz: QuizSet) : LibraryViewMode
    data class Results(val quiz: QuizSet, val attempt: QuizAttempt) : LibraryViewMode
}

@Composable
fun LibraryScreen(
    state: LibraryUiState,
    settings: AppSettings,
    onLaunchOverlay: () -> Unit,
    onRecordAttempt: (QuizSet, Map<Long, Long>, (QuizAttempt) -> Unit) -> Unit,
    onDeleteQuiz: (Long) -> Unit,
) {
    var mode by remember { mutableStateOf<LibraryViewMode>(LibraryViewMode.Overview) }

    when (val active = mode) {
        is LibraryViewMode.Overview -> {
            LibraryOverview(
                state = state,
                animationsEnabled = settings.animationsEnabled,
                onLaunchOverlay = onLaunchOverlay,
                onStartQuiz = { quiz -> mode = LibraryViewMode.Playing(quiz) },
                onOpenAttempt = { attempt ->
                    val quiz = state.quizzes.firstOrNull { it.id == attempt.quizId }
                    if (quiz != null) mode = LibraryViewMode.Results(quiz, attempt)
                },
                onDeleteQuiz = onDeleteQuiz,
            )
        }
        is LibraryViewMode.Playing -> {
            QuizPlayerView(
                quiz = active.quiz,
                animationsEnabled = settings.animationsEnabled,
                onExit = { mode = LibraryViewMode.Overview },
                onSubmit = { answers ->
                    onRecordAttempt(active.quiz, answers) { attempt ->
                        mode = LibraryViewMode.Results(active.quiz, attempt)
                    }
                },
            )
        }
        is LibraryViewMode.Results -> {
            QuizResultsView(
                quiz = active.quiz,
                attempt = active.attempt,
                onDone = { mode = LibraryViewMode.Overview },
                onRetake = { mode = LibraryViewMode.Playing(active.quiz) },
            )
        }
    }
}

@Composable
private fun LibraryOverview(
    state: LibraryUiState,
    animationsEnabled: Boolean,
    onLaunchOverlay: () -> Unit,
    onStartQuiz: (QuizSet) -> Unit,
    onOpenAttempt: (QuizAttempt) -> Unit,
    onDeleteQuiz: (Long) -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                EyebrowLabel("LIBRARY")
                Text(
                    text = "Your library",
                    color = Color.White,
                    fontSize = 22.sp,
                    fontWeight = FontWeight.Bold,
                )
                Text(
                    text = "Locally stored practice sets, scores, and live overlay quick launch.",
                    color = HelpColors.TextMuted,
                    fontSize = 12.5.sp,
                )
            }
            PrimaryGlowButton(
                text = "Overlay",
                icon = "eye",
                compact = true,
                onClick = onLaunchOverlay,
            )
        }

        // Live companion banner
        StaggeredEntrance(index = 0, enabled = animationsEnabled, animKey = "lib") {
            GlassCard(highlighted = true, padding = 14.dp, onClick = onLaunchOverlay, modifier = Modifier.fillMaxWidth()) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    IconTile(icon = "eye", tone = "cyan", size = 38.dp)
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Live screen help on demand",
                            color = Color.White,
                            fontSize = 14.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                        Text(
                            text = "Park the standby pill over any study app or test to stream private answers.",
                            color = HelpColors.TextMuted,
                            fontSize = 12.sp,
                        )
                    }
                    HelpGlyph("chevron_right", tint = HelpColors.Cyan, size = 18.dp)
                }
            }
        }

        // 2x2 Animated StatCards
        StaggeredEntrance(index = 1, enabled = animationsEnabled, animKey = "lib") {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                    StatCardBox(
                        label = "Saved sets",
                        value = state.stats.quizzes,
                        icon = "grid",
                        animationsEnabled = animationsEnabled,
                        modifier = Modifier.weight(1f),
                    )
                    StatCardBox(
                        label = "Questions",
                        value = state.stats.questions,
                        icon = "list",
                        animationsEnabled = animationsEnabled,
                        modifier = Modifier.weight(1f),
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                    StatCardBox(
                        label = "Attempts",
                        value = state.stats.attempts,
                        icon = "clock",
                        animationsEnabled = animationsEnabled,
                        modifier = Modifier.weight(1f),
                    )
                    GlassCard(padding = 14.dp, modifier = Modifier.weight(1f)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.Top,
                        ) {
                            Column {
                                val avg = state.stats.averagePercent
                                if (avg != null) {
                                    AnimatedStatNumber(avg, "%", animationsEnabled)
                                } else {
                                    Text("—", fontSize = 26.sp, fontWeight = FontWeight.Bold, color = HelpColors.Text)
                                }
                                Text("Average score", fontSize = 12.sp, color = HelpColors.TextMuted)
                            }
                            IconTile("spark", tone = "cyan", size = 34.dp, iconSize = 15.dp)
                        }
                    }
                }
            }
        }

        // Saved sets list
        StaggeredEntrance(index = 2, enabled = animationsEnabled, animKey = "lib") {
            GlassCard(padding = 16.dp, modifier = Modifier.fillMaxWidth()) {
                Text("Saved sets", color = Color.White, fontSize = 15.5.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(10.dp))
                if (state.quizzes.isEmpty()) {
                    Text(
                        text = "No practice sets stored yet.",
                        color = HelpColors.TextFaint,
                        fontSize = 12.5.sp,
                    )
                } else {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        state.quizzes.forEach { quiz ->
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(Color(0xFF0E1627))
                                    .border(1.dp, HelpColors.Border, RoundedCornerShape(12.dp))
                                    .clickable { onStartQuiz(quiz) }
                                    .padding(horizontal = 12.dp, vertical = 11.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                    Text(
                                        text = quiz.title,
                                        color = Color.White,
                                        fontSize = 13.8.sp,
                                        fontWeight = FontWeight.SemiBold,
                                    )
                                    Text(
                                        text = "${quiz.questions.size} question${if (quiz.questions.size != 1) "s" else ""} · ${quiz.difficulty.replaceFirstChar { it.uppercase() }} · ${PromptEngine.relativeTime(quiz.createdAt)}",
                                        color = HelpColors.TextFaint,
                                        fontSize = 11.5.sp,
                                    )
                                }
                                HelpGlyph(
                                    kind = "trash",
                                    tint = HelpColors.TextFaint,
                                    size = 15.dp,
                                    modifier = Modifier.clickable { onDeleteQuiz(quiz.id) },
                                )
                                HelpGlyph("chevron_right", tint = HelpColors.AccentText, size = 16.dp)
                            }
                        }
                    }
                }
            }
        }

        // Recent attempts list
        StaggeredEntrance(index = 3, enabled = animationsEnabled, animKey = "lib") {
            GlassCard(padding = 16.dp, modifier = Modifier.fillMaxWidth()) {
                Text("Recent attempts", color = Color.White, fontSize = 15.5.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(10.dp))
                if (state.attempts.isEmpty()) {
                    Text(
                        text = "Tap any saved set above to take a quick timed practice round.",
                        color = HelpColors.TextFaint,
                        fontSize = 12.5.sp,
                    )
                } else {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        state.attempts.forEach { attempt ->
                            val scoreColor = when {
                                attempt.percent >= 80 -> HelpColors.SuccessText
                                attempt.percent >= 50 -> HelpColors.WarningText
                                else -> HelpColors.DangerText
                            }
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(Color(0xFF0E1627))
                                    .border(1.dp, HelpColors.Border, RoundedCornerShape(12.dp))
                                    .clickable { onOpenAttempt(attempt) }
                                    .padding(horizontal = 12.dp, vertical = 10.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = attempt.quizTitle,
                                        color = Color.White,
                                        fontSize = 13.5.sp,
                                        fontWeight = FontWeight.Medium,
                                    )
                                    Text(
                                        text = "${attempt.score}/${attempt.total} correct · ${PromptEngine.relativeTime(attempt.createdAt)}",
                                        color = HelpColors.TextFaint,
                                        fontSize = 11.5.sp,
                                    )
                                }
                                Text(
                                    text = "${attempt.percent}%",
                                    fontFamily = FontFamily.Monospace,
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 13.5.sp,
                                    color = scoreColor,
                                )
                                HelpGlyph("chevron_right", tint = HelpColors.TextFaint, size = 15.dp)
                            }
                        }
                    }
                }
            }
        }
        Spacer(Modifier.height(14.dp))
    }
}

@Composable
private fun StatCardBox(
    label: String,
    value: Int,
    icon: String,
    animationsEnabled: Boolean,
    modifier: Modifier = Modifier,
) {
    GlassCard(padding = 14.dp, modifier = modifier) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.Top,
        ) {
            Column {
                AnimatedStatNumber(target = value, animationsEnabled = animationsEnabled)
                Text(label, fontSize = 12.sp, color = HelpColors.TextMuted)
            }
            IconTile(icon, tone = "accent", size = 34.dp, iconSize = 15.dp)
        }
    }
}

@Composable
private fun QuizPlayerView(
    quiz: QuizSet,
    animationsEnabled: Boolean,
    onExit: () -> Unit,
    onSubmit: (Map<Long, Long>) -> Unit,
) {
    var index by remember { mutableIntStateOf(0) }
    val answers = remember { mutableStateMapOf<Long, Long>() }
    val total = quiz.questions.size
    val question = quiz.questions.getOrNull(index) ?: return

    val targetProgress = if (total > 0) (index + 1).toFloat() / total.toFloat() else 0f
    val progress by animateFloatAsState(
        targetValue = targetProgress,
        animationSpec = if (animationsEnabled) tween(280, easing = FastOutSlowInEasing) else tween(0),
        label = "quizProgress",
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                modifier = Modifier.clickable(onClick = onExit),
            ) {
                HelpGlyph("chevron_left", tint = HelpColors.TextMuted, size = 16.dp)
                Text("Exit", color = HelpColors.TextMuted, fontSize = 13.sp)
            }
            Text(
                text = quiz.title,
                color = Color.White,
                fontSize = 14.5.sp,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                text = "${index + 1} / $total",
                fontFamily = FontFamily.Monospace,
                fontSize = 12.sp,
                color = HelpColors.TextMuted,
            )
        }

        // Animated progress bar
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(5.dp)
                .clip(RoundedCornerShape(3.dp))
                .background(HelpColors.SurfaceRaised)
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(progress)
                    .fillMaxHeight()
                    .background(Brush.horizontalGradient(listOf(HelpColors.Accent, HelpColors.Cyan)))
            )
        }

        AnimatedContent(
            targetState = question,
            transitionSpec = {
                if (animationsEnabled) {
                    fadeIn(tween(180)) togetherWith fadeOut(tween(110))
                } else {
                    fadeIn(tween(0)) togetherWith fadeOut(tween(0))
                }
            },
            label = "questionSlide",
        ) { q ->
            GlassCard(padding = 18.dp, modifier = Modifier.fillMaxWidth()) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        StatusBadge("QUESTION ${index + 1} OF $total", "accent")
                        StatusBadge(if (q.type == "true_false") "True / False" else "Multiple choice", "neutral")
                    }
                    Text(
                        text = "${answers.size}/$total answered",
                        fontSize = 11.5.sp,
                        color = HelpColors.TextFaint,
                    )
                }

                Spacer(Modifier.height(14.dp))
                Text(
                    text = q.prompt,
                    color = Color.White,
                    fontSize = 18.sp,
                    lineHeight = 25.sp,
                    fontWeight = FontWeight.SemiBold,
                )

                Spacer(Modifier.height(16.dp))
                val letters = listOf("A", "B", "C", "D", "E", "F")
                Column(verticalArrangement = Arrangement.spacedBy(9.dp)) {
                    q.options.forEachIndexed { oIdx, opt ->
                        val chosen = answers[q.id] == opt.id
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(12.dp))
                                .background(if (chosen) HelpColors.Accent.copy(alpha = 0.2f) else Color(0xFF0C1322))
                                .border(
                                    1.2.dp,
                                    if (chosen) HelpColors.Accent else HelpColors.Border,
                                    RoundedCornerShape(12.dp),
                                )
                                .clickable { answers[q.id] = opt.id }
                                .padding(horizontal = 13.dp, vertical = 12.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(11.dp),
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(20.dp)
                                    .clip(CircleShape)
                                    .border(
                                        1.6.dp,
                                        if (chosen) HelpColors.Cyan else HelpColors.TextFaint,
                                        CircleShape,
                                    ),
                                contentAlignment = Alignment.Center,
                            ) {
                                if (chosen) {
                                    Box(
                                        modifier = Modifier
                                            .size(10.dp)
                                            .clip(CircleShape)
                                            .background(HelpColors.Cyan)
                                    )
                                }
                            }
                            Text(
                                text = letters.getOrElse(oIdx) { "${oIdx + 1}" },
                                fontFamily = FontFamily.Monospace,
                                fontWeight = FontWeight.Bold,
                                color = if (chosen) HelpColors.CyanSoft else HelpColors.TextFaint,
                                fontSize = 12.sp,
                            )
                            Text(
                                text = opt.text,
                                color = if (chosen) Color.White else HelpColors.Text,
                                fontSize = 14.sp,
                                modifier = Modifier.weight(1f),
                            )
                        }
                    }
                }
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            SecondaryGlassButton(
                text = "Previous",
                enabled = index > 0,
                onClick = { if (index > 0) index-- },
            )
            if (index < total - 1) {
                PrimaryGlowButton(
                    text = "Next",
                    onClick = { index++ },
                )
            } else {
                PrimaryGlowButton(
                    text = "Submit quiz",
                    icon = "check",
                    enabled = answers.isNotEmpty(),
                    onClick = { onSubmit(answers.toMap()) },
                )
            }
        }
    }
}

@Composable
private fun QuizResultsView(
    quiz: QuizSet,
    attempt: QuizAttempt,
    onDone: () -> Unit,
    onRetake: () -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        GlassCard(highlighted = true, padding = 18.dp, modifier = Modifier.fillMaxWidth()) {
            EyebrowLabel("RESULTS")
            Spacer(Modifier.height(4.dp))
            Text(quiz.title, color = Color.White, fontSize = 19.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(10.dp))
            Row(
                verticalAlignment = Alignment.Bottom,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(
                    text = "${attempt.percent}%",
                    fontSize = 36.sp,
                    fontWeight = FontWeight.Bold,
                    color = if (attempt.percent >= 70) HelpColors.SuccessText else HelpColors.WarningText,
                )
                Text(
                    text = "${attempt.score} of ${attempt.total} correct",
                    color = HelpColors.TextMuted,
                    fontSize = 14.sp,
                    modifier = Modifier.padding(bottom = 6.dp),
                )
            }
            Spacer(Modifier.height(14.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                PrimaryGlowButton(text = "Retake", compact = true, onClick = onRetake)
                SecondaryGlassButton(text = "Back to library", compact = true, onClick = onDone)
            }
        }

        quiz.questions.forEachIndexed { idx, q ->
            val chosenId = attempt.answers[q.id]
            val correct = q.correctOption
            val isRight = chosenId != null && chosenId == correct?.id
            GlassCard(padding = 14.dp, modifier = Modifier.fillMaxWidth()) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    EyebrowLabel("QUESTION ${idx + 1}")
                    StatusBadge(
                        text = if (isRight) "Correct" else "Review",
                        tone = if (isRight) "success" else "danger",
                    )
                }
                Spacer(Modifier.height(6.dp))
                Text(q.prompt, color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(6.dp))
                val chosenText = q.options.firstOrNull { it.id == chosenId }?.text ?: "Unanswered"
                Text(
                    text = "Your answer: $chosenText",
                    color = if (isRight) HelpColors.SuccessText else HelpColors.DangerText,
                    fontSize = 12.5.sp,
                )
                if (!isRight && correct != null) {
                    Text(
                        text = "Correct answer: ${correct.text}",
                        color = HelpColors.SuccessText,
                        fontSize = 12.5.sp,
                    )
                }
                if (q.explanation.isNotBlank()) {
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = q.explanation,
                        color = HelpColors.TextMuted,
                        fontSize = 12.sp,
                        lineHeight = 17.5.sp,
                    )
                }
            }
        }
        Spacer(Modifier.height(14.dp))
    }
}
