package com.helpagent.app.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.BuildConfig
import com.helpagent.app.core.AppSettings
import com.helpagent.app.core.OverlayUiState
import com.helpagent.app.core.Providers
import com.helpagent.app.overlay.LibraryUiState
import com.helpagent.app.overlay.OverlayCoordinator
import com.helpagent.app.ui.components.EyebrowLabel
import com.helpagent.app.ui.components.FieldLabel
import com.helpagent.app.ui.components.GlassCard
import com.helpagent.app.ui.components.IconTile
import com.helpagent.app.ui.components.InlineAlert
import com.helpagent.app.ui.components.PrimaryGlowButton
import com.helpagent.app.ui.components.SecondaryGlassButton
import com.helpagent.app.ui.components.StatusBadge
import com.helpagent.app.ui.theme.HelpColors
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

@Composable
fun SettingsScreen(
    coordinator: OverlayCoordinator,
    settings: AppSettings,
    overlayState: OverlayUiState,
    libraryState: LibraryUiState,
    canDrawOverlays: Boolean,
    notificationsGranted: Boolean,
    onRequestOverlayPermission: () -> Unit,
    onRequestNotificationPermission: () -> Unit,
    onRequestCaptureSession: () -> Unit,
    onOpenPrompts: () -> Unit,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    // Overlay settings state
    var captureMode by remember(settings.captureMode) { mutableStateOf(settings.captureMode) }
    var captureEngine by remember(settings.captureEngine) { mutableStateOf(settings.captureEngine) }
    var invisible by remember(settings.overlayInvisible) { mutableStateOf(settings.overlayInvisible) }
    var scanBeam by remember(settings.showScanBeam) { mutableStateOf(settings.showScanBeam) }
    var startPill by remember(settings.overlayStartPill) { mutableStateOf(settings.overlayStartPill) }
    var animations by remember(settings.animationsEnabled) { mutableStateOf(settings.animationsEnabled) }
    var opacity by remember(settings.overlayOpacity) { mutableFloatStateOf(settings.overlayOpacity.toFloat()) }
    var overlayMsg by remember { mutableStateOf("" to "info") }

    // Provider state
    val provider = settings.activeProvider
    var keyDraft by remember(provider.id) { mutableStateOf("") }
    var showKey by remember(provider.id) { mutableStateOf(false) }
    var modelDraft by remember(provider.id, settings.modelFor(provider)) {
        mutableStateOf(settings.modelFor(provider))
    }
    var baseUrlDraft by remember(provider.id, settings.baseUrlFor(provider)) {
        mutableStateOf(settings.baseUrlFor(provider))
    }
    var loadedModels by remember(provider.id) { mutableStateOf(provider.models) }
    var keyAlert by remember(provider.id) { mutableStateOf("" to "info") }
    var providerAlert by remember(provider.id) { mutableStateOf("" to "info") }
    var testing by remember { mutableStateOf(false) }
    var loadingModels by remember { mutableStateOf(false) }
    var keyVersion by remember { mutableStateOf(0) }

    val keyStored = remember(provider.id, keyVersion) { coordinator.secrets.stored(provider.id) }
    val maskedKey = remember(provider.id, keyVersion) { coordinator.secrets.masked(provider.id) }

    val textFieldColors = OutlinedTextFieldDefaults.colors(
        focusedBorderColor = HelpColors.Accent,
        unfocusedBorderColor = HelpColors.BorderStrong,
        focusedTextColor = HelpColors.Text,
        unfocusedTextColor = HelpColors.Text,
        focusedContainerColor = Color(0xFF080D18),
        unfocusedContainerColor = Color(0xFF080D18),
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
            EyebrowLabel("PREFERENCES")
            Text("Settings", color = Color.White, fontSize = 22.sp, fontWeight = FontWeight.Bold)
            Text(
                text = "Configure Android overlay permissions, capture engine, AI provider, and local storage.",
                color = HelpColors.TextMuted,
                fontSize = 12.5.sp,
            )
        }

        // ------------------------------------------------ Android Permissions Card
        GlassCard(padding = 16.dp, modifier = Modifier.fillMaxWidth()) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(11.dp),
            ) {
                IconTile("shield", tone = "cyan", size = 38.dp)
                Column(modifier = Modifier.weight(1f)) {
                    Text("Android overlay & capture access", color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                    Text("Required for system-wide floating answers and one-tap screen scanning.", color = HelpColors.TextMuted, fontSize = 12.sp)
                }
            }
            Spacer(Modifier.height(12.dp))
            PermissionRow(
                title = "Display over other apps",
                subtitle = "Shows the private standby pill & answer card over any app",
                granted = canDrawOverlays,
                actionLabel = if (canDrawOverlays) "Granted" else "Enable",
                onAction = onRequestOverlayPermission,
            )
            Spacer(Modifier.height(8.dp))
            PermissionRow(
                title = "Screen capture session (MediaProjection)",
                subtitle = "Lets HelpAgent read your screen via local OCR or Vision",
                granted = overlayState.projectionReady,
                actionLabel = if (overlayState.projectionReady) "Active" else "Start",
                onAction = onRequestCaptureSession,
            )
            Spacer(Modifier.height(8.dp))
            PermissionRow(
                title = "Overlay shade notification",
                subtitle = "Quick Scan & Hide actions while running in background",
                granted = notificationsGranted,
                actionLabel = if (notificationsGranted) "Granted" else "Allow",
                onAction = onRequestNotificationPermission,
            )
        }

        // ------------------------------------------------ Screen Overlay & Behavior Card
        GlassCard(padding = 16.dp, modifier = Modifier.fillMaxWidth()) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(11.dp),
            ) {
                IconTile("eye", tone = "cyan", size = 38.dp)
                Column(modifier = Modifier.weight(1f)) {
                    Text("Screen overlay & capture", color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
                    Text("Control how HelpAgent captures your screen and animates.", color = HelpColors.TextMuted, fontSize = 12.sp)
                }
                StatusBadge(if (overlayState.serviceRunning) "Running" else "Standby", if (overlayState.serviceRunning) "success" else "accent")
            }

            Spacer(Modifier.height(12.dp))
            FieldLabel("Default capture mode")
            Spacer(Modifier.height(6.dp))
            SegmentedChoiceRow(
                options = listOf("fullscreen" to "Instant full screen", "region" to "Drag region"),
                selected = captureMode,
                onSelect = { captureMode = it },
            )

            Spacer(Modifier.height(12.dp))
            FieldLabel("Analysis engine")
            Spacer(Modifier.height(6.dp))
            SegmentedChoiceRow(
                options = listOf("ocr" to "Local ML Kit OCR", "vision" to "AI Vision (image)"),
                selected = captureEngine,
                onSelect = { captureEngine = it },
            )

            Spacer(Modifier.height(12.dp))
            SettingSwitchRow(
                title = "Hide from screenshots & recordings (FLAG_SECURE)",
                subtitle = "Shows \"only you see this\" and blocks screen-share capture",
                checked = invisible,
                onCheckedChange = { invisible = it },
            )
            SettingSwitchRow(
                title = "Cyan scan beam on full-screen capture",
                subtitle = "Animated laser sweep when scanning",
                checked = scanBeam,
                onCheckedChange = { scanBeam = it },
            )
            SettingSwitchRow(
                title = "Open overlay as compact standby pill",
                subtitle = "Starts minimized as a draggable pill bubble",
                checked = startPill,
                onCheckedChange = { startPill = it },
            )
            SettingSwitchRow(
                title = "Smooth UI animations and hover glow",
                subtitle = "Gliding nav pill, staggered cards, aurora seam & shimmers",
                checked = animations,
                onCheckedChange = { animations = it },
            )

            Spacer(Modifier.height(8.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                FieldLabel("Overlay opacity")
                Text(
                    text = "${opacity.roundToInt()}%",
                    fontFamily = FontFamily.Monospace,
                    fontSize = 11.5.sp,
                    color = HelpColors.CyanSoft,
                )
            }
            Slider(
                value = opacity,
                onValueChange = { opacity = it },
                valueRange = 70f..100f,
                colors = SliderDefaults.colors(
                    thumbColor = HelpColors.Cyan,
                    activeTrackColor = HelpColors.Accent,
                    inactiveTrackColor = HelpColors.SurfaceRaised,
                ),
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Manage custom prompts →",
                    color = HelpColors.AccentText,
                    fontSize = 12.5.sp,
                    fontWeight = FontWeight.Medium,
                    modifier = Modifier.clickable(onClick = onOpenPrompts),
                )
                PrimaryGlowButton(
                    text = "Save overlay",
                    compact = true,
                    onClick = {
                        coordinator.settings.saveOverlaySettings(
                            captureMode = captureMode,
                            captureEngine = captureEngine,
                            overlayInvisible = invisible,
                            showScanBeam = scanBeam,
                            overlayStartPill = startPill,
                            animationsEnabled = animations,
                            overlayOpacity = opacity.roundToInt(),
                        )
                        overlayMsg = "Overlay and animation settings saved." to "success"
                        coordinator.emitToast("Overlay settings saved")
                    },
                )
            }
            if (overlayMsg.first.isNotBlank()) {
                Spacer(Modifier.height(8.dp))
                InlineAlert(overlayMsg.first, overlayMsg.second)
            }
        }

        // ------------------------------------------------ AI Provider Card
        GlassCard(padding = 16.dp, modifier = Modifier.fillMaxWidth()) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(11.dp),
            ) {
                IconTile("bolt", tone = "accent", size = 38.dp)
                Text("AI provider", color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                val (badgeText, badgeTone) = when {
                    !provider.showKey -> "No key needed" to "success"
                    keyStored -> "Configured" to "success"
                    provider.keyOptional -> "Key optional" to "neutral"
                    else -> "Not configured" to "warning"
                }
                StatusBadge(badgeText, badgeTone)
            }

            Spacer(Modifier.height(10.dp))
            FieldLabel("Provider preset")
            Spacer(Modifier.height(6.dp))
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(7.dp),
            ) {
                Providers.ALL.forEach { preset ->
                    val selected = preset.id == provider.id
                    Text(
                        text = preset.label,
                        fontSize = 12.sp,
                        fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                        color = if (selected) Color.White else HelpColors.TextMuted,
                        modifier = Modifier
                            .clip(RoundedCornerShape(10.dp))
                            .background(if (selected) HelpColors.Accent.copy(alpha = 0.25f) else Color(0xFF0E1627))
                            .border(
                                1.dp,
                                if (selected) HelpColors.Accent else HelpColors.Border,
                                RoundedCornerShape(10.dp),
                            )
                            .clickable {
                                coordinator.settings.setProvider(preset.id)
                                coordinator.refreshKeyState()
                            }
                            .padding(horizontal = 11.dp, vertical = 6.dp),
                    )
                }
            }

            Spacer(Modifier.height(8.dp))
            Row(
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = provider.hint,
                    color = HelpColors.TextMuted,
                    fontSize = 12.sp,
                    modifier = Modifier.weight(1f),
                )
                if (provider.docsUrl.isNotBlank()) {
                    Text(
                        text = provider.docsLabel,
                        color = HelpColors.Cyan,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Medium,
                        modifier = Modifier.clickable {
                            runCatching {
                                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(provider.docsUrl)))
                            }
                        },
                    )
                }
            }

            if (provider.showKey) {
                Spacer(Modifier.height(10.dp))
                FieldLabel("API key (encrypted with Android Keystore AES-256-GCM)")
                Spacer(Modifier.height(5.dp))
                OutlinedTextField(
                    value = keyDraft,
                    onValueChange = { keyDraft = it },
                    placeholder = { Text(maskedKey.ifBlank { "Paste API key" }, color = HelpColors.TextFaint) },
                    singleLine = true,
                    visualTransformation = if (showKey) VisualTransformation.None else PasswordVisualTransformation(),
                    colors = textFieldColors,
                    modifier = Modifier.fillMaxWidth(),
                )
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    PrimaryGlowButton(
                        text = "Save key",
                        compact = true,
                        onClick = {
                            if (keyDraft.isBlank()) {
                                keyAlert = "Paste your API key first." to "warning"
                            } else {
                                runCatching {
                                    coordinator.secrets.set(keyDraft, provider.id)
                                }.onSuccess {
                                    keyDraft = ""
                                    showKey = false
                                    keyVersion++
                                    coordinator.refreshKeyState()
                                    keyAlert = "${provider.label} key encrypted and saved in Android Keystore." to "success"
                                    coordinator.emitToast("${provider.label} key saved")
                                }.onFailure { err ->
                                    keyAlert = (err.message ?: "Could not save key") to "error"
                                }
                            }
                        },
                    )
                    SecondaryGlassButton(
                        text = if (showKey) "Hide" else "Show",
                        compact = true,
                        onClick = { showKey = !showKey },
                    )
                    if (keyStored) {
                        SecondaryGlassButton(
                            text = "Remove",
                            compact = true,
                            onClick = {
                                coordinator.secrets.clear(provider.id)
                                keyVersion++
                                coordinator.refreshKeyState()
                                keyAlert = "${provider.label} key removed." to "info"
                            },
                        )
                    }
                }
            }

            Spacer(Modifier.height(12.dp))
            FieldLabel("Model")
            Spacer(Modifier.height(5.dp))
            OutlinedTextField(
                value = modelDraft,
                onValueChange = { modelDraft = it },
                placeholder = { Text(provider.defaultModel.ifBlank { "Model name" }, color = HelpColors.TextFaint) },
                singleLine = true,
                colors = textFieldColors,
                modifier = Modifier.fillMaxWidth(),
            )

            if (loadedModels.isNotEmpty()) {
                Spacer(Modifier.height(6.dp))
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    loadedModels.take(12).forEach { m ->
                        val active = modelDraft == m
                        Text(
                            text = m,
                            fontFamily = FontFamily.Monospace,
                            fontSize = 10.5.sp,
                            color = if (active) HelpColors.CyanSoft else HelpColors.TextMuted,
                            modifier = Modifier
                                .clip(RoundedCornerShape(8.dp))
                                .background(if (active) HelpColors.Accent.copy(alpha = 0.22f) else Color(0xFF0E1627))
                                .border(1.dp, if (active) HelpColors.Accent else HelpColors.Border, RoundedCornerShape(8.dp))
                                .clickable { modelDraft = m }
                                .padding(horizontal = 8.dp, vertical = 4.dp),
                        )
                    }
                }
            }

            Spacer(Modifier.height(10.dp))
            FieldLabel("Base URL")
            Spacer(Modifier.height(5.dp))
            OutlinedTextField(
                value = baseUrlDraft,
                onValueChange = { baseUrlDraft = it },
                placeholder = { Text(provider.baseUrl.ifBlank { "https://…/v1" }, color = HelpColors.TextFaint) },
                singleLine = true,
                colors = textFieldColors,
                modifier = Modifier.fillMaxWidth(),
            )

            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                PrimaryGlowButton(
                    text = "Save model",
                    compact = true,
                    onClick = {
                        val url = baseUrlDraft.trim().ifBlank { provider.baseUrl }
                        val mod = modelDraft.trim()
                        if (mod.isBlank()) {
                            providerAlert = "Enter a model name." to "error"
                        } else if (!url.startsWith("http://") && !url.startsWith("https://")) {
                            providerAlert = "Base URL must start with http:// or https://." to "error"
                        } else {
                            coordinator.settings.saveProviderConfig(provider.id, mod, url)
                            baseUrlDraft = url.trimEnd('/')
                            providerAlert = "${provider.label} model settings saved." to "success"
                            coordinator.emitToast("${provider.label} saved")
                        }
                    },
                )
                SecondaryGlassButton(
                    text = if (testing) "Testing…" else "Test",
                    enabled = !testing && !loadingModels,
                    compact = true,
                    onClick = {
                        testing = true
                        keyAlert = "Testing ${provider.label}…" to "info"
                        scope.launch {
                            runCatching {
                                coordinator.settings.saveProviderConfig(
                                    provider.id,
                                    modelDraft.trim().ifBlank { provider.defaultModel },
                                    baseUrlDraft.trim().ifBlank { provider.baseUrl },
                                )
                                coordinator.aiClient.testConnection(coordinator.currentAiConfig(provider))
                            }.onSuccess { msg ->
                                keyAlert = "$msg Your key is working." to "success"
                            }.onFailure { err ->
                                keyAlert = (err.message ?: "Connection failed.") to "error"
                            }
                            testing = false
                        }
                    },
                )
                SecondaryGlassButton(
                    text = if (loadingModels) "Loading…" else "Load models",
                    enabled = !testing && !loadingModels,
                    compact = true,
                    onClick = {
                        loadingModels = true
                        scope.launch {
                            runCatching {
                                coordinator.settings.saveProviderConfig(
                                    provider.id,
                                    modelDraft.trim(),
                                    baseUrlDraft.trim().ifBlank { provider.baseUrl },
                                )
                                coordinator.aiClient.listModels(coordinator.currentAiConfig(provider))
                            }.onSuccess { list ->
                                if (list.isEmpty()) {
                                    providerAlert = "${provider.label} returned no models." to "warning"
                                } else {
                                    loadedModels = list
                                    if (modelDraft.isBlank()) modelDraft = list.first()
                                    providerAlert = "Loaded ${list.size} models. Tap a chip and save." to "success"
                                }
                            }.onFailure { err ->
                                providerAlert = (err.message ?: "Could not load models.") to "error"
                            }
                            loadingModels = false
                        }
                    },
                )
            }

            if (keyAlert.first.isNotBlank()) {
                Spacer(Modifier.height(8.dp))
                InlineAlert(keyAlert.first, keyAlert.second)
            }
            if (providerAlert.first.isNotBlank()) {
                Spacer(Modifier.height(8.dp))
                InlineAlert(providerAlert.first, providerAlert.second)
            }
        }

        // ------------------------------------------------ Local Storage Card
        GlassCard(padding = 16.dp, modifier = Modifier.fillMaxWidth()) {
            Text("Local data & privacy", color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(6.dp))
            Text(
                text = "${libraryState.conversationCount} conversations · ${libraryState.stats.quizzes} saved sets · ${libraryState.stats.attempts} attempts stored in local SQLite (WAL)",
                fontFamily = FontFamily.Monospace,
                fontSize = 11.sp,
                color = HelpColors.AccentText,
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = "In Local OCR mode, screenshots are processed on-device by ML Kit and immediately discarded. In AI Vision mode, only the single frame is sent to your chosen provider and never written to SQLite.",
                color = HelpColors.TextFaint,
                fontSize = 11.8.sp,
                lineHeight = 16.5.sp,
            )
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                SecondaryGlassButton(
                    text = "Clear all chats",
                    compact = true,
                    onClick = { coordinator.clearAllConversations() },
                )
                if (overlayState.serviceRunning) {
                    SecondaryGlassButton(
                        text = "Stop overlay service",
                        compact = true,
                        onClick = { coordinator.stopOverlayService() },
                    )
                }
            }
        }

        Text(
            text = "HelpAgent Android · version ${BuildConfig.VERSION_NAME}",
            fontFamily = FontFamily.Monospace,
            fontSize = 11.sp,
            color = HelpColors.TextFaint,
            modifier = Modifier.padding(bottom = 14.dp),
        )
    }
}

