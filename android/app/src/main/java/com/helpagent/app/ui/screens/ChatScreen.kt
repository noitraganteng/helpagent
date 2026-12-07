package com.helpagent.app.ui.screens

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.core.AppSettings
import com.helpagent.app.core.ChatMessage
import com.helpagent.app.core.Conversation
import com.helpagent.app.core.PromptEngine
import com.helpagent.app.core.Providers
import com.helpagent.app.core.STARTER_EXAMPLES
import com.helpagent.app.overlay.ChatUiState
import com.helpagent.app.ui.components.EyebrowLabel
import com.helpagent.app.ui.components.GlassCard
import com.helpagent.app.ui.components.IconTile
import com.helpagent.app.ui.components.InlineAlert
import com.helpagent.app.ui.components.MarkdownText
import com.helpagent.app.ui.components.PrimaryGlowButton
import com.helpagent.app.ui.components.PulsingDot
import com.helpagent.app.ui.components.SecondaryGlassButton
import com.helpagent.app.ui.components.StaggeredEntrance
import com.helpagent.app.ui.components.ThinkingDots
import com.helpagent.app.ui.theme.HelpColors
import com.helpagent.app.ui.theme.HelpGlyph

@Composable
fun ChatScreen(
    chatState: ChatUiState,
    settings: AppSettings,
    onSend: (String) -> Unit,
    onStop: () -> Unit,
    onRetry: () -> Unit,
    onNewChat: () -> Unit,
    onOpenConversation: (Long) -> Unit,
    onRenameConversation: (Long, String) -> Unit,
    onDeleteConversation: (Long) -> Unit,
    onAttachUri: (Uri) -> Unit,
    onRemoveAttachment: (String) -> Unit,
    onScanFullscreen: () -> Unit,
    onScanRegion: () -> Unit,
    onLaunchPill: () -> Unit,
    onOpenOverlay: () -> Unit,
    onOpenSettings: () -> Unit,
    onOpenPrompts: () -> Unit,
) {
    var composerText by remember { mutableStateOf("") }
    var drawerOpen by remember { mutableStateOf(false) }
    var renameTarget by remember { mutableStateOf<Conversation?>(null) }
    var renameDraft by remember { mutableStateOf("") }

    val filePicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) onAttachUri(uri)
    }

    val listState = rememberLazyListState()
    LaunchedEffect(chatState.messages.size, chatState.streamingText.length, chatState.generating) {
        val count = chatState.messages.size + if (chatState.generating) 1 else 0
        if (count > 0) {
            listState.animateScrollToItem(count - 1)
        }
    }

    Box(modifier = Modifier.fillMaxSize()) {
        Column(modifier = Modifier.fillMaxSize()) {
            // Sub-header bar: conversations drawer button, thread title/model, New chat
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Color(0x90070B14))
                    .padding(horizontal = 14.dp, vertical = 9.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Box(
                    modifier = Modifier
                        .size(34.dp)
                        .clip(RoundedCornerShape(9.dp))
                        .background(HelpColors.SurfaceRaised)
                        .border(1.dp, HelpColors.Border, RoundedCornerShape(9.dp))
                        .clickable { drawerOpen = true },
                    contentAlignment = Alignment.Center,
                ) {
                    HelpGlyph("menu", tint = HelpColors.TextMuted, size = 16.dp)
                }

                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = chatState.activeConversation?.title ?: "New chat",
                        color = Color.White,
                        fontSize = 14.5.sp,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    val provider = chatState.activeConversation?.let { Providers.get(it.providerId) }
                        ?: settings.activeProvider
                    val model = chatState.activeConversation?.model?.takeIf { it.isNotBlank() }
                        ?: settings.modelFor(provider)
                    Text(
                        text = "${provider.label} · ${model.ifBlank { "no model" }}",
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.5.sp,
                        color = HelpColors.TextFaint,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }

                SecondaryGlassButton(
                    text = "New",
                    icon = "plus",
                    onClick = onNewChat,
                    enabled = !chatState.generating,
                    compact = true,
                )
            }

            if (chatState.bannerMessage.isNotBlank()) {
                InlineAlert(
                    message = chatState.bannerMessage,
                    tone = chatState.bannerTone,
                    actionLabel = "Open settings",
                    onAction = onOpenSettings,
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp),
                )
            }

            // Main content: ScreenHelp welcome hero OR conversation stream
            if (chatState.messages.isEmpty() && !chatState.generating) {
                ChatWelcomeHero(
                    animationsEnabled = settings.animationsEnabled,
                    animKey = chatState.welcomeAnimKey,
                    onScanFullscreen = onScanFullscreen,
                    onScanRegion = onScanRegion,
                    onLaunchPill = onLaunchPill,
                    onOpenOverlay = onOpenOverlay,
                    onOpenPrompts = onOpenPrompts,
                    onPickExample = { example -> composerText = example },
                    modifier = Modifier.weight(1f),
                )
            } else {
                LazyColumn(
                    state = listState,
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth(),
                    contentPadding = PaddingValues(horizontal = 14.dp, vertical = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    items(chatState.messages, key = { it.id }) { msg ->
                        val isLast = msg.id == chatState.messages.lastOrNull()?.id
                        MessageRow(
                            message = msg,
                            retryable = isLast && msg.role == "assistant" && msg.status != "complete",
                            onRetry = onRetry,
                        )
                    }
                    if (chatState.generating) {
                        item(key = "streaming_bubble") {
                            StreamingRow(
                                text = chatState.streamingText,
                                thinkingLabel = chatState.thinkingLabel,
                                animationsEnabled = settings.animationsEnabled,
                            )
                        }
                    }
                }
            }

            // Pending attachment chips
            if (chatState.pendingAttachments.isNotEmpty() || chatState.readingAttachment) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState())
                        .padding(horizontal = 14.dp, vertical = 4.dp),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    if (chatState.readingAttachment) {
                        Text(
                            text = "Reading attachment…",
                            fontFamily = FontFamily.Monospace,
                            fontSize = 11.sp,
                            color = HelpColors.CyanSoft,
                        )
                    }
                    chatState.pendingAttachments.forEach { att ->
                        Row(
                            modifier = Modifier
                                .clip(RoundedCornerShape(10.dp))
                                .background(HelpColors.SurfaceRaised)
                                .border(1.dp, HelpColors.Accent.copy(alpha = 0.45f), RoundedCornerShape(10.dp))
                                .padding(horizontal = 9.dp, vertical = 5.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            HelpGlyph(
                                kind = if (att.kind == "image") "eye" else "paperclip",
                                tint = HelpColors.AccentText,
                                size = 12.dp,
                            )
                            Text(
                                text = att.name.take(26),
                                fontSize = 11.5.sp,
                                color = HelpColors.Text,
                            )
                            HelpGlyph(
                                kind = "close",
                                tint = HelpColors.TextFaint,
                                size = 12.dp,
                                modifier = Modifier.clickable { onRemoveAttachment(att.id) },
                            )
                        }
                    }
                }
            }

            // Bottom Composer Frame
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 12.dp, vertical = 8.dp)
                    .clip(RoundedCornerShape(16.dp))
                    .background(Color(0xFF0C1322))
                    .border(1.dp, HelpColors.BorderStrong, RoundedCornerShape(16.dp))
                    .padding(horizontal = 8.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Box(
                    modifier = Modifier
                        .size(34.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .clickable(enabled = !chatState.generating) {
                            filePicker.launch(arrayOf("text/*", "image/*", "application/json", "*/*"))
                        },
                    contentAlignment = Alignment.Center,
                ) {
                    HelpGlyph("paperclip", tint = HelpColors.TextMuted, size = 16.dp)
                }
                Box(
                    modifier = Modifier
                        .size(34.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .clickable(enabled = !chatState.generating, onClick = onScanFullscreen),
                    contentAlignment = Alignment.Center,
                ) {
                    HelpGlyph("eye", tint = HelpColors.Cyan, size = 16.dp)
                }

                Box(
                    modifier = Modifier
                        .weight(1f)
                        .padding(vertical = 6.dp),
                ) {
                    if (composerText.isEmpty()) {
                        Text(
                            text = "Ask anything or capture your screen…",
                            color = HelpColors.TextFaint,
                            fontSize = 13.5.sp,
                        )
                    }
                    BasicTextField(
                        value = composerText,
                        onValueChange = { composerText = it },
                        textStyle = TextStyle(
                            color = HelpColors.Text,
                            fontSize = 13.8.sp,
                            lineHeight = 19.sp,
                        ),
                        cursorBrush = SolidColor(HelpColors.Cyan),
                        maxLines = 4,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }

                if (chatState.generating) {
                    Text(
                        text = "Stop",
                        color = HelpColors.DangerText,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier
                            .clip(RoundedCornerShape(10.dp))
                            .background(Color(0x2EF87171))
                            .border(1.dp, Color(0x75F87171), RoundedCornerShape(10.dp))
                            .clickable(onClick = onStop)
                            .padding(horizontal = 12.dp, vertical = 7.dp),
                    )
                } else {
                    val canSend = (composerText.isNotBlank() || chatState.pendingAttachments.isNotEmpty()) &&
                        chatState.hasApiKey && !chatState.readingAttachment
                    PrimaryGlowButton(
                        text = "Send",
                        icon = "send",
                        enabled = canSend,
                        compact = true,
                        onClick = {
                            val toSend = composerText
                            composerText = ""
                            onSend(toSend)
                        },
                    )
                }
            }
        }

        // Slide-over Conversations Drawer
        AnimatedVisibility(
            visible = drawerOpen,
            enter = fadeIn(),
            exit = fadeOut(),
        ) {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .background(Color(0xA603050A))
                    .clickable { drawerOpen = false }
            )
        }
        AnimatedVisibility(
            visible = drawerOpen,
            enter = slideInHorizontally(initialOffsetX = { -it }),
            exit = slideOutHorizontally(targetOffsetX = { -it }),
        ) {
            Column(
                modifier = Modifier
                    .fillMaxHeight()
                    .width(292.dp)
                    .background(Color(0xFA090E1B))
                    .border(1.dp, HelpColors.Border)
                    .padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    EyebrowLabel("CONVERSATIONS")
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        PrimaryGlowButton(
                            text = "New",
                            icon = "plus",
                            compact = true,
                            onClick = {
                                onNewChat()
                                drawerOpen = false
                            },
                        )
                        HelpGlyph(
                            kind = "close",
                            tint = HelpColors.TextMuted,
                            size = 17.dp,
                            modifier = Modifier.clickable { drawerOpen = false },
                        )
                    }
                }

                if (chatState.conversations.isEmpty()) {
                    Text(
                        text = "No saved conversations yet.\nStart chatting or scan your screen!",
                        color = HelpColors.TextFaint,
                        fontSize = 12.5.sp,
                        lineHeight = 18.sp,
                        modifier = Modifier.padding(top = 18.dp),
                    )
                } else {
                    LazyColumn(
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                        modifier = Modifier.weight(1f),
                    ) {
                        items(chatState.conversations, key = { it.id }) { conv ->
                            val selected = conv.id == chatState.activeConversation?.id
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(11.dp))
                                    .background(if (selected) HelpColors.Accent.copy(alpha = 0.2f) else Color(0xFF0E1526))
                                    .border(
                                        1.dp,
                                        if (selected) HelpColors.Accent.copy(alpha = 0.6f) else HelpColors.Border,
                                        RoundedCornerShape(11.dp),
                                    )
                                    .clickable {
                                        onOpenConversation(conv.id)
                                        drawerOpen = false
                                    }
                                    .padding(horizontal = 10.dp, vertical = 9.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = conv.title,
                                        color = if (selected) Color.White else HelpColors.Text,
                                        fontSize = 13.sp,
                                        fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                    )
                                    Text(
                                        text = "${PromptEngine.relativeTime(conv.updatedAt)} · ${conv.model.ifBlank { conv.providerId }}",
                                        fontFamily = FontFamily.Monospace,
                                        fontSize = 10.sp,
                                        color = HelpColors.TextFaint,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                    )
                                }
                                Text(
                                    text = "Edit",
                                    fontSize = 11.sp,
                                    color = HelpColors.AccentText,
                                    modifier = Modifier.clickable {
                                        renameTarget = conv
                                        renameDraft = conv.title
                                    },
                                )
                                HelpGlyph(
                                    kind = "trash",
                                    tint = HelpColors.Danger.copy(alpha = 0.85f),
                                    size = 14.dp,
                                    modifier = Modifier.clickable { onDeleteConversation(conv.id) },
                                )
                            }
                        }
                    }
                }
            }
        }
    }

    renameTarget?.let { target ->
        AlertDialog(
            onDismissRequest = { renameTarget = null },
            containerColor = HelpColors.SurfaceTop,
            title = { Text("Rename conversation", color = Color.White) },
            text = {
                OutlinedTextField(
                    value = renameDraft,
                    onValueChange = { renameDraft = it },
                    singleLine = true,
                    label = { Text("Title") },
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        onRenameConversation(target.id, renameDraft)
                        renameTarget = null
                    }
                ) { Text("Save", color = HelpColors.Cyan) }
            },
            dismissButton = {
                TextButton(onClick = { renameTarget = null }) { Text("Cancel", color = HelpColors.TextMuted) }
            },
        )
    }
}

