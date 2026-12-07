package com.helpagent.app.ai

import com.helpagent.app.core.AiConfig
import com.helpagent.app.core.OutboundMessage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import okhttp3.Call
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.coroutines.coroutineContext

class AiClientException(message: String) : Exception(message)

class OpenAiClient(
    private val http: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(120, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build(),
) {
    suspend fun streamChat(
        config: AiConfig,
        messages: List<OutboundMessage>,
        onDelta: (String) -> Unit,
        onCallCreated: (Call) -> Unit = {},
    ): String = withContext(Dispatchers.IO) {
        val base = config.baseUrl.trim().trimEnd('/')
        if (base.isEmpty()) throw AiClientException("Set an API base URL in Settings first.")
        if (config.model.isBlank()) throw AiClientException("Choose or enter a model in Settings first.")

        val payload = JSONObject().apply {
            put("model", config.model.trim())
            put("stream", true)
            put("messages", buildMessagesJson(messages))
        }

        val reqBuilder = Request.Builder()
            .url("$base/chat/completions")
            .header("Accept", "text/event-stream")
            .header("Content-Type", "application/json")
            .post(payload.toString().toRequestBody(JSON_MEDIA))

        if (config.apiKey.isNotBlank()) {
            reqBuilder.header("Authorization", "Bearer ${config.apiKey.trim()}")
        }
        if (config.provider.id == "openrouter") {
            reqBuilder.header("HTTP-Referer", "https://helpagent.local")
            reqBuilder.header("X-Title", "HelpAgent")
        }

        val call = http.newCall(reqBuilder.build())
        onCallCreated(call)

        val accumulated = StringBuilder()
        try {
            call.execute().use { response ->
                val body = response.body
                if (!response.isSuccessful) {
                    val rawErr = body?.string().orEmpty()
                    throw AiClientException(extractErrorMessage(response.code, rawErr))
                }
                if (body == null) throw AiClientException("Empty response from server.")

                val contentType = response.header("Content-Type").orEmpty().lowercase()
                if (!contentType.contains("event-stream")) {
                    val raw = body.string()
                    val single = parseNonStreamContent(raw)
                    if (single.isNotEmpty()) {
                        accumulated.append(single)
                        onDelta(single)
                    }
                    return@withContext accumulated.toString()
                }

                val reader = body.charStream().buffered()
                while (true) {
                    coroutineContext.ensureActive()
                    val line = reader.readLine() ?: break
                    val trimmed = line.trim()
                    if (trimmed.isEmpty() || trimmed.startsWith(":")) continue
                    if (!trimmed.startsWith("data:")) continue
                    val data = trimmed.removePrefix("data:").trim()
                    if (data == "[DONE]") break

                    val piece = parseSseDelta(data)
                    if (piece.isNotEmpty()) {
                        accumulated.append(piece)
                        onDelta(piece)
                    }
                }
            }
        } catch (e: CancellationException) {
            call.cancel()
            throw e
        } catch (e: AiClientException) {
            throw e
        } catch (e: IOException) {
            if (call.isCanceled()) throw CancellationException("Stopped by user")
            throw AiClientException("Network error: ${e.message ?: "could not reach server"}")
        } catch (e: Exception) {
            throw AiClientException(e.message ?: "Unexpected error while streaming reply.")
        }
        accumulated.toString()
    }

    suspend fun listModels(config: AiConfig): List<String> = withContext(Dispatchers.IO) {
        val base = config.baseUrl.trim().trimEnd('/')
        if (base.isEmpty()) throw AiClientException("Enter a base URL before loading models.")
        val reqBuilder = Request.Builder()
            .url("$base/models")
            .header("Accept", "application/json")
            .get()
        if (config.apiKey.isNotBlank()) {
            reqBuilder.header("Authorization", "Bearer ${config.apiKey.trim()}")
        }
        try {
            http.newCall(reqBuilder.build()).execute().use { response ->
                val raw = response.body?.string().orEmpty()
                if (!response.isSuccessful) {
                    throw AiClientException(extractErrorMessage(response.code, raw))
                }
                val root = JSONObject(raw)
                val arr = root.optJSONArray("data") ?: JSONArray()
                val ids = mutableListOf<String>()
                for (i in 0 until arr.length()) {
                    val id = arr.optJSONObject(i)?.optString("id").orEmpty().trim()
                    if (id.isNotEmpty()) ids.add(id)
                }
                ids.distinct().sorted()
            }
        } catch (e: AiClientException) {
            throw e
        } catch (e: Exception) {
            throw AiClientException("Could not load models: ${e.message ?: "network error"}")
        }
    }

    suspend fun testConnection(config: AiConfig): String {
        val models = listModels(config)
        return if (models.isNotEmpty()) {
            "Connected to ${config.provider.label} (${models.size} models available)."
        } else {
            "Connected to ${config.provider.label}."
        }
    }

    companion object {
        private val JSON_MEDIA = "application/json; charset=utf-8".toMediaType()

        fun buildMessagesJson(messages: List<OutboundMessage>): JSONArray {
            val array = JSONArray()
            for (msg in messages) {
                val obj = JSONObject()
                obj.put("role", msg.role)
                if (!msg.imageDataUrl.isNullOrBlank() && msg.role == "user") {
                    val parts = JSONArray()
                    parts.put(JSONObject().put("type", "text").put("text", msg.text))
                    parts.put(
                        JSONObject()
                            .put("type", "image_url")
                            .put("image_url", JSONObject().put("url", msg.imageDataUrl))
                    )
                    obj.put("content", parts)
                } else {
                    obj.put("content", msg.text)
                }
                array.put(obj)
            }
            return array
        }

        fun parseSseDelta(jsonLine: String): String {
            val obj = runCatching { JSONObject(jsonLine) }.getOrNull() ?: return ""
            val err = obj.optJSONObject("error")?.optString("message").orEmpty()
            if (err.isNotBlank()) throw AiClientException(err)
            val choices = obj.optJSONArray("choices") ?: return ""
            if (choices.length() == 0) return ""
            val choice = choices.optJSONObject(0) ?: return ""
            val delta = choice.optJSONObject("delta") ?: choice.optJSONObject("message") ?: return ""
            val content = delta.opt("content")
            return when (content) {
                is String -> content
                is JSONArray -> buildString {
                    for (i in 0 until content.length()) {
                        val part = content.optJSONObject(i)
                        if (part?.optString("type") == "text") {
                            append(part.optString("text"))
                        }
                    }
                }
                else -> ""
            }
        }

        fun parseNonStreamContent(raw: String): String {
            val obj = runCatching { JSONObject(raw) }.getOrNull() ?: return ""
            val choices = obj.optJSONArray("choices") ?: return ""
            if (choices.length() == 0) return ""
            val msg = choices.optJSONObject(0)?.optJSONObject("message") ?: return ""
            return msg.optString("content")
        }

        fun extractErrorMessage(code: Int, rawBody: String): String {
            val parsed = runCatching {
                val obj = JSONObject(rawBody)
                obj.optJSONObject("error")?.optString("message")
                    ?.takeIf { it.isNotBlank() }
                    ?: obj.optString("message").takeIf { it.isNotBlank() }
            }.getOrNull()
            return when {
                !parsed.isNullOrBlank() -> "HTTP $code: $parsed"
                code == 401 -> "HTTP 401: Invalid API key. Check Settings."
                code == 403 -> "HTTP 403: Access denied for this model or key."
                code == 404 -> "HTTP 404: Endpoint or model not found."
                code == 429 -> "HTTP 429: Rate limit or quota exceeded."
                else -> "HTTP $code: ${rawBody.take(180).ifBlank { "request failed" }}"
            }
        }
    }
}
