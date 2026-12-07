package com.helpagent.app

import com.helpagent.app.ai.AiClientException
import com.helpagent.app.ai.OpenAiClient
import com.helpagent.app.core.ChatMessage
import com.helpagent.app.core.DEFAULT_PROMPTS
import com.helpagent.app.core.PromptEngine
import com.helpagent.app.core.Providers
import com.helpagent.app.core.QuizOption
import com.helpagent.app.core.QuizQuestion
import com.helpagent.app.core.QuizSet
import com.helpagent.app.core.ScreenPrompt
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PromptEngineTest {

    @Test
    fun defaultPromptShortLabelsAreClean() {
        val labels = DEFAULT_PROMPTS.map { it.shortLabel }
        assertEquals(listOf("Solve", "Explain", "Fix error", "Summarize"), labels)

        val custom = ScreenPrompt("p1", "Translate Spanish paragraph", "Translate cleanly.")
        assertEquals("Translate", custom.shortLabel)
    }

    @Test
    fun composeScreenContextIncludesPromptStandingAndScreenBlock() {
        val prompt = DEFAULT_PROMPTS.first()
        val result = PromptEngine.composeScreenContext(
            capturedText = "2x^2 - 8x + 6 = 0",
            prompt = prompt,
            standingInstructions = "Keep it under 3 lines.",
        )
        assertTrue(result.contains("Task (Solve what's on my screen):"))
        assertTrue(result.contains("Standing instructions: Keep it under 3 lines."))
        assertTrue(result.contains("<<<SCREEN_CAPTURE\n2x^2 - 8x + 6 = 0\nSCREEN_CAPTURE>>>"))
    }

    @Test
    fun buildChatMessagesAttachesPendingVisionImageOnlyToLastUserMessage() {
        val history = listOf(
            ChatMessage(id = 1, conversationId = 1, role = "user", content = "Hi"),
            ChatMessage(id = 2, conversationId = 1, role = "assistant", content = "Hello"),
            ChatMessage(id = 3, conversationId = 1, role = "assistant", content = "bad", status = "error"),
            ChatMessage(
                id = 4,
                conversationId = 1,
                role = "user",
                content = "Solve this",
                contextText = "Task: Solve screenshot",
            ),
        )
        val dataUrl = "data:image/jpeg;base64,AAAA"
        val messages = PromptEngine.buildChatMessages("", history, pendingImageDataUrl = dataUrl)

        assertEquals(4, messages.size) // system + 3 complete messages
        assertEquals("system", messages[0].role)
        assertEquals(null, messages[1].imageDataUrl)
        assertEquals("Task: Solve screenshot", messages[3].text)
        assertEquals(dataUrl, messages[3].imageDataUrl)

        val json = OpenAiClient.buildMessagesJson(messages)
        val lastContent = json.getJSONObject(3).getJSONArray("content")
        assertEquals("text", lastContent.getJSONObject(0).getString("type"))
        assertEquals("image_url", lastContent.getJSONObject(1).getString("type"))
        assertEquals(dataUrl, lastContent.getJSONObject(1).getJSONObject("image_url").getString("url"))
    }

    @Test
    fun parseSseDeltaAndErrorExtraction() {
        val delta = OpenAiClient.parseSseDelta(
            """{"choices":[{"delta":{"content":"x = 1 or x = 3"}}]}"""
        )
        assertEquals("x = 1 or x = 3", delta)

        val err = OpenAiClient.extractErrorMessage(401, """{"error":{"message":"Bad key"}}""")
        assertEquals("HTTP 401: Bad key", err)

        var threw = false
        try {
            OpenAiClient.parseSseDelta("""{"error":{"message":"Quota exceeded"}}""")
        } catch (e: AiClientException) {
            threw = e.message == "Quota exceeded"
        }
        assertTrue(threw)
    }

    @Test
    fun gradeQuizAndProvidersPresets() {
        assertEquals(8, Providers.ALL.size)
        assertEquals("openai", Providers.get("unknown").id)
        assertEquals("New chat", PromptEngine.conversationTitle("   "))

        val quiz = QuizSet(
            id = 1,
            title = "Math",
            description = "",
            difficulty = "easy",
            createdAt = 0,
            questions = listOf(
                QuizQuestion(
                    id = 10,
                    quizId = 1,
                    type = "mcq",
                    prompt = "2 + 2?",
                    explanation = "4",
                    options = listOf(
                        QuizOption(100, 10, "4", true),
                        QuizOption(101, 10, "5", false),
                    ),
                ),
                QuizQuestion(
                    id = 11,
                    quizId = 1,
                    type = "true_false",
                    prompt = "Sky is blue",
                    explanation = "Yes",
                    options = listOf(
                        QuizOption(110, 11, "True", true),
                        QuizOption(111, 11, "False", false),
                    ),
                ),
            ),
        )
        val (score, total, pct) = PromptEngine.gradeQuiz(quiz, mapOf(10L to 100L, 11L to 111L))
        assertEquals(1, score)
        assertEquals(2, total)
        assertEquals(50, pct)
    }
}
