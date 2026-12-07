package com.helpagent.app.data

import android.content.ContentValues
import com.helpagent.app.core.AppSettings
import com.helpagent.app.core.DEFAULT_PROMPTS
import com.helpagent.app.core.PromptEngine
import com.helpagent.app.core.Providers
import com.helpagent.app.core.ScreenPrompt
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject

class SettingsStore(private val db: HelpAgentDb) {
    private val _state = MutableStateFlow(loadAll())
    val state: StateFlow<AppSettings> = _state.asStateFlow()

    val current: AppSettings get() = _state.value

    private fun readRawMap(): Map<String, String> {
        val map = HashMap<String, String>()
        db.readableDatabase.rawQuery("SELECT key, value FROM settings", null).use { c ->
            while (c.moveToNext()) {
                map[c.getString(0)] = c.getString(1)
            }
        }
        return map
    }

    private fun putPairs(pairs: Map<String, String>) {
        val writable = db.writableDatabase
        writable.beginTransaction()
        try {
            val cv = ContentValues()
            for ((k, v) in pairs) {
                cv.clear()
                cv.put("key", k)
                cv.put("value", v)
                writable.insertWithOnConflict(
                    "settings",
                    null,
                    cv,
                    android.database.sqlite.SQLiteDatabase.CONFLICT_REPLACE,
                )
            }
            writable.setTransactionSuccessful()
        } finally {
            writable.endTransaction()
        }
        _state.value = loadAll()
    }

    fun set(key: String, value: String) = putPairs(mapOf(key to value))

    fun setBool(key: String, value: Boolean) = set(key, if (value) "true" else "false")

    fun saveOverlaySettings(
        captureMode: String,
        captureEngine: String,
        overlayInvisible: Boolean,
        showScanBeam: Boolean,
        overlayStartPill: Boolean,
        animationsEnabled: Boolean,
        overlayOpacity: Int,
    ) {
        putPairs(
            mapOf(
                "capture_mode" to captureMode,
                "capture_engine" to captureEngine,
                "overlay_invisible" to overlayInvisible.toString(),
                "show_scan_beam" to showScanBeam.toString(),
                "overlay_start_pill" to overlayStartPill.toString(),
                "animations_enabled" to animationsEnabled.toString(),
                "overlay_opacity" to overlayOpacity.coerceIn(70, 100).toString(),
            )
        )
    }

    fun setProvider(providerId: String) {
        set("provider", Providers.get(providerId).id)
    }

    fun saveProviderConfig(providerId: String, model: String, baseUrl: String) {
        val id = Providers.get(providerId).id
        putPairs(
            mapOf(
                "provider" to id,
                "model:$id" to model.trim(),
                "base_url:$id" to baseUrl.trim().trimEnd('/'),
            )
        )
    }

    fun setPrivacy(enabled: Boolean) = setBool("overlay_invisible", enabled)

    fun setActivePromptId(promptId: String) {
        set("active_prompt_id", promptId.trim().ifEmpty { "solve" })
    }

    fun savePrompts(prompts: List<ScreenPrompt>) {
        val arr = JSONArray()
        for (p in prompts) {
            arr.put(
                JSONObject()
                    .put("id", p.id)
                    .put("title", p.title.take(80))
                    .put("instruction", p.instruction.take(2000))
                    .put("shortcut", p.shortcut.take(40))
                    .put("icon", p.icon.ifBlank { "eye" })
            )
        }
        set("screen_prompts", arr.toString())
    }

    fun resetPrompts(): List<ScreenPrompt> {
        val arr = JSONArray()
        for (p in DEFAULT_PROMPTS) {
            arr.put(
                JSONObject()
                    .put("id", p.id)
                    .put("title", p.title)
                    .put("instruction", p.instruction)
                    .put("shortcut", p.shortcut)
                    .put("icon", p.icon)
            )
        }
        putPairs(
            mapOf(
                "screen_prompts" to arr.toString(),
                "active_prompt_id" to DEFAULT_PROMPTS.first().id,
            )
        )
        return DEFAULT_PROMPTS
    }

    fun setStandingInstructions(text: String) {
        set("standing_instructions", text.trim())
    }

    private fun loadAll(): AppSettings {
        val raw = readRawMap()
        fun bool(key: String, default: Boolean): Boolean = when (raw[key]?.lowercase()?.trim()) {
            "true", "1", "yes", "on" -> true
            "false", "0", "no", "off" -> false
            else -> default
        }

        val models = HashMap<String, String>()
        val urls = HashMap<String, String>()
        for ((k, v) in raw) {
            if (k.startsWith("model:")) models[k.removePrefix("model:")] = v
            if (k.startsWith("base_url:")) urls[k.removePrefix("base_url:")] = v
        }

        val prompts = parsePrompts(raw["screen_prompts"])
        return AppSettings(
            providerId = raw["provider"]?.takeIf { it.isNotBlank() } ?: Providers.DEFAULT_ID,
            captureMode = raw["capture_mode"]?.takeIf { it in setOf("fullscreen", "region") } ?: "fullscreen",
            captureEngine = raw["capture_engine"]?.takeIf { it in setOf("ocr", "vision") } ?: "ocr",
            overlayInvisible = bool("overlay_invisible", true),
            showScanBeam = bool("show_scan_beam", true),
            overlayStartPill = bool("overlay_start_pill", false),
            animationsEnabled = bool("animations_enabled", true),
            overlayOpacity = (raw["overlay_opacity"]?.toIntOrNull() ?: 96).coerceIn(70, 100),
            activePromptId = raw["active_prompt_id"]?.takeIf { it.isNotBlank() } ?: prompts.first().id,
            standingInstructions = raw["standing_instructions"]?.trim().orEmpty(),
            prompts = prompts,
            modelByProvider = models,
            baseUrlByProvider = urls,
        )
    }

    private fun parsePrompts(json: String?): List<ScreenPrompt> {
        if (json.isNullOrBlank()) return DEFAULT_PROMPTS
        return runCatching {
            val arr = JSONArray(json)
            val list = mutableListOf<ScreenPrompt>()
            val seen = HashSet<String>()
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                val title = obj.optString("title").trim()
                if (title.isEmpty()) continue
                var id = obj.optString("id").trim().ifEmpty { PromptEngine.newPromptId() }
                if (!seen.add(id)) id = "${id}_$i"
                list.add(
                    ScreenPrompt(
                        id = id,
                        title = title.take(80),
                        instruction = obj.optString("instruction").trim().take(2000),
                        shortcut = obj.optString("shortcut").trim().take(40),
                        icon = obj.optString("icon").trim().ifEmpty { "eye" },
                    )
                )
            }
            list.ifEmpty { DEFAULT_PROMPTS }
        }.getOrDefault(DEFAULT_PROMPTS)
    }
}
