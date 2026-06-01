from __future__ import annotations
import os
from typing import Literal, Optional
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── LangSmith ──────────────────────────────────────────────────
    langchain_tracing_v2: str           = Field(default="true", env="LANGCHAIN_TRACING_V2")
    langchain_endpoint:   str           = Field(default="https://api.smith.langchain.com", env="LANGCHAIN_ENDPOINT")
    langchain_api_key:    Optional[str] = Field(default=None, env="LANGCHAIN_API_KEY")
    langchain_project:    str           = Field(default="podcast-intelligence-agent", env="LANGCHAIN_PROJECT")

    # ── LLM Provider — DEFAULT: sarvam ─────────────────────────────
    llm_provider: Literal["sarvam", "openai", "anthropic", "deepseek", "groq", "ollama"] = Field(
        default="sarvam", env="LLM_PROVIDER"
    )

    # ── Sarvam (default) ───────────────────────────────────────────
    sarvam_api_key:       Optional[str] = Field(default=None, env="SARVAM_API_KEY")
    sarvam_model:         str           = Field(default="sarvam-2b-v0.5", env="SARVAM_MODEL")
    sarvam_base_url:      str           = Field(default="https://api.sarvam.ai", env="SARVAM_BASE_URL")
    sarvam_chat_url:      str           = Field(default="https://api.sarvam.ai/v1/chat/completions", env="SARVAM_CHAT_URL")
    sarvam_stt_url:       str           = Field(default="https://api.sarvam.ai/speech-to-text", env="SARVAM_STT_URL")
    sarvam_stt_model:     str           = Field(default="saaras:v1", env="SARVAM_STT_MODEL")
    sarvam_language:      str           = Field(default="hi-IN", env="SARVAM_LANGUAGE")
    sarvam_transliterate: bool          = Field(default=False, env="SARVAM_TRANSLITERATE")
    sarvam_audio_chunk_seconds: int     = Field(default=30, env="SARVAM_AUDIO_CHUNK_SECONDS")
    sarvam_auto_detect_language: bool   = Field(default=True, env="SARVAM_AUTO_DETECT_LANGUAGE")

    # ── OpenAI ─────────────────────────────────────────────────────
    openai_api_key: Optional[str] = Field(default=None, env="OPENAI_API_KEY")
    openai_model:   str           = Field(default="gpt-4o", env="OPENAI_MODEL")

    # ── Anthropic ──────────────────────────────────────────────────
    anthropic_api_key: Optional[str] = Field(default=None, env="ANTHROPIC_API_KEY")
    anthropic_model:   str           = Field(default="claude-sonnet-4-20250514", env="ANTHROPIC_MODEL")

    # ── DeepSeek ───────────────────────────────────────────────────
    deepseek_api_key:  Optional[str] = Field(default=None, env="DEEPSEEK_API_KEY")
    deepseek_model:    str           = Field(default="deepseek-chat", env="DEEPSEEK_MODEL")
    deepseek_base_url: str           = Field(default="https://api.deepseek.com/v1", env="DEEPSEEK_BASE_URL")

    # ── Groq ───────────────────────────────────────────────────────
    groq_api_key: Optional[str] = Field(default=None, env="GROQ_API_KEY")
    groq_model:   str           = Field(default="llama-3.3-70b-versatile", env="GROQ_MODEL")

    # ── Ollama ─────────────────────────────────────────────────────
    ollama_base_url: str = Field(default="http://localhost:11434", env="OLLAMA_BASE_URL")
    ollama_model:    str = Field(default="llama3.2", env="OLLAMA_MODEL")

    # ── Transcription ──────────────────────────────────────────────
    transcription_provider: Literal["sarvam", "whisper", "youtube", "none"] = Field(
        default="sarvam", env="TRANSCRIPTION_PROVIDER"
    )
    whisper_model:    str  = Field(default="medium", env="WHISPER_MODEL")
    whisper_language: str  = Field(default="auto", env="WHISPER_LANGUAGE")

    # ── YouTube ────────────────────────────────────────────────────
    youtube_transcript_languages: str = Field(default="en,hi,ta,mr,te,kn,bn,gu,pa", env="YOUTUBE_TRANSCRIPT_LANGUAGES")
    youtube_base_url:             str = Field(default="https://www.youtube.com/watch", env="YOUTUBE_BASE_URL")

    # ── Podcast RSS ────────────────────────────────────────────────
    podcast_rss_timeout:    int            = Field(default=15, env="PODCAST_RSS_TIMEOUT")
    podcast_index_api_url:  str            = Field(default="https://api.podcastindex.org/api/1.0", env="PODCAST_INDEX_API_URL")
    podcast_index_api_key:  Optional[str]  = Field(default=None, env="PODCAST_INDEX_API_KEY")

    # ── SEO ────────────────────────────────────────────────────────
    serpapi_url:     str           = Field(default="https://serpapi.com/search", env="SERPAPI_URL")
    serpapi_key:     Optional[str] = Field(default=None, env="SERPAPI_KEY")
    serpapi_enabled: bool          = Field(default=False, env="SERPAPI_ENABLED")

    # ── Output limits ──────────────────────────────────────────────
    twitter_char_limit:    int = Field(default=280, env="TWITTER_CHAR_LIMIT")
    linkedin_word_limit:   int = Field(default=300, env="LINKEDIN_WORD_LIMIT")
    newsletter_word_limit: int = Field(default=250, env="NEWSLETTER_WORD_LIMIT")
    blog_word_min:         int = Field(default=800, env="BLOG_WORD_MIN")
    blog_word_max:         int = Field(default=1200, env="BLOG_WORD_MAX")

    # ── Output toggles ─────────────────────────────────────────────
    generate_blog:         bool = Field(default=True,  env="GENERATE_BLOG")
    generate_twitter:      bool = Field(default=True,  env="GENERATE_TWITTER")
    generate_linkedin:     bool = Field(default=True,  env="GENERATE_LINKEDIN")
    generate_newsletter:   bool = Field(default=True,  env="GENERATE_NEWSLETTER")
    generate_youtube_desc: bool = Field(default=True,  env="GENERATE_YOUTUBE_DESC")
    generate_show_notes:   bool = Field(default=True,  env="GENERATE_SHOW_NOTES")
    enable_fact_check:     bool = Field(default=False, env="ENABLE_FACT_CHECK")

    # ── Output language ────────────────────────────────────────────
    output_language: str = Field(default="hi-IN", env="OUTPUT_LANGUAGE")

    # ── Cache ──────────────────────────────────────────────────────
    cache_enabled:         bool = Field(default=True,    env="CACHE_ENABLED")
    cache_dir:             str  = Field(default="./cache",env="CACHE_DIR")
    cache_ttl_seconds:     int  = Field(default=86400,   env="CACHE_TTL_SECONDS")
    cache_transcript_ttl:  int  = Field(default=604800,  env="CACHE_TRANSCRIPT_TTL")
    cache_max_size_mb:     int  = Field(default=512,     env="CACHE_MAX_SIZE_MB")

    # ── Logging ────────────────────────────────────────────────────
    log_level:        str = Field(default="INFO",  env="LOG_LEVEL")
    log_dir:          str = Field(default="./logs",env="LOG_DIR")
    log_file:         str = Field(default="podcast_agent.log", env="LOG_FILE")
    log_rotation:     str = Field(default="daily", env="LOG_ROTATION")
    log_max_bytes:    int = Field(default=10485760, env="LOG_MAX_BYTES")
    log_backup_count: int = Field(default=7,        env="LOG_BACKUP_COUNT")

    # ── Agent settings ─────────────────────────────────────────────
    max_tokens:            int = Field(default=6000, env="MAX_TOKENS")
    max_quotes_to_extract: int = Field(default=10,   env="MAX_QUOTES_TO_EXTRACT")
    max_chapters:          int = Field(default=15,   env="MAX_CHAPTERS")
    max_insights:          int = Field(default=8,    env="MAX_INSIGHTS")
    audio_chunk_mb:        int = Field(default=25,   env="AUDIO_CHUNK_MB")

    @property
    def active_model(self) -> str:
        return {
            "sarvam":    self.sarvam_model,
            "openai":    self.openai_model,
            "anthropic": self.anthropic_model,
            "deepseek":  self.deepseek_model,
            "groq":      self.groq_model,
            "ollama":    self.ollama_model,
        }[self.llm_provider]

    @property
    def youtube_language_list(self) -> list[str]:
        return [l.strip() for l in self.youtube_transcript_languages.split(",")]

    def apply_langsmith_env(self) -> None:
        os.environ["LANGCHAIN_TRACING_V2"] = self.langchain_tracing_v2
        os.environ["LANGCHAIN_ENDPOINT"]   = self.langchain_endpoint
        os.environ["LANGCHAIN_PROJECT"]    = self.langchain_project
        if self.langchain_api_key:
            os.environ["LANGCHAIN_API_KEY"] = self.langchain_api_key

    class Config:
        env_file = ".env"
        extra    = "ignore"


settings = Settings()
settings.apply_langsmith_env()
