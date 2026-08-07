from types import SimpleNamespace

from core.config import Settings
from core.llm_client import CompatibleLLMClient


def test_openrouter_uses_devstral_first_and_cohere_as_fallback():
    recorded = {}

    class Completions:
        @staticmethod
        def create(**kwargs):
            recorded.update(kwargs)
            return SimpleNamespace(
                id="gen-test-123", # Eval code update
                model="qwen/qwen3-coder",
                choices=[SimpleNamespace(message=SimpleNamespace(content="SELECT 1"))],
            )

    client = CompatibleLLMClient.__new__(CompatibleLLMClient)
    client.model = "qwen/qwen3-coder"
    client.fallback_model = "deepseek/deepseek-v3.2-20251201"
    client.use_openrouter_fallbacks = True
    client.client = SimpleNamespace(
        chat=SimpleNamespace(completions=Completions())
    )

    result = client.complete([{"role": "user", "content": "Return SQL"}], max_tokens=100)

    assert recorded["model"] == "qwen/qwen3-coder"
    assert recorded["extra_body"] == {
        "models": ["deepseek/deepseek-v3.2-20251201"]
    }
    assert result.content == "SELECT 1"
    assert result.model == "qwen/qwen3-coder"
    assert result.generation_id == "gen-test-123" # Eval code update


def test_non_openrouter_provider_does_not_receive_openrouter_fallback_fields():
    recorded = {}

    class Completions:
        @staticmethod
        def create(**kwargs):
            recorded.update(kwargs)
            return SimpleNamespace(
                model="another-model",
                choices=[SimpleNamespace(message=SimpleNamespace(content="SELECT 1"))],
            )

    client = CompatibleLLMClient.__new__(CompatibleLLMClient)
    client.model = "another-model"
    client.fallback_model = "fallback-model"
    client.use_openrouter_fallbacks = False
    client.client = SimpleNamespace(
        chat=SimpleNamespace(completions=Completions())
    )

    client.complete([{"role": "user", "content": "Return SQL"}], max_tokens=100)

    assert "extra_body" not in recorded


def test_settings_expose_the_requested_model_order():
    settings = Settings()

    assert settings.llm_model == "qwen/qwen3-coder"
    assert settings.llm_fallback_model == "deepseek/deepseek-v3.2-20251201"