@Composable
private fun ChatWelcomeHero(
    animationsEnabled: Boolean,
    animKey: Int,
    onScanFullscreen: () -> Unit,
    onScanRegion: () -> Unit,
    onLaunchPill: () -> Unit,
    onOpenOverlay: () -> Unit,
    onOpenPrompts: () -> Unit,
    onPickExample: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 14.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        // ScreenHelp eyebrow pill badge
        StaggeredEntrance(index = 0, enabled = animationsEnabled, animKey = animKey) {
            Row(
                modifier = Modifier
                    .clip(RoundedCornerShape(14.dp))
                    .background(Color(0xCC0D1426))
                    .border(1.dp, HelpColors.BorderStrong, RoundedCornerShape(14.dp))
                    .padding(horizontal = 12.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(7.dp),
            ) {
                PulsingDot(color = HelpColors.Success, size = 9.dp, enabled = animationsEnabled)
                Text(
                    text = "Private Overlay · On-Device OCR & Vision · Local DB",
                    fontFamily = FontFamily.Monospace,
                    fontSize = 10.sp,
                    color = HelpColors.TextMuted,
                )
            }
        }

        // Two-tone ScreenHelp display headline
        StaggeredEntrance(index = 1, enabled = animationsEnabled, animKey = animKey) {
            Text(
                text = buildAnnotatedString {
                    append("AI That ")
                    withStyle(SpanStyle(color = HelpColors.AccentText)) { append("Sees") }
                    append(" Your Screen\nand ")
                    withStyle(SpanStyle(color = HelpColors.Cyan)) { append("Solves") }
                    append(" Your Problems")
                },
                fontSize = 26.sp,
                lineHeight = 32.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = (-0.5).sp,
                color = Color.White,
                textAlign = TextAlign.Center,
            )
        }

        StaggeredEntrance(index = 2, enabled = animationsEnabled, animKey = animKey) {
            Text(
                text = "One tap captures what you're looking at and streams the answer into a private FLAG_SECURE overlay — no switching apps, no copy-paste.",
                color = HelpColors.TextMuted,
                fontSize = 13.sp,
                lineHeight = 19.sp,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(horizontal = 8.dp),
            )
        }

        // Primary hero CTAs
        StaggeredEntrance(index = 3, enabled = animationsEnabled, animKey = animKey) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                PrimaryGlowButton(
                    text = "Scan screen now",
                    icon = "scan",
                    onClick = onScanFullscreen,
                    modifier = Modifier.fillMaxWidth(0.76f),
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SecondaryGlassButton(
                        text = "Select region",
                        icon = "region",
                        onClick = onScanRegion,
                        compact = true,
                    )
                    SecondaryGlassButton(
                        text = "Standby pill",
                        icon = "eye",
                        iconTint = HelpColors.Cyan,
                        onClick = onLaunchPill,
                        compact = true,
                    )
                }
            }
        }

        // 3-step HOW IT WORKS cards
        StaggeredEntrance(index = 4, enabled = animationsEnabled, animKey = animKey) {
            Column(verticalArrangement = Arrangement.spacedBy(9.dp), modifier = Modifier.fillMaxWidth()) {
                StepMicroCard(
                    number = "01",
                    icon = "eye",
                    title = "Launch private overlay",
                    subtitle = "Park a draggable standby pill over any app — hidden from screenshots via FLAG_SECURE.",
                    onClick = onLaunchPill,
                )
                StepMicroCard(
                    number = "02",
                    icon = "pin",
                    title = "Pick a prompt or Quick Tile",
                    subtitle = "Trigger a full-screen or drag-region capture with your saved Solve, Explain, or Debug prompt.",
                    onClick = onOpenPrompts,
                )
                StepMicroCard(
                    number = "03",
                    icon = "spark",
                    title = "Stream the answer live",
                    subtitle = "On-device ML Kit OCR or AI Vision streams replies right into the floating card & chat history.",
                    onClick = onOpenOverlay,
                )
            }
        }

        // Starter prompt chips
        StaggeredEntrance(index = 5, enabled = animationsEnabled, animKey = animKey) {
            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Spacer(Modifier.height(2.dp))
                EyebrowLabel("OR START A CONVERSATION", color = HelpColors.TextFaint)
                STARTER_EXAMPLES.forEach { example ->
                    GlassCard(
                        padding = 12.dp,
                        cornerRadius = 12.dp,
                        onClick = { onPickExample(example) },
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(
                            text = example,
                            color = HelpColors.Text,
                            fontSize = 12.8.sp,
                            fontWeight = FontWeight.Medium,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun StepMicroCard(
    number: String,
    icon: String,
    title: String,
    subtitle: String,
    onClick: () -> Unit,
) {
    GlassCard(padding = 13.dp, cornerRadius = 14.dp, onClick = onClick, modifier = Modifier.fillMaxWidth()) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            IconTile(icon = icon, tone = if (number == "03") "cyan" else "accent", size = 36.dp)
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(text = title, color = Color.White, fontSize = 13.5.sp, fontWeight = FontWeight.SemiBold)
                    Text(
                        text = number,
                        fontFamily = FontFamily.Monospace,
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.Bold,
                        color = HelpColors.AccentText,
                    )
                }
                Text(text = subtitle, color = HelpColors.TextFaint, fontSize = 11.8.sp, lineHeight = 16.5.sp)
            }
        }
    }
}

