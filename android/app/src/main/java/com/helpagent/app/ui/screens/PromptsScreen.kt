package com.helpagent.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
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
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.core.AppSettings
import com.helpagent.app.core.PromptEngine
import com.helpagent.app.core.STANDING_TEMPLATES
import com.helpagent.app.core.ScreenPrompt
import com.helpagent.app.ui.components.EyebrowLabel
import com.helpagent.app.ui.components.GlassCard
import com.helpagent.app.ui.components.IconTile
import com.helpagent.app.ui.components.KeyCapChip
import com.helpagent.app.ui.components.PrimaryGlowButton
import com.helpagent.app.ui.components.SecondaryGlassButton
import com.helpagent.app.ui.components.StaggeredEntrance
import com.helpagent.app.ui.components.StatusBadge
import com.helpagent.app.ui.theme.HelpColors

@Composable
fun PromptsScreen(
    settings: AppSettings,
    onScanWithPrompt: (String) -> Unit,
    onSetDefaultPrompt: (String) -> Unit,
    onSavePrompt: (ScreenPrompt, Boolean) -> Unit,
    onDeletePrompt: (String) -> Unit,
    onResetDefaults: () -> Unit,
    onSaveStanding: (String) -> Unit,
) {
    var editingPrompt by remember { mutableStateOf<Pair<ScreenPrompt, Boolean>?>(null) }
    var standingDraft by remember(settings.standingInstructions) {
        mutableStateOf(settings.standingInstructions)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        // Header
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                EyebrowLabel("CUSTOM PROMPTS")
                Text(
                    text = "Prompts & triggers",
                    color = Color.White,
                    fontSize = 22.sp,
                    fontWeight = FontWeight.Bold,
                )
                Text(
                    text = "Choose how HelpAgent solves your screen, plus standing rules attached automatically.",
                    color = HelpColors.TextMuted,
                    fontSize = 12.5.sp,
                    lineHeight = 17.5.sp,
                )
            }
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            PrimaryGlowButton(
                text = "New prompt",
                icon = "plus",
                compact = true,
                onClick = {
                    editingPrompt = ScreenPrompt(
                        id = PromptEngine.newPromptId(),
                        title = "",
                        instruction = "",
                        shortcut = "Overlay Chip",
                        icon = "spark",
                    ) to true
                },
            )
            SecondaryGlassButton(
                text = "Reset defaults",
                compact = true,
                onClick = onResetDefaults,
            )
        }

        // Prompt cards
        settings.prompts.forEachIndexed { idx, prompt ->
            val isDefault = prompt.id == settings.activePrompt.id
            StaggeredEntrance(index = idx, enabled = settings.animationsEnabled, animKey = "prompts") {
                GlassCard(
                    highlighted = isDefault,
                    padding = 15.dp,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(11.dp),
                    ) {
                        IconTile(
                            icon = prompt.icon,
                            tone = if (isDefault) "cyan" else "accent",
                            size = 38.dp,
                        )
                        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text(
                                text = prompt.title,
                                color = Color.White,
                                fontSize = 14.5.sp,
                                fontWeight = FontWeight.SemiBold,
                            )
                            if (prompt.shortcut.isNotBlank()) {
                                KeyCapChip(prompt.shortcut, accent = isDefault)
                            }
                        }
                        if (isDefault) {
                            StatusBadge("Default", "accent")
                        }
                    }

                    Spacer(Modifier.height(10.dp))
                    Text(
                        text = prompt.instruction,
                        color = HelpColors.TextMuted,
                        fontSize = 12.5.sp,
                        lineHeight = 18.sp,
                    )

                    Spacer(Modifier.height(12.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        SecondaryGlassButton(
                            text = "Scan now",
                            icon = "scan",
                            compact = true,
                            onClick = { onScanWithPrompt(prompt.id) },
                        )
                        if (!isDefault) {
                            Text(
                                text = "Set default",
                                color = HelpColors.AccentText,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Medium,
                                modifier = Modifier.clickable { onSetDefaultPrompt(prompt.id) },
                            )
                        }
                        Spacer(Modifier.weight(1f))
                        Text(
                            text = "Edit",
                            color = HelpColors.TextMuted,
                            fontSize = 12.sp,
                            modifier = Modifier.clickable { editingPrompt = prompt to false },
                        )
                        Text(
                            text = "Delete",
                            color = HelpColors.DangerText,
                            fontSize = 12.sp,
                            modifier = Modifier.clickable { onDeletePrompt(prompt.id) },
                        )
                    }
                }
            }
        }

        // Standing instructions card
        StaggeredEntrance(index = settings.prompts.size, enabled = settings.animationsEnabled, animKey = "prompts") {
            GlassCard(padding = 16.dp, modifier = Modifier.fillMaxWidth()) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(11.dp),
                ) {
                    IconTile(icon = "pin", tone = "cyan", size = 38.dp)
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Standing instructions",
                            color = Color.White,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                        Text(
                            text = "Automatically attached to every screen capture across all prompts.",
                            color = HelpColors.TextMuted,
                            fontSize = 12.sp,
                        )
                    }
                    StatusBadge(
                        text = if (settings.standingInstructions.isNotBlank()) "Active" else "Optional",
                        tone = if (settings.standingInstructions.isNotBlank()) "success" else "neutral",
                    )
                }

                Spacer(Modifier.height(10.dp))
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text("Presets:", color = HelpColors.TextFaint, fontSize = 11.5.sp)
                    STANDING_TEMPLATES.forEach { (label, body) ->
                        Text(
                            text = label,
                            color = HelpColors.Text,
                            fontSize = 11.5.sp,
                            modifier = Modifier
                                .clip(RoundedCornerShape(10.dp))
                                .background(HelpColors.SurfaceRaised)
                                .border(1.dp, HelpColors.Border, RoundedCornerShape(10.dp))
                                .clickable { standingDraft = body }
                                .padding(horizontal = 10.dp, vertical = 4.dp),
                        )
                    }
                }

                Spacer(Modifier.height(10.dp))
                OutlinedTextField(
                    value = standingDraft,
                    onValueChange = { standingDraft = it },
                    placeholder = {
                        Text(
                            "e.g. Keep answers under 4 sentences. Reply in English.",
                            color = HelpColors.TextFaint,
                            fontSize = 12.5.sp,
                        )
                    },
                    minLines = 3,
                    maxLines = 5,
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = HelpColors.Accent,
                        unfocusedBorderColor = HelpColors.BorderStrong,
                        focusedTextColor = HelpColors.Text,
                        unfocusedTextColor = HelpColors.Text,
                        focusedContainerColor = Color(0xFF080D18),
                        unfocusedContainerColor = Color(0xFF080D18),
                    ),
                    modifier = Modifier.fillMaxWidth(),
                )

                Spacer(Modifier.height(10.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        text = "Clear",
                        color = HelpColors.TextMuted,
                        fontSize = 12.5.sp,
                        modifier = Modifier.clickable {
                            standingDraft = ""
                            onSaveStanding("")
                        },
                    )
                    PrimaryGlowButton(
                        text = "Save instructions",
                        compact = true,
                        onClick = { onSaveStanding(standingDraft) },
                    )
                }
            }
        }
        Spacer(Modifier.height(14.dp))
    }

    editingPrompt?.let { (initial, isNew) ->
        PromptEditorDialog(
            initial = initial,
            isNew = isNew,
            onDismiss = { editingPrompt = null },
            onConfirm = { updated ->
                onSavePrompt(updated, isNew)
                editingPrompt = null
            },
        )
    }
}

