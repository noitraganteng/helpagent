package com.helpagent.app.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.helpagent.app.ui.theme.HelpColors
import com.helpagent.app.ui.theme.HelpGlyph

private sealed interface MdBlock {
    data class Prose(val text: String) : MdBlock
    data class Code(val lang: String, val code: String) : MdBlock
}

private fun splitBlocks(source: String): List<MdBlock> {
    if (source.isEmpty()) return emptyList()
    val blocks = mutableListOf<MdBlock>()
    val lines = source.split("\n")
    val proseBuf = StringBuilder()
    val codeBuf = StringBuilder()
    var inCode = false
    var lang = ""

    fun flushProse() {
        val text = proseBuf.toString().trimEnd('\n')
        if (text.isNotEmpty()) blocks.add(MdBlock.Prose(text))
        proseBuf.setLength(0)
    }

    for (line in lines) {
        val trimmed = line.trimStart()
        if (trimmed.startsWith("```")) {
            if (!inCode) {
                flushProse()
                inCode = true
                lang = trimmed.removePrefix("```").trim()
                codeBuf.setLength(0)
            } else {
                blocks.add(MdBlock.Code(lang, codeBuf.toString().trimEnd('\n')))
                inCode = false
                lang = ""
            }
        } else if (inCode) {
            if (codeBuf.isNotEmpty()) codeBuf.append('\n')
            codeBuf.append(line)
        } else {
            if (proseBuf.isNotEmpty()) proseBuf.append('\n')
            proseBuf.append(line)
        }
    }
    if (inCode && codeBuf.isNotEmpty()) {
        blocks.add(MdBlock.Code(lang, codeBuf.toString().trimEnd('\n')))
    } else {
        flushProse()
    }
    return blocks
}

private fun parseInlineMarkdown(text: String): AnnotatedString = buildAnnotatedString {
    val lines = text.split("\n")
    lines.forEachIndexed { lineIdx, rawLine ->
        if (lineIdx > 0) append('\n')
        val line = when {
            rawLine.startsWith("### ") -> {
                pushStyle(SpanStyle(fontWeight = FontWeight.Bold, fontSize = 14.5.sp, color = Color.White))
                append(rawLine.removePrefix("### "))
                pop()
                return@forEachIndexed
            }
            rawLine.startsWith("## ") -> {
                pushStyle(SpanStyle(fontWeight = FontWeight.Bold, fontSize = 15.5.sp, color = Color.White))
                append(rawLine.removePrefix("## "))
                pop()
                return@forEachIndexed
            }
            rawLine.startsWith("# ") -> {
                pushStyle(SpanStyle(fontWeight = FontWeight.Bold, fontSize = 16.5.sp, color = Color.White))
                append(rawLine.removePrefix("# "))
                pop()
                return@forEachIndexed
            }
            rawLine.trimStart().startsWith("- ") || rawLine.trimStart().startsWith("* ") -> {
                val indent = rawLine.takeWhile { it == ' ' }
                "$indent• ${rawLine.trimStart().drop(2)}"
            }
            else -> rawLine
        }

        var i = 0
        while (i < line.length) {
            when {
                line.startsWith("**", i) -> {
                    val end = line.indexOf("**", i + 2)
                    if (end > i + 2) {
                        pushStyle(SpanStyle(fontWeight = FontWeight.SemiBold, color = Color.White))
                        append(line.substring(i + 2, end))
                        pop()
                        i = end + 2
                    } else {
                        append("**"); i += 2
                    }
                }
                line[i] == '`' -> {
                    val end = line.indexOf('`', i + 1)
                    if (end > i + 1) {
                        pushStyle(
                            SpanStyle(
                                fontFamily = FontFamily.Monospace,
                                color = HelpColors.CyanSoft,
                                background = Color(0xFF162238),
                                fontSize = 12.5.sp,
                            )
                        )
                        append(" ${line.substring(i + 1, end)} ")
                        pop()
                        i = end + 1
                    } else {
                        append('`'); i++
                    }
                }
                line[i] == '*' && (i + 1 < line.length && line[i + 1] != ' ') -> {
                    val end = line.indexOf('*', i + 1)
                    if (end > i + 1) {
                        pushStyle(SpanStyle(fontStyle = FontStyle.Italic))
                        append(line.substring(i + 1, end))
                        pop()
                        i = end + 1
                    } else {
                        append('*'); i++
                    }
                }
                else -> {
                    append(line[i]); i++
                }
            }
        }
    }
}

@Composable
fun MarkdownText(
    markdown: String,
    modifier: Modifier = Modifier,
    fontSize: TextUnit = 13.8.sp,
    lineHeight: TextUnit = 20.5.sp,
    color: Color = HelpColors.Text,
    selectable: Boolean = true,
) {
    val blocks = remember(markdown) { splitBlocks(markdown) }
    val clipboard = LocalClipboardManager.current

    val content: @Composable () -> Unit = {
        Column(
            modifier = modifier,
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            blocks.forEach { block ->
                when (block) {
                    is MdBlock.Prose -> {
                        val styled = remember(block.text) { parseInlineMarkdown(block.text) }
                        Text(
                            text = styled,
                            color = color,
                            fontSize = fontSize,
                            lineHeight = lineHeight,
                        )
                    }
                    is MdBlock.Code -> {
                        var copied by remember(block.code) { mutableStateOf(false) }
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(Color(0xFF070C17))
                                .border(1.dp, HelpColors.Border, RoundedCornerShape(10.dp))
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .background(Color(0xFF0D1526))
                                    .padding(horizontal = 10.dp, vertical = 6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Text(
                                    text = block.lang.ifBlank { "code" }.lowercase(),
                                    fontFamily = FontFamily.Monospace,
                                    fontSize = 10.5.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = HelpColors.TextFaint,
                                )
                                Row(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(6.dp))
                                        .clickable {
                                            clipboard.setText(AnnotatedString(block.code))
                                            copied = true
                                        }
                                        .padding(horizontal = 6.dp, vertical = 2.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                                ) {
                                    HelpGlyph(
                                        kind = if (copied) "check" else "copy",
                                        tint = if (copied) HelpColors.Success else HelpColors.TextMuted,
                                        size = 12.dp,
                                    )
                                    Text(
                                        text = if (copied) "Copied" else "Copy",
                                        fontSize = 10.5.sp,
                                        color = if (copied) HelpColors.SuccessText else HelpColors.TextMuted,
                                    )
                                }
                            }
                            Text(
                                text = block.code,
                                fontFamily = FontFamily.Monospace,
                                fontSize = 12.sp,
                                lineHeight = 17.5.sp,
                                color = Color(0xFFDCEAFE),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .horizontalScroll(rememberScrollState())
                                    .padding(10.dp),
                            )
                        }
                    }
                }
            }
        }
    }

    if (selectable) {
        SelectionContainer { content() }
    } else {
        content()
    }
}
