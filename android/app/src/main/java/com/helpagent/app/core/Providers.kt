package com.helpagent.app.core

object Providers {
    const val DEFAULT_ID = "openai"

    val ALL: List<ProviderPreset> = listOf(
        ProviderPreset(
            id = "openai",
            label = "OpenAI",
            baseUrl = "https://api.openai.com/v1",
            models = listOf("gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"),
            hint = "Official OpenAI API.",
            docsUrl = "https://platform.openai.com/api-keys",
        ),
        ProviderPreset(
            id = "openrouter",
            label = "OpenRouter",
            baseUrl = "https://openrouter.ai/api/v1",
            models = listOf(
                "openai/gpt-4o-mini",
                "anthropic/claude-3.5-sonnet",
                "google/gemini-2.0-flash-001",
            ),
            hint = "One key for many models, including Claude, Gemini and Llama.",
            docsUrl = "https://openrouter.ai/keys",
        ),
        ProviderPreset(
            id = "groq",
            label = "Groq",
            baseUrl = "https://api.groq.com/openai/v1",
            models = listOf("llama-3.3-70b-versatile", "llama-3.1-8b-instant"),
            hint = "Fast inference for open-weight models.",
            docsUrl = "https://console.groq.com/keys",
        ),
        ProviderPreset(
            id = "gemini",
            label = "Google Gemini",
            baseUrl = "https://generativelanguage.googleapis.com/v1beta/openai",
            models = listOf("gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-1.5-pro"),
            hint = "Google AI Studio keys via Google's OpenAI-compatible endpoint.",
            docsUrl = "https://aistudio.google.com/app/apikey",
        ),
        ProviderPreset(
            id = "deepseek",
            label = "DeepSeek",
            baseUrl = "https://api.deepseek.com/v1",
            models = listOf("deepseek-chat", "deepseek-reasoner"),
            hint = "DeepSeek chat and reasoning models.",
            docsUrl = "https://platform.deepseek.com/api_keys",
        ),
        ProviderPreset(
            id = "mistral",
            label = "Mistral",
            baseUrl = "https://api.mistral.ai/v1",
            models = listOf("mistral-small-latest", "mistral-large-latest"),
            hint = "Mistral's hosted models.",
            docsUrl = "https://console.mistral.ai/api-keys",
        ),
        ProviderPreset(
            id = "ollama",
            label = "Ollama",
            baseUrl = "http://192.168.1.100:11434/v1",
            models = listOf("llama3.1", "qwen2.5", "mistral"),
            keyOptional = true,
            showKey = false,
            hint = "Self-hosted Ollama server on your PC or local network (set your host IP).",
            docsUrl = "https://ollama.com/download",
            docsLabel = "Download Ollama",
        ),
        ProviderPreset(
            id = "custom",
            label = "Custom endpoint",
            baseUrl = "",
            models = emptyList(),
            keyOptional = true,
            hint = "Any service implementing /chat/completions (LM Studio, vLLM, gateway, or self-hosted).",
        ),
    )

    private val byId = ALL.associateBy { it.id }

    fun get(id: String?): ProviderPreset = byId[id.orEmpty()] ?: ALL.first()
}