@Composable
private fun MessageRow(
    message: ChatMessage,
    retryable: Boolean,
    onRetry: () -> Unit,
) {
    val isUser = message.role == "user"
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = if (isUser) Arrangement.End else Arrangement.Start,
        verticalAlignment = Alignment.Top,
    ) {
        if (!isUser) {
            Box(
                modifier = Modifier
                    .size(28.dp)
                    .clip(CircleShape)
                    .background(Brush.linearGradient(listOf(HelpColors.Accent, HelpColors.Cyan))),
                contentAlignment = Alignment.Center,
            ) {
                Text("AI", color = Color.White, fontSize = 10.sp, fontWeight = FontWeight.Bold)
            }
            Spacer(Modifier.width(8.dp))
        }

        Column(
            modifier = Modifier
                .widthIn(max = 320.dp)
                .clip(RoundedCornerShape(if (isUser) 16.dp else 14.dp))
                .background(
                    if (isUser) {
                        Brush.verticalGradient(listOf(Color(0xFF1A2D54), Color(0xFF132242)))
                    } else {
                        Brush.verticalGradient(listOf(HelpColors.SurfaceTop, HelpColors.SurfaceBottom))
                    }
                )
                .border(
                    1.dp,
                    if (isUser) HelpColors.Accent.copy(alpha = 0.55f) else HelpColors.Border,
                    RoundedCornerShape(if (isUser) 16.dp else 14.dp),
                )
                .padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            if (message.attachments.isNotEmpty()) {
                Row(
                    modifier = Modifier.horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(5.dp),
                ) {
                    message.attachments.forEach { att ->
                        val label = if (att.name.startsWith("Screen ·") || att.name.startsWith("Vision capture ·")) {
                            att.name
                        } else if (att.characters > 0) {
                            "${att.name} · ${att.characters} chars"
                        } else {
                            att.name
                        }
                        Box(
                            modifier = Modifier
                                .clip(RoundedCornerShape(8.dp))
                                .background(Color(0xFF0C1528))
                                .border(1.dp, HelpColors.Accent.copy(alpha = 0.4f), RoundedCornerShape(8.dp))
                                .padding(horizontal = 7.dp, vertical = 2.5.dp),
                        ) {
                            Text(
                                text = label,
                                fontFamily = FontFamily.Monospace,
                                fontSize = 10.sp,
                                color = HelpColors.CyanSoft,
                            )
                        }
                    }
                }
            }

            if (message.content.isNotBlank()) {
                if (isUser) {
                    Text(
                        text = message.content,
                        color = Color.White,
                        fontSize = 13.6.sp,
                        lineHeight = 19.5.sp,
                    )
                } else {
                    MarkdownText(markdown = message.content)
                }
            }

            if (message.status == "error" && message.error.isNotBlank()) {
                InlineAlert(
                    message = message.error,
                    tone = "error",
                    actionLabel = if (retryable) "Retry" else null,
                    onAction = if (retryable) onRetry else null,
                )
            } else if (message.status == "stopped" && retryable) {
                InlineAlert(
                    message = "Generation stopped early.",
                    tone = "warning",
                    actionLabel = "Retry",
                    onAction = onRetry,
                )
            }
        }
    }
}

@Composable
private fun StreamingRow(
    text: String,
    thinkingLabel: String,
    animationsEnabled: Boolean,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.Top,
    ) {
        Box(
            modifier = Modifier
                .size(28.dp)
                .clip(CircleShape)
                .background(Brush.linearGradient(listOf(HelpColors.Accent, HelpColors.Cyan))),
            contentAlignment = Alignment.Center,
        ) {
            Text("AI", color = Color.White, fontSize = 10.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.width(8.dp))
        GlassCard(padding = 12.dp, cornerRadius = 14.dp, highlighted = true, modifier = Modifier.weight(1f)) {
            if (text.isBlank()) {
                ThinkingDots(label = thinkingLabel, enabled = animationsEnabled)
            } else {
                MarkdownText(markdown = text, selectable = false)
                Spacer(Modifier.height(6.dp))
                ThinkingDots(label = "streaming..", enabled = animationsEnabled)
            }
        }
    }
}
