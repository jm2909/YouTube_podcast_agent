from __future__ import annotations
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from core.cache import get_llm, llm_key, set_llm
from core.config import settings
from core.logging_config import get_logger

logger = get_logger(__name__)

def get_chat_model() -> BaseChatModel:
    p = settings.llm_provider

    if p == "sarvam":
        # Sarvam exposes an OpenAI-compatible /v1/chat/completions endpoint
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=settings.sarvam_model,
            openai_api_key=settings.sarvam_api_key,
            openai_api_base=f"{settings.sarvam_base_url}/v1",
            max_tokens=settings.max_tokens,
            default_headers={"api-subscription-key": settings.sarvam_api_key or ""},
        )
    if p == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=settings.openai_model,
                          openai_api_key=settings.openai_api_key,
                          max_tokens=settings.max_tokens)
    if p == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=settings.anthropic_model,
                             anthropic_api_key=settings.anthropic_api_key,
                             max_tokens=settings.max_tokens)
    if p == "deepseek":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=settings.deepseek_model,
                          openai_api_key=settings.deepseek_api_key,
                          openai_api_base=settings.deepseek_base_url,
                          max_tokens=settings.max_tokens)
    if p == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=settings.groq_model,
                        groq_api_key=settings.groq_api_key,
                        max_tokens=settings.max_tokens)
    if p == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=settings.ollama_model,
                          base_url=settings.ollama_base_url,
                          num_predict=settings.max_tokens)
    raise ValueError(f"Unknown provider: {p!r}")


class CachedLLM:
    def __init__(self):
        self._model = get_chat_model()

    def invoke(self, system: str, user: str) -> str:
        key    = llm_key(system, user)
        cached = get_llm(key)
        if cached:
            logger.info("LLM cache HIT — skipping API call")
            return cached
        logger.debug("LLM call — %s / %s", settings.llm_provider, settings.active_model)

        # Inject language instruction for Sarvam
        if settings.llm_provider == "sarvam" and settings.output_language != "en-IN":
            lang_map = {
                "hi-IN": "Hindi", "bn-IN": "Bengali", "gu-IN": "Gujarati",
                "kn-IN": "Kannada", "ml-IN": "Malayalam", "mr-IN": "Marathi",
                "od-IN": "Odia", "pa-IN": "Punjabi", "ta-IN": "Tamil",
                "te-IN": "Telugu",
            }
            lang = lang_map.get(settings.output_language, settings.output_language)
            system = system + f"\n\nIMPORTANT: Respond in {lang} ({settings.output_language})."

        resp = self._model.invoke(
            [SystemMessage(content=system), HumanMessage(content=user)]
        ).content
        set_llm(key, resp)
        return resp