@Composable
private fun PromptEditorDialog(
    initial: ScreenPrompt,
    isNew: Boolean,
    onDismiss: () -> Unit,
    onConfirm: (ScreenPrompt) -> Unit,
) {
    var title by remember { mutableStateOf(initial.title) }
    var instruction by remember { mutableStateOf(initial.instruction) }
    var icon by remember { mutableStateOf(initial.icon.ifBlank { "eye" }) }
    val icons = listOf("eye", "spark", "bolt", "list")

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = HelpColors.SurfaceTop,
        title = {
            Text(
                text = if (isNew) "New screen prompt" else "Edit prompt",
                color = Color.White,
                fontWeight = FontWeight.SemiBold,
            )
        },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedTextField(
                    value = title,
                    onValueChange = { title = it },
                    label = { Text("Title") },
                    placeholder = { Text("e.g. Translate to English") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = instruction,
                    onValueChange = { instruction = it },
                    label = { Text("Instruction sent with screen capture") },
                    minLines = 3,
                    maxLines = 5,
                    modifier = Modifier.fillMaxWidth(),
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    icons.forEach { k ->
                        val selected = icon == k
                        IconTile(
                            icon = k,
                            tone = if (selected) "cyan" else "accent",
                            size = 38.dp,
                            modifier = Modifier
                                .border(
                                    width = if (selected) 1.5.dp else 0.dp,
                                    color = if (selected) HelpColors.Cyan else Color.Transparent,
                                    shape = RoundedCornerShape(10.dp),
                                )
                                .clickable { icon = k },
                        )
                    }
                }
            }
        },
        confirmButton = {
            TextButton(
                enabled = title.isNotBlank() && instruction.isNotBlank(),
                onClick = {
                    onConfirm(
                        initial.copy(
                            title = title.trim(),
                            instruction = instruction.trim(),
                            icon = icon,
                        )
                    )
                },
            ) {
                Text("Save", color = HelpColors.Cyan, fontWeight = FontWeight.SemiBold)
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancel", color = HelpColors.TextMuted)
            }
        },
    )
}
