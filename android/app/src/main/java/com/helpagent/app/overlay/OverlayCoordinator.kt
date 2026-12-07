package com.helpagent.app.overlay

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.provider.Settings
import com.helpagent.app.CapturePermissionActivity
import com.helpagent.app.ai.AiClientException
import com.helpagent.app.ai.OpenAiClient
import com.helpagent.app.core.AiConfig
import com.helpagent.app.core.AppSettings
import com.helpagent.app.core.ChatMessage
import com.helpagent.app.core.Conversation
import com.helpagent.app.core.LibraryStats
import com.helpagent.app.core.MessageAttachment
import com.helpagent.app.core.OverlayStage
import com.helpagent.app.core.OverlayUiState
import com.helpagent.app.core.PendingAttachment
import com.helpagent.app.core.PromptEngine
import com.helpagent.app.core.ProviderPreset
import com.helpagent.app.core.QuizAttempt
import com.helpagent.app.core.QuizSet
import com.helpagent.app.core.ScreenPrompt
import com.helpagent.app.core.SecretStore
import com.helpagent.app.data.ChatRepository
import com.helpagent.app.data.DocumentExtractor
import com.helpagent.app.data.LibraryRepository
import com.helpagent.app.data.SettingsStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Call

data class ChatUiState(
    val conversations: List<Conversation> = emptyList(),
    val activeConversation: Conversation? = null,
    val messages: List<ChatMessage> = emptyList(),
    val pendingAttachments: List<PendingAttachment> = emptyList(),
    val readingAttachment: Boolean = false,
    val generating: Boolean = false,
    val streamingText: String = "",
    val thinkingLabel: String = "thinking..",
    val hasApiKey: Boolean = false,
    val bannerMessage: String = "",
    val bannerTone: String = "info",
    val welcomeAnimKey: Int = 0,
)

data class LibraryUiState(
    val stats: LibraryStats = LibraryStats(0, 0, 0, null),
    val quizzes: List<QuizSet> = emptyList(),
    val attempts: List<QuizAttempt> = emptyList(),
    val conversationCount: Int = 0,
)

