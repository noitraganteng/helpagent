package com.helpagent.app.ui.screens

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.overlay.OverlayCoordinator
import com.helpagent.app.ui.components.NavTabItem
import com.helpagent.app.ui.components.ObsidianBackdrop
import com.helpagent.app.ui.components.PrimaryGlowButton
import com.helpagent.app.ui.components.PulsingDot
import com.helpagent.app.ui.components.SlidingBottomNavBar
import com.helpagent.app.ui.components.SpringToastBanner
import com.helpagent.app.ui.theme.BrandEyeMark
import com.helpagent.app.ui.theme.HelpColors
import kotlinx.coroutines.delay

@Composable
fun HelpAgentRoot(
    coordinator: OverlayCoordinator,
    canDrawOverlays: Boolean,
    notificationsGranted: Boolean,
    onRequestOverlayPermission: () -> Unit,
    onRequestNotificationPermission: () -> Unit,
) {
    val settings by coordinator.settings.state.collectAsState()
    val chatState by coordinator.chatState.collectAsState()
    val overlayState by coordinator.overlayState.collectAsState()
    val libraryState by coordinator.libraryState.collectAsState()

    var selectedTab by rememberSaveable { mutableIntStateOf(0) }
    var toastMessage by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        coordinator.toasts.collect { msg ->
            toastMessage = msg
            delay(2500)
            if (toastMessage == msg) toastMessage = null
        }
    }

    val tabs = remember {
        listOf(
            NavTabItem(0, "Chat", "chat"),
            NavTabItem(1, "Prompts", "pin"),
            NavTabItem(2, "Library", "grid"),
            NavTabItem(3, "Settings", "settings"),
        )
    }

    ObsidianBackdrop(
        animationsEnabled = settings.animationsEnabled,
        auroraSeamOffset = 58.dp,
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .navigationBarsPadding()
            .imePadding(),
    ) {
        Column(modifier = Modifier.fillMaxSize()) {
            // Top Navbar matching desktop HelpAgent header
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(58.dp)
                    .padding(horizontal = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                BrandEyeMark(size = 26.dp)
                Text(
                    text = buildAnnotatedString {
                        withStyle(SpanStyle(color = Color.White, fontWeight = FontWeight.Bold)) {
                            append("Help")
                        }
                        withStyle(SpanStyle(color = HelpColors.AccentText, fontWeight = FontWeight.Bold)) {
                            append("Agent")
                        }
                    },
                    fontSize = 17.sp,
                    letterSpacing = (-0.3).sp,
                    modifier = Modifier.weight(1f),
                )

                // Status pill (active model + OCR/Vision)
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(14.dp))
                        .background(HelpColors.Surface)
                        .border(
                            1.dp,
                            if (chatState.hasApiKey) HelpColors.BorderStrong else Color(0x66FBBF24),
                            RoundedCornerShape(14.dp),
                        )
                        .clickable { selectedTab = 3 }
                        .padding(horizontal = 9.dp, vertical = 5.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(5.dp),
                ) {
                    PulsingDot(
                        color = if (chatState.hasApiKey) HelpColors.Success else HelpColors.Warning,
                        size = 7.dp,
                        enabled = settings.animationsEnabled,
                    )
                    val engineTag = if (settings.captureEngine == "vision") "Vision" else "OCR"
                    val modelShort = settings.modelFor().substringAfterLast('/').take(12).ifBlank { "Setup" }
                    Text(
                        text = "$modelShort · $engineTag",
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.sp,
                        color = if (chatState.hasApiKey) HelpColors.TextMuted else HelpColors.WarningText,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }

                // Launch / Hide floating overlay CTA
                if (overlayState.visible) {
                    Row(
                        modifier = Modifier
                            .clip(RoundedCornerShape(10.dp))
                            .background(Color(0x2834D399))
                            .border(1.dp, Color(0x7834D399), RoundedCornerShape(10.dp))
                            .clickable { coordinator.hideOverlay() }
                            .padding(horizontal = 10.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(5.dp),
                    ) {
                        PulsingDot(color = HelpColors.Success, size = 7.dp, enabled = settings.animationsEnabled)
                        Text(
                            text = "Active",
                            color = HelpColors.SuccessText,
                            fontSize = 11.5.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                    }
                } else {
                    PrimaryGlowButton(
                        text = "Overlay",
                        icon = "eye",
                        compact = true,
                        onClick = { coordinator.launchOverlay() },
                    )
                }
            }

            // Directional horizontal slide + crossfade screen switcher
            Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
                AnimatedContent(
                    targetState = selectedTab,
                    transitionSpec = {
                        if (settings.animationsEnabled) {
                            val dir = if (targetState >= initialState) 1 else -1
                            (slideInHorizontally(tween(240, easing = FastOutSlowInEasing)) { (it * 0.16f * dir).toInt() } +
                                fadeIn(tween(210))) togetherWith
                                (slideOutHorizontally(tween(200, easing = FastOutSlowInEasing)) { (-it * 0.12f * dir).toInt() } +
                                    fadeOut(tween(150)))
                        } else {
                            fadeIn(tween(0)) togetherWith fadeOut(tween(0))
                        }
                    },
                    label = "rootPageSlide",
                ) { tab ->
                    when (tab) {
                        0 -> ChatScreen(
                            chatState = chatState,
                            settings = settings,
                            onSend = { coordinator.sendChatMessage(it) },
                            onStop = { coordinator.stopGenerating() },
                            onRetry = { coordinator.retryLastMessage() },
                            onNewChat = { coordinator.newChat() },
                            onOpenConversation = { coordinator.openConversation(it) },
                            onRenameConversation = { id, title -> coordinator.renameConversation(id, title) },
                            onDeleteConversation = { coordinator.deleteConversation(it) },
                            onAttachUri = { coordinator.attachUri(it) },
                            onRemoveAttachment = { coordinator.removeAttachment(it) },
                            onScanFullscreen = { coordinator.requestScreenCapture(mode = "fullscreen") },
                            onScanRegion = { coordinator.requestScreenCapture(mode = "region") },
                            onLaunchPill = { coordinator.launchOverlay(asPill = true) },
                            onOpenOverlay = { coordinator.launchOverlay(asPill = false) },
                            onOpenSettings = { selectedTab = 3 },
                            onOpenPrompts = { selectedTab = 1 },
                        )
                        1 -> PromptsScreen(
                            settings = settings,
                            onScanWithPrompt = { pid -> coordinator.requestScreenCapture(promptId = pid) },
                            onSetDefaultPrompt = { pid ->
                                coordinator.selectPrompt(pid)
                                coordinator.emitToast("Default prompt updated")
                            },
                            onSavePrompt = { prompt, isNew -> coordinator.savePrompt(prompt, isNew) },
                            onDeletePrompt = { pid -> coordinator.deletePrompt(pid) },
                            onResetDefaults = { coordinator.resetPrompts() },
                            onSaveStanding = { text ->
                                coordinator.settings.setStandingInstructions(text)
                                coordinator.emitToast("Standing instructions saved")
                            },
                        )
                        2 -> LibraryScreen(
                            state = libraryState,
                            settings = settings,
                            onLaunchOverlay = { coordinator.launchOverlay() },
                            onRecordAttempt = { quiz, answers, cb -> coordinator.recordQuizAttempt(quiz, answers, cb) },
                            onDeleteQuiz = { coordinator.deleteQuiz(it) },
                        )
                        else -> SettingsScreen(
                            coordinator = coordinator,
                            settings = settings,
                            overlayState = overlayState,
                            libraryState = libraryState,
                            canDrawOverlays = canDrawOverlays,
                            notificationsGranted = notificationsGranted,
                            onRequestOverlayPermission = onRequestOverlayPermission,
                            onRequestNotificationPermission = onRequestNotificationPermission,
                            onRequestCaptureSession = { coordinator.requestScreenCapture(mode = "fullscreen") },
                            onOpenPrompts = { selectedTab = 1 },
                        )
                    }
                }

                SpringToastBanner(
                    message = toastMessage,
                    animationsEnabled = settings.animationsEnabled,
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .padding(bottom = 12.dp, start = 16.dp, end = 16.dp),
                )
            }

            // Gliding electric-blue bottom navigation bar
            SlidingBottomNavBar(
                tabs = tabs,
                selectedIndex = selectedTab,
                animationsEnabled = settings.animationsEnabled,
                onSelect = { selectedTab = it },
            )
        }
    }
}