@Composable
private fun PermissionRow(
    title: String,
    subtitle: String,
    granted: Boolean,
    actionLabel: String,
    onAction: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(11.dp))
            .background(Color(0xFF0C1424))
            .border(1.dp, if (granted) Color(0x4534D399) else HelpColors.Border, RoundedCornerShape(11.dp))
            .padding(horizontal = 11.dp, vertical = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(title, color = Color.White, fontSize = 13.sp, fontWeight = FontWeight.Medium)
            Text(subtitle, color = HelpColors.TextFaint, fontSize = 11.2.sp, lineHeight = 15.sp)
        }
        Box(
            modifier = Modifier
                .clip(RoundedCornerShape(9.dp))
                .background(if (granted) Color(0x2634D399) else HelpColors.Accent.copy(alpha = 0.25f))
                .border(1.dp, if (granted) Color(0x6634D399) else HelpColors.Accent, RoundedCornerShape(9.dp))
                .clickable(onClick = onAction)
                .padding(horizontal = 11.dp, vertical = 5.dp),
        ) {
            Text(
                text = actionLabel,
                fontSize = 11.5.sp,
                fontWeight = FontWeight.SemiBold,
                color = if (granted) HelpColors.SuccessText else Color.White,
            )
        }
    }
}

@Composable
private fun SegmentedChoiceRow(
    options: List<Pair<String, String>>,
    selected: String,
    onSelect: (String) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(Color(0xFF080D18))
            .border(1.dp, HelpColors.Border, RoundedCornerShape(12.dp))
            .padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        options.forEach { (value, label) ->
            val active = selected == value
            Box(
                modifier = Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(9.dp))
                    .background(if (active) HelpColors.Accent.copy(alpha = 0.28f) else Color.Transparent)
                    .border(
                        1.dp,
                        if (active) HelpColors.Accent.copy(alpha = 0.72f) else Color.Transparent,
                        RoundedCornerShape(9.dp),
                    )
                    .clickable { onSelect(value) }
                    .padding(vertical = 8.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = label,
                    fontSize = 12.sp,
                    fontWeight = if (active) FontWeight.SemiBold else FontWeight.Medium,
                    color = if (active) Color.White else HelpColors.TextMuted,
                )
            }
        }
    }
}

@Composable
private fun SettingSwitchRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(title, color = HelpColors.Text, fontSize = 13.sp, fontWeight = FontWeight.Medium)
            Text(subtitle, color = HelpColors.TextFaint, fontSize = 11.2.sp, lineHeight = 15.sp)
        }
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
            colors = SwitchDefaults.colors(
                checkedThumbColor = Color.White,
                checkedTrackColor = HelpColors.Accent,
                uncheckedThumbColor = HelpColors.TextMuted,
                uncheckedTrackColor = HelpColors.SurfaceRaised,
            ),
        )
    }
}
