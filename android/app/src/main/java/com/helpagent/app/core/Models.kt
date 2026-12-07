package com.helpagent.app.core

data class ProviderPreset(
    val id: String,
    val label: String,
    val baseUrl: String,
    val models: List<String> = emptyList(),
    val keyOptional: Boolean = false,
    val showKey: Boolean = true,
    val hint: String = "",
    val docsUrl: String = "",
    val docsLabel: String = "Get a key",
) {
    val defaultModel: String get() = models.firstOrNull().orEmpty()
}

data class ScreenPrompt(
    val id: String,
    val title: String,
    val instruction: String,
    val shortcut: String = "",
    val icon: String = "eye",
) {
    val shortLabel: String
        get() {
            val known = mapOf(
                "solve" to "Solve",
                "explain" to "Explain",
                "debug" to "Fix error",
                "summarize" to "Summarize",
            )
            if (id in known && DEFAULT_PROMPTS.any { it.title == title }) {
                return known.getValue(id)
            }
            val words = title.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }
            if (title.length <= 14 || words.isEmpty()) return title
            val first = words[0]
            val skip = setOf("what's", "whats", "this", "that", "the", "my", "key", "a", "an", "to")
            if (words.size >= 2 && words[1].lowercase() !in skip) {
                val candidate = "$first ${words[1]}"
                if (candidate.length <= 16) return candidate
            }
            return first.take(16)
        }
}

data class MessageAttachment(
    val kind: String = "file",
    val name: String,
    val characters: Int = 0,
    val truncated: Boolean = false,
)

data class PendingAttachment(
    val id: String,
    val kind: String, // "file" or "image"
    val name: String,
    val textContent: String = "",
    val imageDataUrl: String = "",
    val includedChars: Int = 0,
    val truncated: Boolean = false,
)

data class Conversation(
    val id: Long,
    val title: String,
    val providerId: String,
    val model: String,
    val systemInstruction: String = "",
    val createdAt: Long,
    val updatedAt: Long,
)

data class ChatMessage(
    val id: Long,
    val conversationId: Long,
    val role: String, // "user" | "assistant"
    val content: String,
    val contextText: String = "",
    val attachments: List<MessageAttachment> = emptyList(),
    val status: String = "complete", // "complete" | "stopped" | "error"
    val error: String = "",
    val model: String = "",
    val createdAt: Long = System.currentTimeMillis(),
)

data class QuizOption(
    val id: Long,
    val questionId: Long,
    val text: String,
    val isCorrect: Boolean,
)

data class QuizQuestion(
    val id: Long,
    val quizId: Long,
    val type: String, // "mcq" | "true_false"
    val prompt: String,
    val explanation: String,
    val options: List<QuizOption>,
) {
    val correctOption: QuizOption? get() = options.firstOrNull { it.isCorrect }
}

data class QuizSet(
    val id: Long,
    val title: String,
    val description: String,
    val difficulty: String, // "easy" | "medium" | "hard"
    val createdAt: Long,
    val questions: List<QuizQuestion> = emptyList(),
)

data class QuizAttempt(
    val id: Long,
    val quizId: Long,
    val quizTitle: String,
    val score: Int,
    val total: Int,
    val percent: Int,
    val answers: Map<Long, Long>, // questionId -> chosenOptionId
    val createdAt: Long,
)

data class LibraryStats(
    val quizzes: Int,
    val questions: Int,
    val attempts: Int,
    val averagePercent: Int?,
)

data class AppSettings(
    val providerId: String = "openai",
    val captureMode: String = "fullscreen", // "fullscreen" | "region"
    val captureEngine: String = "ocr", // "ocr" | "vision"
    val overlayInvisible: Boolean = true,
    val showScanBeam: Boolean = true,
    val overlayStartPill: Boolean = false,
    val animationsEnabled: Boolean = true,
    val overlayOpacity: Int = 96,
    val activePromptId: String = "solve",
    val standingInstructions: String = "",
    val prompts: List<ScreenPrompt> = DEFAULT_PROMPTS,
    val modelByProvider: Map<String, String> = emptyMap(),
    val baseUrlByProvider: Map<String, String> = emptyMap(),
) {
    val activeProvider: ProviderPreset get() = Providers.get(providerId)

    val activePrompt: ScreenPrompt
        get() = prompts.firstOrNull { it.id == activePromptId } ?: prompts.firstOrNull() ?: DEFAULT_PROMPTS.first()

    fun modelFor(provider: ProviderPreset = activeProvider): String =
        modelByProvider[provider.id]?.takeIf { it.isNotBlank() } ?: provider.defaultModel

    fun baseUrlFor(provider: ProviderPreset = activeProvider): String =
        baseUrlByProvider[provider.id]?.takeIf { it.isNotBlank() } ?: provider.baseUrl
}

enum class OverlayStage {
    IDLE,
    READING,
    ANSWER,
}

data class OverlayUiState(
    val serviceRunning: Boolean = false,
    val visible: Boolean = false,
    val collapsed: Boolean = false,
    val projectionReady: Boolean = false,
    val stage: OverlayStage = OverlayStage.IDLE,
    val busy: Boolean = false,
    val answering: Boolean = false,
    val thinkingLabel: String = "reading your screen..",
    val readingHint: String = "",
    val answerText: String = "",
    val answerStatus: String = "complete",
    val answerError: String = "",
    val sourceText: String = "",
    val sourceOpen: Boolean = false,
    val lastDimensions: String = "",
    val ocrSummary: String = "",
    val turnCount: Int = 0,
    val noticeText: String = "",
    val noticeTone: String = "info",
    val privacyEnabled: Boolean = true,
    val captureEngine: String = "ocr",
    val opacityPercent: Int = 96,
    val animationsEnabled: Boolean = true,
    val prompts: List<ScreenPrompt> = DEFAULT_PROMPTS,
    val activePromptId: String = "solve",
) {
    val activePrompt: ScreenPrompt
        get() = prompts.firstOrNull { it.id == activePromptId } ?: prompts.firstOrNull() ?: DEFAULT_PROMPTS.first()
}

data class AiConfig(
    val provider: ProviderPreset,
    val apiKey: String,
    val model: String,
    val baseUrl: String,
)

data class OutboundMessage(
    val role: String,
    val text: String,
    val imageDataUrl: String? = null,
)
