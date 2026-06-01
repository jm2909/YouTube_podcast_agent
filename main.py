"""
Podcast Intelligence Agent — FastAPI entry point.

Endpoints
─────────
POST /process_youtube  — YouTube URL → full intelligence report
POST /process_audio    — Upload audio file → full intelligence report
POST /process_text     — Paste transcript text → full intelligence report
GET  /progress/{id}    — SSE stream: live node/agent progress (for UI)
GET  /                 — Health check + active config
GET  /graph/visualise  — LangGraph Mermaid diagram
GET  /cache/stats      — Cache usage
DELETE /cache/clear    — Clear all caches

Progress Streaming (SSE)
────────────────────────
1. Open GET /progress/<your_request_id> — keeps the connection open
2. POST to /process_youtube (or audio/text) with form field `request_id=<same_id>`
3. Events stream as JSON: node_start, node_end, agent_progress, pipeline_done, error
4. UI updates in real-time: "Transcribing... ✅ | Extracting metadata... ⏳ | ..."
"""
from __future__ import annotations
import os
import tempfile
import time
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.cache import cache_stats, clear_cache, get_request, set_request
from core.config import settings
from core.logging_config import get_logger, setup_logging
from core.models import PodcastIntelligenceResponse
from core.progress import (
    ProgressEvent,
    cleanup_queue,
    consume_events,
    create_progress_queue,
    publish_event,
)
from graphs.pipeline import run_pipeline

# ── Logging setup ─────────────────────────────────────────────────────
setup_logging(
    log_level=settings.log_level, log_dir=settings.log_dir,
    log_file=settings.log_file, rotation=settings.log_rotation,
    max_bytes=settings.log_max_bytes, backup_count=settings.log_backup_count,
)
logger = get_logger(__name__)

app = FastAPI(
    title="Podcast Intelligence Agent",
    description=(
        "Agentic podcast processing pipeline. Input: YouTube URL, audio file, or transcript text. "
        "Output: blog post, Twitter thread, LinkedIn post, newsletter, YouTube description, show notes, SEO data. "
        "Built with LangGraph + LangSmith. Default LLM: Sarvam AI (Indian language specialist). "
        "Transcription: YouTube (free) · Sarvam STT (Indian languages) · Whisper (local)."
    ),
    version="1.0.0",
)

# Serve the HTML graph
app.mount("/html", StaticFiles(directory="html"), name="html")


# ── Lifecycle ─────────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    logger.info("Podcast Intelligence Agent starting — provider=%s  model=%s  transcription=%s  output_lang=%s",
                settings.llm_provider, settings.active_model,
                settings.transcription_provider, settings.output_language)


# ── Health ────────────────────────────────────────────────────────────
@app.get("/", tags=["Info"])
async def root():
    return {
        "status":              "ok",
        "llm_provider":        settings.llm_provider,
        "model":               settings.active_model,
        "transcription":       settings.transcription_provider,
        "output_language":     settings.output_language,
        "cache_enabled":       settings.cache_enabled,
        "langsmith_project":   settings.langchain_project,
        "html_graph":          "Open html/graph.html in browser for visual orchestration diagram",
        "generate": {
            "blog":          settings.generate_blog,
            "twitter":       settings.generate_twitter,
            "linkedin":      settings.generate_linkedin,
            "newsletter":    settings.generate_newsletter,
            "youtube_desc":  settings.generate_youtube_desc,
            "show_notes":    settings.generate_show_notes,
        },
    }


# ── Graph visualisation ───────────────────────────────────────────────
@app.get("/graph/visualise", tags=["Info"])
async def graph_mermaid():
    """Returns Mermaid source. Paste at https://mermaid.live"""
    from graphs.pipeline import _compiled
    try:
        return JSONResponse({"mermaid": _compiled.get_graph().draw_mermaid()})
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


@app.get("/graph", tags=["Info"])
async def graph_html():
    """Serve the interactive HTML graph."""
    return FileResponse("html/graph.html")


# ── Cache ─────────────────────────────────────────────────────────────
@app.get("/cache/stats", tags=["Cache"])
async def cache_info():
    return cache_stats()


@app.delete("/cache/clear", tags=["Cache"])
async def cache_clear():
    result = clear_cache()
    logger.warning("Cache cleared via API")
    return result


