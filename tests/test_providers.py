"""Per-provider keys, endpoint defaults and the legacy settings migration."""

import pytest

from app.ai.providers import PROVIDERS, get_provider
from app.core.errors import AIConfigError
from app.core.secrets import SecretStore


class FakeKeyring:
    def __init__(self):
        self.data: dict[tuple[str, str], str] = {}

    def get_password(self, service, user):
        return self.data.get((service, user))

    def set_password(self, service, user, value):
        self.data[(service, user)] = value

    def delete_password(self, service, user):
        self.data.pop((service, user), None)


def test_provider_ids_are_unique_and_resolvable():
    ids = [provider.id for provider in PROVIDERS]
    assert len(ids) == len(set(ids))
    assert get_provider("groq").label == "Groq"
    assert get_provider("nope").id == "openai"


def test_secret_store_keeps_keys_per_provider():
    store = SecretStore()
    store._keyring = FakeKeyring()

    store.set("sk-openai", "openai")
    store.set("gsk-groq-1234567890", "groq")
    assert store.get("openai") == "sk-openai"
    assert store.get("groq") == "gsk-groq-1234567890"
    assert store.masked("groq").startswith("gsk-g")
    assert store.masked("groq").endswith("7890")

    store.clear("groq")
    assert store.get("groq") == ""
    assert store.get("openai") == "sk-openai"


def test_secret_store_reads_the_legacy_openai_entry():
    store = SecretStore()
    keyring = FakeKeyring()
    store._keyring = keyring
    keyring.data[("QuizAI", "openai_api_key")] = "sk-legacy"

    assert store.get("openai") == "sk-legacy"
    store.set("sk-new", "openai")
    assert store.get("openai") == "sk-new"


def test_legacy_settings_move_to_the_openai_profile(db):
    from app.core.settings import SettingsService

    settings = SettingsService(db)
    settings.set("model", "gpt-4o")
    settings.set("base_url", "https://proxy.example/v1")

    settings.migrate_legacy_ai_settings()

    assert settings.get("provider") == "openai"
    assert settings.ai_model("openai") == "gpt-4o"
    assert settings.ai_base_url("openai") == "https://proxy.example/v1"

    # A second run must not overwrite a provider chosen later.
    settings.set("provider", "groq")
    settings.migrate_legacy_ai_settings()
    assert settings.get("provider") == "groq"


def test_context_uses_the_active_provider_key_and_defaults(ctx):
    ctx.settings.set("provider", "groq")
    ctx.secrets.set("gsk-test", "groq")

    assert ctx.provider().id == "groq"
    assert ctx.api_key() == "gsk-test"
    assert ctx.has_api_key

    config = ctx.ai_config()
    assert config.provider_name == "Groq"
    assert config.base_url == "https://api.groq.com/openai/v1"
    assert config.model == "llama-3.3-70b-versatile"
    assert config.allow_empty_key is False


def test_each_provider_remembers_its_own_model(ctx):
    ctx.settings.set_ai_model("openai", "gpt-4o")
    ctx.settings.set_ai_model("groq", "llama-3.1-8b-instant")
    ctx.secrets.set("gsk-test", "groq")

    ctx.settings.set("provider", "groq")
    assert ctx.ai_config().model == "llama-3.1-8b-instant"

    ctx.secrets.set("sk-test", "openai")
    ctx.settings.set("provider", "openai")
    assert ctx.ai_config().model == "gpt-4o"


def test_environment_variable_overrides_the_stored_key(ctx, monkeypatch):
    ctx.settings.set("provider", "openrouter")
    ctx.secrets.set("stored-key", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "env-key")

    assert ctx.api_key() == "env-key"
    assert ctx.api_key_source() == "environment"
    assert ctx.ai_config().api_key == "env-key"


def test_ollama_needs_no_key(ctx):
    ctx.settings.set("provider", "ollama")

    assert ctx.has_api_key
    config = ctx.ai_config()
    assert config.allow_empty_key is True
    assert config.supports_json_mode is False
    assert config.base_url == "http://localhost:11434/v1"


def test_custom_endpoint_requires_a_base_url(ctx):
    ctx.settings.set("provider", "custom")
    ctx.settings.set_ai_model("custom", "my-model")

    with pytest.raises(AIConfigError):
        ctx.ai_config()

    ctx.settings.set_ai_base_url("custom", "http://localhost:1234/v1")
    config = ctx.ai_config()
    assert config.base_url == "http://localhost:1234/v1"
    assert config.allow_empty_key is True


def test_missing_key_is_reported_for_the_provider(ctx):
    ctx.settings.set("provider", "mistral")
    with pytest.raises(AIConfigError) as error:
        ctx.ai_config()
    assert "Mistral" in str(error.value)
