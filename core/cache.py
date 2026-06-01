from __future__ import annotations
import hashlib
from pathlib import Path
from typing import Any, Optional
import diskcache
from core.config import settings
from core.logging_config import get_logger

logger = get_logger(__name__)
_llm_cache:        Optional[diskcache.Cache] = None
_transcript_cache: Optional[diskcache.Cache] = None

def _init():
    global _llm_cache, _transcript_cache
    if not settings.cache_enabled: return
    base = Path(settings.cache_dir)
    for sub in ("llm", "transcripts"): (base / sub).mkdir(parents=True, exist_ok=True)
    limit = settings.cache_max_size_mb * 1024 * 1024
    _llm_cache        = diskcache.Cache(str(base / "llm"),         size_limit=limit // 2)
    _transcript_cache = diskcache.Cache(str(base / "transcripts"), size_limit=limit // 2)
    logger.info("Cache ready — dir=%s", settings.cache_dir)

_init()

def _h(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]

def llm_key(system: str, user: str) -> str:
    return f"llm::{settings.llm_provider}::{settings.active_model}::{_h(system+user)}"

def transcript_key(source: str) -> str:
    return f"transcript::{_h(source)}"

def request_key(source: str) -> str:
    return f"request::{_h(source.strip().lower())}"

def get_llm(key: str) -> Optional[str]:
    if not settings.cache_enabled or not _llm_cache: return None
    v = _llm_cache.get(key)
    if v: logger.debug("LLM cache HIT")
    return v

def set_llm(key: str, val: str) -> None:
    if settings.cache_enabled and _llm_cache:
        _llm_cache.set(key, val, expire=settings.cache_ttl_seconds)

def get_transcript(key: str) -> Optional[Any]:
    if not settings.cache_enabled or not _transcript_cache: return None
    v = _transcript_cache.get(key)
    if v: logger.info("Transcript cache HIT")
    return v

def set_transcript(key: str, val: Any) -> None:
    if settings.cache_enabled and _transcript_cache:
        _transcript_cache.set(key, val, expire=settings.cache_transcript_ttl)

def get_request(key: str) -> Optional[dict]:
    if not settings.cache_enabled or not _llm_cache: return None
    return _llm_cache.get(request_key(key))

def set_request(key: str, data: dict) -> None:
    if settings.cache_enabled and _llm_cache:
        _llm_cache.set(request_key(key), data, expire=settings.cache_ttl_seconds)

def cache_stats() -> dict:
    if not settings.cache_enabled: return {"enabled": False}
    return {
        "enabled":           True,
        "llm_items":         len(_llm_cache) if _llm_cache else 0,
        "transcript_items":  len(_transcript_cache) if _transcript_cache else 0,
        "llm_size_mb":       round(_llm_cache.volume() / 1e6, 2) if _llm_cache else 0,
        "transcript_size_mb":round(_transcript_cache.volume() / 1e6, 2) if _transcript_cache else 0,
    }

def clear_cache() -> dict:
    cleared = {}
    if _llm_cache:        _llm_cache.clear();        cleared["llm"] = "cleared"
    if _transcript_cache: _transcript_cache.clear(); cleared["transcripts"] = "cleared"
    logger.warning("All caches cleared")
    return cleared