class OverlayCoordinator(
    private val appContext: Context,
    val settings: SettingsStore,
    val secrets: SecretStore,
    val chatRepo: ChatRepository,
    val libraryRepo: LibraryRepository,
    val aiClient: OpenAiClient,
    val ocrEngine: OcrEngine,
) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    private val _chatState = MutableStateFlow(ChatUiState())
    val chatState: StateFlow<ChatUiState> = _chatState.asStateFlow()

    private val _overlayState = MutableStateFlow(buildInitialOverlayState(settings.current))
    val overlayState: StateFlow<OverlayUiState> = _overlayState.asStateFlow()

    private val _libraryState = MutableStateFlow(LibraryUiState())
    val libraryState: StateFlow<LibraryUiState> = _libraryState.asStateFlow()

    private val _toasts = MutableSharedFlow<String>(extraBufferCapacity = 8)
    val toasts: SharedFlow<String> = _toasts.asSharedFlow()

    private val _openOverlayPermissionRequest = MutableSharedFlow<Unit>(extraBufferCapacity = 2)
    val openOverlayPermissionRequest: SharedFlow<Unit> = _openOverlayPermissionRequest.asSharedFlow()

    private var activeStreamJob: Job? = null
    @Volatile
    private var activeCall: Call? = null
    private var streamFlushJob: Job? = null
    private val streamBuffer = StringBuilder()
    private val streamLock = Any()

    init {
        scope.launch {
            withContext(Dispatchers.IO) {
                libraryRepo.seedStarterSetsIfEmpty()
            }
            refreshAll()
        }
        scope.launch {
            settings.state.collect { cfg ->
                syncSettingsToStates(cfg)
            }
        }
    }

    private fun buildInitialOverlayState(cfg: AppSettings) = OverlayUiState(
        privacyEnabled = cfg.overlayInvisible,
        captureEngine = cfg.captureEngine,
        opacityPercent = cfg.overlayOpacity,
        animationsEnabled = cfg.animationsEnabled,
        prompts = cfg.prompts,
        activePromptId = cfg.activePrompt.id,
    )

    fun hasApiKey(provider: ProviderPreset = settings.current.activeProvider): Boolean {
        if (!provider.showKey || provider.keyOptional) return true
        return secrets.stored(provider.id)
    }

    fun currentAiConfig(provider: ProviderPreset = settings.current.activeProvider): AiConfig {
        val cfg = settings.current
        val key = secrets.get(provider.id)
        if (!provider.keyOptional && provider.showKey && key.isBlank()) {
            throw AiClientException("Add your ${provider.label} API key in Settings first.")
        }
        val baseUrl = cfg.baseUrlFor(provider)
        if (baseUrl.isBlank()) {
            throw AiClientException("Enter a base URL for ${provider.label} in Settings.")
        }
        val model = cfg.modelFor(provider)
        return AiConfig(
            provider = provider,
            apiKey = key,
            model = model,
            baseUrl = baseUrl,
        )
    }

    fun canDrawOverlays(): Boolean = Settings.canDrawOverlays(appContext)

    fun emitToast(message: String) {
        if (message.isNotBlank()) _toasts.tryEmit(message)
    }

    private fun syncSettingsToStates(cfg: AppSettings) {
        val keyReady = hasApiKey(cfg.activeProvider)
        _chatState.update { st ->
            st.copy(
                hasApiKey = keyReady,
                bannerMessage = if (keyReady) "" else "Add your ${cfg.activeProvider.label} API key to chat and analyze your screen.",
                bannerTone = "info",
            )
        }
        _overlayState.update { st ->
            st.copy(
                privacyEnabled = cfg.overlayInvisible,
                captureEngine = cfg.captureEngine,
                opacityPercent = cfg.overlayOpacity,
                animationsEnabled = cfg.animationsEnabled,
                prompts = cfg.prompts,
                activePromptId = cfg.activePrompt.id,
            )
        }
        if (_overlayState.value.serviceRunning) {
            FloatingOverlayService.syncWindowFlags(appContext)
        }
    }

    fun refreshKeyState() {
        syncSettingsToStates(settings.current)
    }

    fun refreshAll() {
        scope.launch {
            val (conversations, stats, quizzes, attempts) = withContext(Dispatchers.IO) {
                Quad(
                    chatRepo.listConversations(),
                    libraryRepo.stats(),
                    libraryRepo.listQuizzes(),
                    libraryRepo.listAttempts(),
                )
            }
            val currentId = _chatState.value.activeConversation?.id
            val active = if (currentId != null) conversations.firstOrNull { it.id == currentId } else null
            val messages = if (active != null) {
                withContext(Dispatchers.IO) { chatRepo.listMessages(active.id) }
            } else {
                emptyList()
            }
            _chatState.update {
                it.copy(
                    conversations = conversations,
                    activeConversation = active,
                    messages = messages,
                    hasApiKey = hasApiKey(),
                )
            }
            _overlayState.update {
                it.copy(turnCount = messages.count { m -> m.role == "user" })
            }
            _libraryState.value = LibraryUiState(
                stats = stats,
                quizzes = quizzes,
                attempts = attempts,
                conversationCount = conversations.size,
            )
            syncSettingsToStates(settings.current)
        }
    }

    fun refreshLibrary() {
        scope.launch {
            val (stats, quizzes, attempts, convCount) = withContext(Dispatchers.IO) {
                Quad(
                    libraryRepo.stats(),
                    libraryRepo.listQuizzes(),
                    libraryRepo.listAttempts(),
                    chatRepo.conversationCount(),
                )
            }
            _libraryState.value = LibraryUiState(stats, quizzes, attempts, convCount)
        }
    }

    // --------------------------------------------------------- Chat Actions

    fun newChat() {
        if (_chatState.value.generating) return
        _chatState.update {
            it.copy(
                activeConversation = null,
                messages = emptyList(),
                pendingAttachments = emptyList(),
                streamingText = "",
                welcomeAnimKey = it.welcomeAnimKey + 1,
            )
        }
        _overlayState.update {
            it.copy(
                stage = OverlayStage.IDLE,
                answerText = "",
                answerError = "",
                sourceText = "",
                sourceOpen = false,
                turnCount = 0,
                noticeText = "",
            )
        }
    }

    fun openConversation(conversationId: Long) {
        if (_chatState.value.generating) return
        scope.launch {
            val (conv, msgs) = withContext(Dispatchers.IO) {
                chatRepo.getConversation(conversationId) to chatRepo.listMessages(conversationId)
            }
            if (conv == null) {
                refreshAll()
                return@launch
            }
            _chatState.update {
                it.copy(
                    activeConversation = conv,
                    messages = msgs,
                    streamingText = "",
                )
            }
            _overlayState.update {
                it.copy(turnCount = msgs.count { m -> m.role == "user" })
            }
        }
    }

    fun renameConversation(conversationId: Long, newTitle: String) {
        scope.launch {
            val cleaned = withContext(Dispatchers.IO) {
                chatRepo.renameConversation(conversationId, newTitle)
            }
            _chatState.update { st ->
                st.copy(
                    conversations = st.conversations.map { if (it.id == conversationId) it.copy(title = cleaned) else it },
                    activeConversation = st.activeConversation?.let {
                        if (it.id == conversationId) it.copy(title = cleaned) else it
                    },
                )
            }
            emitToast("Renamed conversation")
        }
    }

    fun deleteConversation(conversationId: Long) {
        if (_chatState.value.generating) return
        scope.launch {
            withContext(Dispatchers.IO) { chatRepo.deleteConversation(conversationId) }
            val wasActive = _chatState.value.activeConversation?.id == conversationId
            if (wasActive) {
                _chatState.update { it.copy(activeConversation = null, messages = emptyList()) }
                _overlayState.update { it.copy(turnCount = 0) }
            }
            refreshAll()
            emitToast("Conversation deleted")
        }
    }

    fun clearAllConversations() {
        if (_chatState.value.generating) return
        scope.launch {
            withContext(Dispatchers.IO) { chatRepo.clearAllConversations() }
            newChat()
            refreshAll()
            emitToast("Cleared all local conversations")
        }
    }

    fun attachUri(uri: Uri) {
        if (_chatState.value.generating || _chatState.value.readingAttachment) return
        if (_chatState.value.pendingAttachments.size >= 4) {
            emitToast("You can attach up to 4 files per message.")
            return
        }
        _chatState.update { it.copy(readingAttachment = true) }
        scope.launch {
            val res = DocumentExtractor.readUri(appContext, uri)
            res.onSuccess { item ->
                _chatState.update {
                    it.copy(
                        readingAttachment = false,
                        pendingAttachments = it.pendingAttachments + item,
                    )
                }
            }.onFailure { err ->
                _chatState.update { it.copy(readingAttachment = false) }
                emitToast(err.message ?: "Could not read attachment.")
            }
        }
    }

    fun removeAttachment(id: String) {
        _chatState.update { st ->
            st.copy(pendingAttachments = st.pendingAttachments.filterNot { it.id == id })
        }
    }

    fun sendChatMessage(rawText: String) {
        val text = rawText.trim()
        val attachments = _chatState.value.pendingAttachments
        if (text.isEmpty() && attachments.isEmpty()) return
        if (_chatState.value.generating) return

        val question = text.ifEmpty {
            if (attachments.any { it.kind == "image" }) "Analyze the attached image." else "Please read the attached document."
        }
        val contextText = PromptEngine.composeAttachmentContext(question, attachments)
        val pendingImage = attachments.lastOrNull { it.kind == "image" }?.imageDataUrl
        val meta = attachments.map {
            MessageAttachment(
                kind = it.kind,
                name = it.name,
                characters = it.includedChars,
                truncated = it.truncated,
            )
        }
        _chatState.update { it.copy(pendingAttachments = emptyList()) }
        submitMessage(
            displayText = question,
            contextText = contextText,
            attachments = meta,
            pendingImageDataUrl = pendingImage,
            showInOverlay = false,
            thinkingLabel = if (pendingImage != null) "reading image.." else "thinking..",
        )
    }

    fun sendOverlayFollowup(rawText: String) {
        val text = rawText.trim()
        if (text.isEmpty()) return
        if (_chatState.value.generating) {
            setOverlayNotice("Wait for the current reply to finish.", "warning")
            return
        }
        submitMessage(
            displayText = text,
            contextText = "",
            attachments = emptyList(),
            pendingImageDataUrl = null,
            showInOverlay = true,
            thinkingLabel = "thinking..",
        )
    }

    fun sendEditedOverlaySource(rawText: String) {
        val cleaned = rawText.trim()
        if (cleaned.isEmpty()) return
        val cfg = settings.current
        val prompt = cfg.activePrompt
        val contextText = PromptEngine.composeScreenContext(cleaned, prompt, cfg.standingInstructions)
        val meta = listOf(
            MessageAttachment(
                kind = "screen",
                name = "Screen · ${prompt.shortLabel}",
                characters = cleaned.length,
            )
        )
        submitMessage(
            displayText = cleaned,
            contextText = contextText,
            attachments = meta,
            pendingImageDataUrl = null,
            showInOverlay = true,
            thinkingLabel = "reading your screen..",
        )
    }

    fun retryLastMessage() {
        val st = _chatState.value
        val conv = st.activeConversation ?: return
        val last = st.messages.lastOrNull() ?: return
        if (st.generating || last.role != "assistant" || last.status == "complete") return

        scope.launch {
            val config = runCatching { currentAiConfig() }.getOrElse { err ->
                emitToast(err.message ?: "Configure your API key in Settings.")
                return@launch
            }
            val updatedMessages = withContext(Dispatchers.IO) {
                chatRepo.deleteMessage(last.id)
                chatRepo.touch(conv.id, config.provider.id, config.model)
                chatRepo.listMessages(conv.id)
            }
            _chatState.update { it.copy(messages = updatedMessages) }
            startStreaming(
                conversation = conv,
                history = updatedMessages,
                config = config,
                pendingImageDataUrl = null,
                showInOverlay = false,
                thinkingLabel = "thinking..",
            )
        }
    }

    fun stopGenerating() {
        activeCall?.cancel()
        activeStreamJob?.cancel()
    }

    private fun submitMessage(
        displayText: String,
        contextText: String,
        attachments: List<MessageAttachment>,
        pendingImageDataUrl: String?,
        showInOverlay: Boolean,
        thinkingLabel: String,
    ) {
        if (_chatState.value.generating) return
        val config = runCatching { currentAiConfig() }.getOrElse { err ->
            val msg = err.message ?: "Add an API key in Settings first."
            if (showInOverlay) {
                setOverlayNotice(msg, "warning")
                _overlayState.update {
                    it.copy(busy = false, answering = false, stage = OverlayStage.IDLE)
                }
            } else {
                _chatState.update { it.copy(bannerMessage = msg, bannerTone = "warning") }
                emitToast(msg)
            }
            return
        }

        scope.launch {
            val (conv, history, list) = withContext(Dispatchers.IO) {
                val existing = _chatState.value.activeConversation
                val c = if (existing == null) {
                    chatRepo.createConversation(
                        title = PromptEngine.conversationTitle(displayText),
                        providerId = config.provider.id,
                        model = config.model,
                    )
                } else {
                    chatRepo.touch(existing.id, config.provider.id, config.model)
                    existing.copy(providerId = config.provider.id, model = config.model, updatedAt = System.currentTimeMillis())
                }
                chatRepo.addMessage(
                    conversationId = c.id,
                    role = "user",
                    content = displayText,
                    contextText = contextText,
                    attachments = attachments,
                )
                Triple(c, chatRepo.listMessages(c.id), chatRepo.listConversations())
            }
            _chatState.update {
                it.copy(
                    conversations = list,
                    activeConversation = conv,
                    messages = history,
                )
            }
            _overlayState.update {
                it.copy(turnCount = history.count { m -> m.role == "user" })
            }
            refreshLibrary()
            startStreaming(
                conversation = conv,
                history = history,
                config = config,
                pendingImageDataUrl = pendingImageDataUrl,
                showInOverlay = showInOverlay,
                thinkingLabel = thinkingLabel,
            )
        }
    }

    private fun startStreaming(
        conversation: Conversation,
        history: List<ChatMessage>,
        config: AiConfig,
        pendingImageDataUrl: String?,
        showInOverlay: Boolean,
        thinkingLabel: String,
    ) {
        synchronized(streamLock) { streamBuffer.setLength(0) }
        streamFlushJob?.cancel()
        _chatState.update {
            it.copy(
                generating = true,
                streamingText = "",
                thinkingLabel = thinkingLabel,
            )
        }
        if (showInOverlay) {
            _overlayState.update {
                it.copy(
                    stage = OverlayStage.READING,
                    busy = false,
                    answering = true,
                    thinkingLabel = thinkingLabel,
                    answerText = "",
                    answerError = "",
                    answerStatus = "streaming",
                    noticeText = "",
                )
            }
        }

        val outbound = PromptEngine.buildChatMessages(
            systemInstruction = conversation.systemInstruction,
            history = history,
            pendingImageDataUrl = pendingImageDataUrl,
        )

        activeStreamJob = scope.launch {
            var status = "complete"
            var error = ""
            var finalContent = ""
            try {
                finalContent = aiClient.streamChat(
                    config = config,
                    messages = outbound,
                    onDelta = { piece ->
                        val isFirst: Boolean
                        synchronized(streamLock) {
                            isFirst = streamBuffer.isEmpty()
                            streamBuffer.append(piece)
                        }
                        if (isFirst) {
                            flushStreamBuffer(showInOverlay)
                        } else if (streamFlushJob?.isActive != true) {
                            // Coalesce rapid SSE deltas to ~30 Hz for smooth Compose frame pacing.
                            streamFlushJob = scope.launch {
                                delay(33L)
                                flushStreamBuffer(showInOverlay)
                            }
                        }
                    },
                    onCallCreated = { call -> activeCall = call },
                )
            } catch (_: CancellationException) {
                status = "stopped"
                finalContent = synchronized(streamLock) { streamBuffer.toString() }
            } catch (e: Exception) {
                status = "error"
                error = e.message ?: "Request failed."
                finalContent = synchronized(streamLock) { streamBuffer.toString() }
            } finally {
                streamFlushJob?.cancel()
                activeCall = null
            }

            val savedText = finalContent.ifBlank {
                if (status == "stopped") "(Stopped before reply arrived)" else ""
            }
            val (updatedMessages, updatedList) = withContext(Dispatchers.IO) {
                chatRepo.addMessage(
                    conversationId = conversation.id,
                    role = "assistant",
                    content = savedText,
                    status = status,
                    error = error,
                    model = config.model,
                )
                chatRepo.listMessages(conversation.id) to chatRepo.listConversations()
            }

            _chatState.update {
                it.copy(
                    generating = false,
                    streamingText = "",
                    messages = updatedMessages,
                    conversations = updatedList,
                )
            }
            if (showInOverlay) {
                _overlayState.update {
                    it.copy(
                        stage = OverlayStage.ANSWER,
                        busy = false,
                        answering = false,
                        answerText = savedText,
                        answerStatus = status,
                        answerError = error,
                        turnCount = updatedMessages.count { m -> m.role == "user" },
                    )
                }
            }
            refreshLibrary()
        }
    }

    private fun flushStreamBuffer(showInOverlay: Boolean) {
        val snapshot = synchronized(streamLock) { streamBuffer.toString() }
        if (snapshot.isEmpty()) return
        scope.launch {
            _chatState.update { it.copy(streamingText = snapshot) }
            if (showInOverlay) {
                _overlayState.update {
                    it.copy(
                        stage = OverlayStage.ANSWER,
                        answerText = snapshot,
                    )
                }
            }
        }
    }

    // --------------------------------------------------------- Overlay & Screen Capture

    fun setServiceRunning(running: Boolean, visible: Boolean = running, collapsed: Boolean = false) {
        _overlayState.update {
            it.copy(
                serviceRunning = running,
                visible = visible,
                collapsed = collapsed,
            )
        }
    }

    fun setProjectionReady(ready: Boolean) {
        _overlayState.update { it.copy(projectionReady = ready) }
    }

    fun setOverlayCollapsed(collapsed: Boolean) {
        _overlayState.update { it.copy(collapsed = collapsed) }
        FloatingOverlayService.updateLayoutMode(appContext, collapsed)
    }

    fun toggleSourceDrawer() {
        _overlayState.update { it.copy(sourceOpen = !it.sourceOpen) }
    }

    fun selectPrompt(promptId: String) {
        settings.setActivePromptId(promptId)
    }

    fun toggleOverlayPrivacy() {
        val next = !settings.current.overlayInvisible
        settings.setPrivacy(next)
        emitToast(if (next) "Overlay hidden from screen capture (FLAG_SECURE)" else "Overlay visible to screen capture")
    }

    fun setOverlayNotice(message: String, tone: String = "info") {
        _overlayState.update { it.copy(noticeText = message, noticeTone = tone) }
    }

    fun clearOverlayNotice() {
        _overlayState.update { it.copy(noticeText = "") }
    }

    fun launchOverlay(asPill: Boolean = settings.current.overlayStartPill) {
        if (!canDrawOverlays()) {
            _openOverlayPermissionRequest.tryEmit(Unit)
            emitToast("Grant \"Display over other apps\" permission first.")
            return
        }
        FloatingOverlayService.startOverlay(appContext, asPill = asPill)
    }

    fun hideOverlay() {
        FloatingOverlayService.hideOverlay(appContext)
    }

    fun stopOverlayService() {
        FloatingOverlayService.stopService(appContext)
    }

    fun requestScreenCapture(
        mode: String = settings.current.captureMode,
        promptId: String? = null,
    ) {
        if (!promptId.isNullOrBlank()) {
            settings.setActivePromptId(promptId)
        }
        if (!canDrawOverlays()) {
            _openOverlayPermissionRequest.tryEmit(Unit)
            emitToast("Grant \"Display over other apps\" to use the floating overlay.")
            return
        }
        if (_overlayState.value.projectionReady && _overlayState.value.serviceRunning) {
            FloatingOverlayService.triggerCapture(appContext, region = mode == "region")
        } else {
            val intent = Intent(appContext, CapturePermissionActivity::class.java).apply {
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                putExtra(CapturePermissionActivity.EXTRA_REGION, mode == "region")
            }
            appContext.startActivity(intent)
        }
    }

    /**
     * Called by FloatingOverlayService once a fresh RGBA screenshot Bitmap has been grabbed
     * (and optionally cropped to the user's selected region).
     */
    fun processCapturedBitmap(bitmap: Bitmap) {
        val cfg = settings.current
        val prompt = cfg.activePrompt
        val dims = "${bitmap.width}×${bitmap.height}"
        val engine = cfg.captureEngine

        _overlayState.update {
            it.copy(
                visible = true,
                collapsed = false,
                stage = OverlayStage.READING,
                busy = true,
                answering = false,
                lastDimensions = dims,
                thinkingLabel = if (engine == "vision") "encoding screenshot.." else "reading your screen..",
                readingHint = "${prompt.title}  ·  $dims",
                noticeText = "",
                sourceOpen = false,
            )
        }
        FloatingOverlayService.updateLayoutMode(appContext, collapsed = false)

        scope.launch {
            try {
                if (engine == "vision") {
                    val dataUrl = withContext(Dispatchers.Default) {
                        DocumentExtractor.bitmapToJpegDataUrl(bitmap)
                    }
                    bitmap.recycle()
                    _overlayState.update {
                        it.copy(
                            busy = false,
                            sourceText = "(Sent as AI Vision screenshot · $dims)",
                            ocrSummary = "Vision · $dims",
                        )
                    }
                    val contextText = PromptEngine.composeScreenContext(
                        capturedText = "Respond to the attached screenshot according to the task above.",
                        prompt = prompt,
                        standingInstructions = cfg.standingInstructions,
                    )
                    val meta = listOf(
                        MessageAttachment(
                            kind = "screen",
                            name = "Vision capture · $dims",
                            characters = 0,
                        )
                    )
                    // Base64 image data is kept in-memory only and NOT persisted to SQLite.
                    submitMessage(
                        displayText = prompt.title,
                        contextText = contextText,
                        attachments = meta,
                        pendingImageDataUrl = dataUrl,
                        showInOverlay = true,
                        thinkingLabel = "analyzing screen with Vision..",
                    )
                } else {
                    val ocr = try {
                        ocrEngine.recognize(bitmap)
                    } finally {
                        bitmap.recycle()
                    }
                    if (ocr.text.isBlank()) {
                        _overlayState.update {
                            it.copy(
                                busy = false,
                                stage = OverlayStage.IDLE,
                                sourceText = "",
                                ocrSummary = "No text found",
                                noticeText = "No readable text detected — try AI Vision mode in Settings or capture a clearer region.",
                                noticeTone = "warning",
                            )
                        }
                        return@launch
                    }
                    _overlayState.update {
                        it.copy(
                            busy = false,
                            sourceText = ocr.text,
                            ocrSummary = "${ocr.lineCount} lines · $dims",
                        )
                    }
                    val contextText = PromptEngine.composeScreenContext(
                        capturedText = ocr.text,
                        prompt = prompt,
                        standingInstructions = cfg.standingInstructions,
                    )
                    val meta = listOf(
                        MessageAttachment(
                            kind = "screen",
                            name = "Screen · ${prompt.shortLabel}",
                            characters = ocr.text.length,
                        )
                    )
                    submitMessage(
                        displayText = ocr.text,
                        contextText = contextText,
                        attachments = meta,
                        pendingImageDataUrl = null,
                        showInOverlay = true,
                        thinkingLabel = "solving..",
                    )
                }
            } catch (e: Exception) {
                if (!bitmap.isRecycled) bitmap.recycle()
                _overlayState.update {
                    it.copy(
                        busy = false,
                        answering = false,
                        stage = OverlayStage.IDLE,
                        noticeText = "Capture failed: ${e.message ?: "unknown error"}",
                        noticeTone = "error",
                    )
                }
            }
        }
    }

    // --------------------------------------------------------- Prompts & Library

    fun savePrompt(prompt: ScreenPrompt, isNew: Boolean) {
        val current = settings.current.prompts.toMutableList()
        if (isNew) {
            current.add(prompt)
        } else {
            val idx = current.indexOfFirst { it.id == prompt.id }
            if (idx >= 0) current[idx] = prompt else current.add(prompt)
        }
        settings.savePrompts(current)
        emitToast(if (isNew) "Added prompt \"${prompt.shortLabel}\"" else "Updated prompt")
    }

    fun deletePrompt(promptId: String) {
        val current = settings.current.prompts.filterNot { it.id == promptId }
        if (current.isEmpty()) {
            emitToast("Keep at least one prompt.")
            return
        }
        settings.savePrompts(current)
        if (settings.current.activePromptId == promptId) {
            settings.setActivePromptId(current.first().id)
        }
        emitToast("Prompt deleted")
    }

    fun resetPrompts() {
        settings.resetPrompts()
        emitToast("Restored default prompts")
    }

    fun recordQuizAttempt(quiz: QuizSet, answers: Map<Long, Long>, onRecorded: (QuizAttempt) -> Unit) {
        scope.launch {
            val attempt = withContext(Dispatchers.IO) {
                libraryRepo.recordAttempt(quiz, answers)
            }
            refreshLibrary()
            onRecorded(attempt)
        }
    }

    fun deleteQuiz(quizId: Long) {
        scope.launch {
            withContext(Dispatchers.IO) { libraryRepo.deleteQuiz(quizId) }
            refreshLibrary()
            emitToast("Deleted saved set")
        }
    }

    private data class Quad<A, B, C, D>(val a: A, val b: B, val c: C, val d: D)
}