# ═══════════════════════════════════════════════════════════════════
#  SSE — Real-time pipeline progress stream
# ═══════════════════════════════════════════════════════════════════
@app.get(
    "/progress/{request_id}",
    tags=["Progress"],
    summary="SSE stream of pipeline progress (nodes/agents running)",
)
async def stream_progress(request_id: str):
    """
    Server-Sent Events endpoint. Subscribe to this *before* (or concurrently with)
    calling `/process_youtube`, `/process_audio`, or `/process_text`.

    The `request_id` must match the `request_id` sent with the process call.

    Events are JSON objects:
        { "event_type": "node_start"|"node_end"|"pipeline_done"|"error"|"heartbeat",
          "node_name": "...",
          "agent_name": "...",
          "status": "running"|"completed"|"failed",
          "message": "...",
          "progress_pct": 0-100,
          "timestamp": "..." }

    Subscribe to this endpoint first, then submit your process request with the
    same `request_id` — events will stream automatically.
    """
    async def event_generator():
        async for event_data in consume_events(request_id):
            yield f"data: {json.dumps(event_data)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":     "no-cache",
            "Connection":        "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ═══════════════════════════════════════════════════════════════════
#  Endpoint 1: YouTube URL
# ═══════════════════════════════════════════════════════════════════
@app.post(
    "/process_youtube",
    response_model=PodcastIntelligenceResponse,
    tags=["Podcast Processing"],
    summary="Process a YouTube podcast episode",
)
async def process_youtube(
    url: str = Form(..., description="YouTube video or podcast URL"),
    language: str = Form(default="", description="Optional language override e.g. hi, ta, en. Auto-detected if not set."),
    request_id: str = Form(default="", description="Optional request ID for SSE progress tracking. Subscribe to GET /progress/{request_id} before calling this."),
) -> PodcastIntelligenceResponse:
    """
    Submit a YouTube URL. The agent will:
    1. Fetch the transcript for free via youtube-transcript-api
    2. Detect language from the actual transcript text (not from the URL)
    3. Extract metadata, chapters, insights, quotes, speaker attribution
    4. Generate blog, Twitter thread, LinkedIn, newsletter, YouTube description, show notes
    5. Run SEO optimisation
    6. Validate and optionally regenerate if quality score < 75

    **Supports:** Nikhil Kamath, BeerBiceps, TRS, Raj Shamani, Lex Fridman, Huberman Lab, and any YouTube podcast.

    **Caching:** Same URL processed twice returns from cache instantly.
    **Language:** Auto-detected from transcript after extraction. Set `language` to override.
    """
    url = url.strip()
    if not ("youtube.com" in url or "youtu.be" in url):
        raise HTTPException(status_code=400, detail="URL must be a YouTube link.")

    # Only set language override if user explicitly provided one.
    # Don't try to detect language from a URL — it doesn't contain text.
    # Language detection from the actual transcript happens inside the pipeline.
    language_override = language.strip() if language else None
    if language_override:
        os.environ["OUTPUT_LANGUAGE"] = language_override
        logger.info("Language override set via request: '%s'", language_override)
    else:
        logger.info("No language override — will detect from transcript after extraction")

    rid = request_id.strip() if request_id else None
    return await _run(
        cache_key=url,
        youtube_url=url,
        language=language_override,
        request_id=rid,
    )


# ═══════════════════════════════════════════════════════════════════
#  Endpoint 2: Audio file upload
# ═══════════════════════════════════════════════════════════════════
@app.post(
    "/process_audio",
    response_model=PodcastIntelligenceResponse,
    tags=["Podcast Processing"],
    summary="Upload an audio file (MP3, MP4, WAV) for processing",
)
async def process_audio(
    file: UploadFile = File(..., description="Audio file — MP3, MP4, M4A, WAV"),
    output_language: str = Form(default="", description="Override language e.g. ta-IN"),
    transcription_provider: str = Form(default="", description="Override provider: sarvam | whisper"),
    request_id: str = Form(default="", description="Optional request ID for SSE progress tracking. Subscribe to GET /progress/{request_id} before calling this."),
) -> PodcastIntelligenceResponse:
    """
    Upload an audio file. The agent will:
    1. Transcribe using Sarvam STT (Indian languages) or Whisper (local)
    2. Run the full intelligence pipeline

    **File size:** Large files are chunked automatically.
    **Languages:** Sarvam handles Hindi, Tamil, Marathi, Bengali, Telugu, Kannada, Malayalam best.
    **Caching:** Transcript cached for 7 days by filename hash.
    """
    language_override = output_language.strip() if output_language else None
    if language_override:
        os.environ["OUTPUT_LANGUAGE"] = language_override

    allowed = {".mp3", ".mp4", ".m4a", ".wav", ".ogg", ".flac", ".webm"}
    ext     = os.path.splitext(file.filename or "audio.mp3")[-1].lower()
    if ext not in allowed:
        raise HTTPException(status_code=400,
                            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(allowed)}")

    # Save to temp file
    raw = await file.read()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(raw)
        tmp_path = tmp.name

    logger.info("Audio upload — name=%s  size=%.1fMB", file.filename, len(raw) / 1e6)

    rid = request_id.strip() if request_id else None
    try:
        return await _run(
            cache_key=f"audio_{file.filename}_{len(raw)}",
            audio_path=tmp_path,
            language=language_override,
            request_id=rid,
        )
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


