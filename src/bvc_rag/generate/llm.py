"""LLM abstraction: OpenAI-compatible API or Ollama, configurable via .env."""

from __future__ import annotations

from openai import OpenAI

from bvc_rag.config import Settings, get_settings


def get_llm_client(settings: Settings | None = None) -> OpenAI:
    """Create an OpenAI-compatible client based on the configured backend."""
    s = settings or get_settings()

    if s.llm_backend == "ollama":
        return OpenAI(
            base_url=f"{s.ollama_base_url}/v1",
            api_key="ollama",  # Ollama doesn't need a real key
        )
    # Default: OpenAI-compatible API
    return OpenAI(
        base_url=s.openai_base_url,
        api_key=s.openai_api_key,
    )


def get_model_name(settings: Settings | None = None) -> str:
    """Return the model name for the configured backend."""
    s = settings or get_settings()
    if s.llm_backend == "ollama":
        return s.ollama_model
    return s.openai_model


def chat_completion(
    messages: list[dict],
    client: OpenAI | None = None,
    model: str | None = None,
    temperature: float = 0.1,
    max_tokens: int = 1024,
    settings: Settings | None = None,
) -> str:
    """Send a chat completion request and return the response text."""
    s = settings or get_settings()
    c = client or get_llm_client(s)
    m = model or get_model_name(s)

    response = c.chat.completions.create(
        model=m,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""
