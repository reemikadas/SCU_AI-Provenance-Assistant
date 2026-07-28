# Free LLM options for development

Checked against official provider documentation on July 27, 2026. Free tiers and model availability can change, so verify the linked pages before a demonstration.

## Primary and fallback models on OpenRouter

OpenRouter provides an OpenAI compatible endpoint. This project uses the paid Devstral model first and Cohere North Mini Code only when OpenRouter cannot serve the primary request.

```dotenv
LLM_API_KEY=your_openrouter_key
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=mistralai/devstral-2512
LLM_FALLBACK_MODEL=cohere/north-mini-code:free
LLM_MAX_TOKENS=1024
```

The fallback handles provider errors; it does not detect logically incorrect SQL. SQL is still validated by the application before execution. The free endpoint can have low request limits and may become temporarily unavailable, so it is not guaranteed production capacity.

Official documentation:

* https://openrouter.ai/mistralai/devstral-2512
* https://openrouter.ai/cohere/north-mini-code
* https://openrouter.ai/docs/faq

## Alternative: Google Gemini Developer API

Google lists free input and output usage for selected Gemini models and provides an OpenAI compatibility endpoint. Free tier content may be used to improve Google's products, so review the data policy before sending sensitive information.

```dotenv
LLM_API_KEY=your_gemini_api_key
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=gemini-3.6-flash
```

Official documentation:

* https://ai.google.dev/gemini-api/docs/pricing
* https://ai.google.dev/gemini-api/docs/openai

## Alternative: Groq

Groq publishes free plan rate limits for several text models and exposes an OpenAI compatible API. It is a strong option when predictable model selection and low latency matter more than having a router choose the model.

```dotenv
LLM_API_KEY=your_groq_api_key
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.1-8b-instant
```

Official documentation:

* https://console.groq.com/docs/rate-limits
* https://console.groq.com/docs/openai

## Limited trial option: Hugging Face

Hugging Face gives free users a small monthly inference credit rather than a broad unlimited free tier. It is useful for occasional experimentation, but the current free credit is too small to be the primary recommendation for this application.

Official documentation:

* https://huggingface.co/docs/inference-providers/pricing
