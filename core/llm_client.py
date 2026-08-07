from __future__ import annotations

from dataclasses import dataclass

from openai import OpenAI

from core.config import Settings


@dataclass(frozen=True)
class LLMCompletion:
    content: str
    model: str
    generation_id: str | None = None # Eval code update


class CompatibleLLMClient:
    """Small adapter for OpenAI compatible providers such as OpenRouter and Groq."""

    def __init__(self, settings: Settings):
        self.model = settings.llm_model
        self.fallback_model = settings.llm_fallback_model
        self.use_openrouter_fallbacks = "openrouter.ai" in settings.llm_base_url
        provider_headers = {}
        if "openrouter.ai" in settings.llm_base_url:
            provider_headers = {
                "HTTP-Referer": settings.llm_site_url,
                "X-Title": settings.llm_app_name,
            }
        self.client = OpenAI(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            default_headers=provider_headers,
            timeout=30.0,
            max_retries=1,
        )

    def complete(
        self, messages: list[dict[str, str]], *, max_tokens: int
    ) -> LLMCompletion:
        request_options = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
        }
        if self.use_openrouter_fallbacks and self.fallback_model:
            request_options["extra_body"] = {
                "models": [self.fallback_model],
            }
        response = self.client.chat.completions.create(
            **request_options,
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("The model returned an empty response.")
        return LLMCompletion(content=content,
                             model=response.model or self.model,
                             generation_id=getattr(response, "id", None),) # Eval code update
