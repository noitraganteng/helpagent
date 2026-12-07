"""Provider presets for OpenAI-compatible chat completion services."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_PROVIDER = "openai"


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    base_url: str
    models: tuple[str, ...] = ()
    env_var: str = ""
    key_optional: bool = False
    show_key: bool = True
    hint: str = ""
    docs_url: str = ""
    docs_label: str = "Get a key"

    @property
    def default_model(self) -> str:
        return self.models[0] if self.models else ""


PROVIDERS: tuple[Provider, ...] = (
    Provider(
        id="openai",
        label="OpenAI",
        base_url="https://api.openai.com/v1",
        models=("gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"),
        env_var="OPENAI_API_KEY",
        hint="Official OpenAI API.",
        docs_url="https://platform.openai.com/api-keys",
    ),
    Provider(
        id="openrouter",
        label="OpenRouter",
        base_url="https://openrouter.ai/api/v1",
        models=(
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-sonnet",
            "google/gemini-2.0-flash-001",
        ),
        env_var="OPENROUTER_API_KEY",
        hint="One key for many models, including Claude, Gemini and Llama.",
        docs_url="https://openrouter.ai/keys",
    ),
    Provider(
        id="groq",
        label="Groq",
        base_url="https://api.groq.com/openai/v1",
        models=("llama-3.3-70b-versatile", "llama-3.1-8b-instant"),
        env_var="GROQ_API_KEY",
        hint="Fast inference for open-weight models.",
        docs_url="https://console.groq.com/keys",
    ),
    Provider(
        id="gemini",
        label="Google Gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        models=("gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-1.5-pro"),
        env_var="GEMINI_API_KEY",
        hint="Google AI Studio keys, used through Google's OpenAI-compatible endpoint.",
        docs_url="https://aistudio.google.com/app/apikey",
    ),
    Provider(
        id="deepseek",
        label="DeepSeek",
        base_url="https://api.deepseek.com/v1",
        models=("deepseek-chat", "deepseek-reasoner"),
        env_var="DEEPSEEK_API_KEY",
        hint="DeepSeek chat and reasoning models.",
        docs_url="https://platform.deepseek.com/api_keys",
    ),
    Provider(
        id="mistral",
        label="Mistral",
        base_url="https://api.mistral.ai/v1",
        models=("mistral-small-latest", "mistral-large-latest"),
        env_var="MISTRAL_API_KEY",
        hint="Mistral's hosted models.",
        docs_url="https://console.mistral.ai/api-keys",
    ),
    Provider(
        id="ollama",
        label="Ollama",
        base_url="http://localhost:11434/v1",
        models=("llama3.1", "qwen2.5", "mistral"),
        key_optional=True,
        show_key=False,
        hint="Local models on this machine. Start Ollama and pull a model first.",
        docs_url="https://ollama.com/download",
        docs_label="Download Ollama",
    ),
    Provider(
        id="custom",
        label="Custom endpoint",
        base_url="",
        models=(),
        env_var="HELPAGENT_API_KEY",
        key_optional=True,
        hint="Any service that implements /chat/completions. Works with LM Studio, vLLM, "
        "a gateway, or a self-hosted model.",
        docs_url="",
    ),
)

PROVIDER_BY_ID = {provider.id: provider for provider in PROVIDERS}


def get_provider(provider_id: str | None) -> Provider:
    return PROVIDER_BY_ID.get(provider_id or "", PROVIDERS[0])
