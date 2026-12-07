package com.helpagent.app.core

import android.content.Context
import com.helpagent.app.ai.OpenAiClient
import com.helpagent.app.data.ChatRepository
import com.helpagent.app.data.HelpAgentDb
import com.helpagent.app.data.LibraryRepository
import com.helpagent.app.data.SettingsStore
import com.helpagent.app.overlay.OcrEngine
import com.helpagent.app.overlay.OverlayCoordinator

class AppContainer(context: Context) {
    val appContext: Context = context.applicationContext
    val db: HelpAgentDb = HelpAgentDb(appContext)
    val settings: SettingsStore = SettingsStore(db)
    val secrets: SecretStore = SecretStore(appContext)
    val chatRepo: ChatRepository = ChatRepository(db)
    val libraryRepo: LibraryRepository = LibraryRepository(db)
    val aiClient: OpenAiClient = OpenAiClient()
    val ocrEngine: OcrEngine = OcrEngine()
    val coordinator: OverlayCoordinator = OverlayCoordinator(
        appContext = appContext,
        settings = settings,
        secrets = secrets,
        chatRepo = chatRepo,
        libraryRepo = libraryRepo,
        aiClient = aiClient,
        ocrEngine = ocrEngine,
    )
}
