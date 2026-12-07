package com.helpagent.app.data

import android.content.ContentValues
import com.helpagent.app.core.ChatMessage
import com.helpagent.app.core.Conversation
import com.helpagent.app.core.MessageAttachment
import org.json.JSONArray
import org.json.JSONObject

class ChatRepository(private val db: HelpAgentDb) {

    fun listConversations(): List<Conversation> {
        val out = mutableListOf<Conversation>()
        db.readableDatabase.rawQuery(
            """
            SELECT id, title, provider_id, model, system_instruction, created_at, updated_at
            FROM conversations
            ORDER BY updated_at DESC, id DESC
            """.trimIndent(),
            null,
        ).use { c ->
            while (c.moveToNext()) {
                out.add(
                    Conversation(
                        id = c.getLong(0),
                        title = c.getString(1),
                        providerId = c.getString(2),
                        model = c.getString(3),
                        systemInstruction = c.getString(4),
                        createdAt = c.getLong(5),
                        updatedAt = c.getLong(6),
                    )
                )
            }
        }
        return out
    }

    fun getConversation(id: Long): Conversation? {
        db.readableDatabase.rawQuery(
            """
            SELECT id, title, provider_id, model, system_instruction, created_at, updated_at
            FROM conversations WHERE id = ?
            """.trimIndent(),
            arrayOf(id.toString()),
        ).use { c ->
            if (!c.moveToFirst()) return null
            return Conversation(
                id = c.getLong(0),
                title = c.getString(1),
                providerId = c.getString(2),
                model = c.getString(3),
                systemInstruction = c.getString(4),
                createdAt = c.getLong(5),
                updatedAt = c.getLong(6),
            )
        }
    }

    fun listMessages(conversationId: Long): List<ChatMessage> {
        val out = mutableListOf<ChatMessage>()
        db.readableDatabase.rawQuery(
            """
            SELECT id, conversation_id, role, content, context_text, attachments_json, status, error, model, created_at
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """.trimIndent(),
            arrayOf(conversationId.toString()),
        ).use { c ->
            while (c.moveToNext()) {
                out.add(
                    ChatMessage(
                        id = c.getLong(0),
                        conversationId = c.getLong(1),
                        role = c.getString(2),
                        content = c.getString(3),
                        contextText = c.getString(4),
                        attachments = parseAttachments(c.getString(5)),
                        status = c.getString(6),
                        error = c.getString(7),
                        model = c.getString(8),
                        createdAt = c.getLong(9),
                    )
                )
            }
        }
        return out
    }

    fun createConversation(title: String, providerId: String, model: String): Conversation {
        val now = System.currentTimeMillis()
        val cv = ContentValues().apply {
            put("title", title.trim().ifEmpty { "New chat" }.take(80))
            put("provider_id", providerId)
            put("model", model)
            put("system_instruction", "")
            put("created_at", now)
            put("updated_at", now)
        }
        val id = db.writableDatabase.insertOrThrow("conversations", null, cv)
        return Conversation(id, cv.getAsString("title"), providerId, model, "", now, now)
    }

    fun touch(conversationId: Long, providerId: String, model: String) {
        val cv = ContentValues().apply {
            put("provider_id", providerId)
            put("model", model)
            put("updated_at", System.currentTimeMillis())
        }
        db.writableDatabase.update("conversations", cv, "id = ?", arrayOf(conversationId.toString()))
    }

    fun renameConversation(conversationId: Long, newTitle: String): String {
        val cleaned = newTitle.trim().ifEmpty { "New chat" }.take(80)
        val cv = ContentValues().apply {
            put("title", cleaned)
            put("updated_at", System.currentTimeMillis())
        }
        db.writableDatabase.update("conversations", cv, "id = ?", arrayOf(conversationId.toString()))
        return cleaned
    }

    fun deleteConversation(conversationId: Long) {
        db.writableDatabase.delete("conversations", "id = ?", arrayOf(conversationId.toString()))
    }

    fun clearAllConversations() {
        db.writableDatabase.delete("conversations", null, null)
    }

    fun addMessage(
        conversationId: Long,
        role: String,
        content: String,
        contextText: String = "",
        attachments: List<MessageAttachment> = emptyList(),
        status: String = "complete",
        error: String = "",
        model: String = "",
    ): ChatMessage {
        val now = System.currentTimeMillis()
        val cv = ContentValues().apply {
            put("conversation_id", conversationId)
            put("role", role)
            put("content", content)
            put("context_text", contextText)
            put("attachments_json", serializeAttachments(attachments))
            put("status", status)
            put("error", error)
            put("model", model)
            put("created_at", now)
        }
        val id = db.writableDatabase.insertOrThrow("messages", null, cv)
        val touchCv = ContentValues().apply { put("updated_at", now) }
        db.writableDatabase.update("conversations", touchCv, "id = ?", arrayOf(conversationId.toString()))
        return ChatMessage(
            id = id,
            conversationId = conversationId,
            role = role,
            content = content,
            contextText = contextText,
            attachments = attachments,
            status = status,
            error = error,
            model = model,
            createdAt = now,
        )
    }

    fun deleteMessage(messageId: Long) {
        db.writableDatabase.delete("messages", "id = ?", arrayOf(messageId.toString()))
    }

    fun conversationCount(): Int {
        db.readableDatabase.rawQuery("SELECT COUNT(id) FROM conversations", null).use { c ->
            return if (c.moveToFirst()) c.getInt(0) else 0
        }
    }

    fun messageCount(conversationId: Long): Int {
        db.readableDatabase.rawQuery(
            "SELECT COUNT(id) FROM messages WHERE conversation_id = ?",
            arrayOf(conversationId.toString()),
        ).use { c ->
            return if (c.moveToFirst()) c.getInt(0) else 0
        }
    }

    private fun serializeAttachments(items: List<MessageAttachment>): String {
        if (items.isEmpty()) return "[]"
        val arr = JSONArray()
        for (item in items) {
            arr.put(
                JSONObject()
                    .put("kind", item.kind)
                    .put("name", item.name)
                    .put("characters", item.characters)
                    .put("truncated", item.truncated)
            )
        }
        return arr.toString()
    }

    private fun parseAttachments(raw: String?): List<MessageAttachment> {
        if (raw.isNullOrBlank() || raw == "[]") return emptyList()
        return runCatching {
            val arr = JSONArray(raw)
            buildList {
                for (i in 0 until arr.length()) {
                    val obj = arr.optJSONObject(i) ?: continue
                    add(
                        MessageAttachment(
                            kind = obj.optString("kind", "file"),
                            name = obj.optString("name", "Attachment"),
                            characters = obj.optInt("characters", 0),
                            truncated = obj.optBoolean("truncated", false),
                        )
                    )
                }
            }
        }.getOrDefault(emptyList())
    }
}