# ═══════════════════════════════════════════════════════════════════
#  Endpoint 3: Transcript text
# ═══════════════════════════════════════════════════════════════════
@app.post(
    "/process_text",
    response_model=PodcastIntelligenceResponse,
    tags=["Podcast Processing"],
    summary="Paste a podcast transcript for processing",
)
async def process_text(
    text: str = Form(..., min_length=100, description="Full podcast transcript text"),
    language: str = Form(default="", description="Optional language override e.g. hi, ta, en. Auto-detected if not set."),
    request_id: str = Form(default="", description="Optional request ID for SSE progress tracking. Subscribe to GET /progress/{request_id} before calling this."),
) -> PodcastIntelligenceResponse:
    """
    Paste a podcast transcript directly. Skips transcription entirely.
    Useful if you already have a transcript from any source.

    **Minimum:** 100 characters.
    **Language:** Auto-detected from the text via langdetect. Set `language` to override.
    """
    from utils.transcriber import detect_language_from_text
    language_override = language.strip() if language else None
    if language_override:
        os.environ["OUTPUT_LANGUAGE"] = language_override
        logger.info("Language override set via request: '%s'", language_override)
    else:
        # Auto-detect from the provided text
        detected_lang = detect_language_from_text(text, default=settings.output_language)
        os.environ["OUTPUT_LANGUAGE"] = detected_lang
        logger.info("Language auto-detected from transcript text: '%s'", detected_lang)
        language_override = detected_lang

    rid = request_id.strip() if request_id else None
    return await _run(
        cache_key=text[:200],
        transcript_text=text,
        language=language_override,
        request_id=rid,
    )


# ── Shared runner ─────────────────────────────────────────────────────
async def _run(
    cache_key: str,
    youtube_url:     str | None = None,
    audio_path:      str | None = None,
    transcript_text: str | None = None,
    language:        str | None = None,
    request_id:      str | None = None,
) -> PodcastIntelligenceResponse:
    # Create progress tracking queue if request_id was provided
    progress_request_id = None
    if request_id:
        progress_request_id = await create_progress_queue(request_id)
        await publish_event(
            progress_request_id,
            ProgressEvent(event_type="pipeline_start", node_name="pipeline",
                          agent_name="PipelineOrchestrator", status="running",
                          message="Pipeline starting...", progress_pct=0),
        )

    # Check request cache
    cached = get_request(cache_key)
    if cached:
        logger.info("Returning cached result — key='%s'", cache_key[:50])
        resp = PodcastIntelligenceResponse(**cached)
        resp.cached = True
        if progress_request_id:
            await publish_event(
                progress_request_id,
                ProgressEvent(event_type="pipeline_done", node_name="pipeline",
                              agent_name="PipelineOrchestrator", status="completed",
                              message="Returned from cache", progress_pct=100),
            )
            await cleanup_queue(progress_request_id)
        return resp

    t0 = time.perf_counter()
    try:
        result = await run_pipeline(
            youtube_url=youtube_url,
            audio_path=audio_path,
            transcript_text=transcript_text,
            language=language,
            request_id=progress_request_id,  # Pass to pipeline for node-level events
        )
    except Exception as exc:
        logger.exception("Pipeline error: %s", exc)
        if progress_request_id:
            await publish_event(
                progress_request_id,
                ProgressEvent(event_type="error", node_name="pipeline",
                              agent_name="PipelineOrchestrator", status="failed",
                              message=f"Pipeline error: {exc}", progress_pct=0),
            )
            await cleanup_queue(progress_request_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline error: {exc}",
        )

    elapsed = time.perf_counter() - t0
    logger.info("Pipeline done — quality=%.1f  time=%.1fs  provider=%s",
                result.quality_score, elapsed, result.provider_used)

    if progress_request_id:
        await publish_event(
            progress_request_id,
            ProgressEvent(event_type="pipeline_done", node_name="pipeline",
                          agent_name="PipelineOrchestrator", status="completed",
                          message=f"Pipeline completed — quality={result.quality_score:.1f}/100  time={elapsed:.1f}s",
                          progress_pct=100),
        )
        await cleanup_queue(progress_request_id)

    set_request(cache_key, result.model_dump())
    return result

