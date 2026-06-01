"""LangGraph node functions for the Podcast Intelligence pipeline."""
from __future__ import annotations
import asyncio
from core.config import settings
from core.logging_config import get_logger
from core.models import (
    AgentResult, AgentStatus, Chapter, GeneratedContent, GraphState,
    Insight, PodcastMetadata, Quote, Transcript, TranscriptSource,
)
from agents.metadata_agent         import MetadataAgent
from agents.chapter_agent          import ChapterAgent
from agents.insight_agent          import InsightAgent
from agents.quote_speaker_agent    import QuoteAgent, SpeakerAgent
from agents.content_factory        import ContentFactoryAgent
from agents.seo_validator_agent    import SEOAgent, ValidatorAgent

logger = get_logger(__name__)

# ── Progress event helper ─────────────────────────────────────────────
async def _publish_progress(
    request_id: str | None,
    event_type: str,
    node_name: str = "",
    agent_name: str = "",
    status: str = "",
    message: str = "",
    progress_pct: float = 0.0,
) -> None:
    """Publish a progress event if a request_id is active."""
    if not request_id:
        return
    try:
        from core.progress import ProgressEvent, publish_event
        await publish_event(
            request_id,
            ProgressEvent(
                event_type=event_type,
                node_name=node_name,
                agent_name=agent_name,
                status=status,
                message=message,
                progress_pct=progress_pct,
            ),
        )
    except Exception:
        pass  # Silently fail — progress streaming should never break the pipeline


def _get_request_id(state: GraphState) -> str | None:
    """Extract the progress_request_id from state, if present."""
    return state.get("progress_request_id")


# ── Node progress decorator pattern ───────────────────────────────────
# Each node function calls _publish_progress at start and end.
# ── Transcription node ────────────────────────────────────────────────
async def node_transcribe(state: GraphState) -> dict:
    logger.info("NODE: transcribe")
    rid = _get_request_id(state)
    await _publish_progress(rid, "node_start", node_name="transcribe", agent_name="TranscriptionAgent",
                            status="running", message="Fetching/transcribing audio...", progress_pct=5)

    from core.cache import get_transcript, set_transcript, transcript_key

    # 1. Already have text
    if state.get("transcript_text"):
        from utils.transcriber import transcript_from_text
        t = transcript_from_text(state["transcript_text"])
        result = AgentResult(agent_name="TranscriptionAgent", status=AgentStatus.COMPLETED,
                             message=f"Text input — {t.word_count} words.")
        await _publish_progress(rid, "node_end", node_name="transcribe", agent_name="TranscriptionAgent",
                                status="completed", message=f"Using provided text — {t.word_count} words", progress_pct=10)
        return {"transcript": t, "agent_results": [result],
                "transcription_used": "text_input"}

    # 2. YouTube URL
    if state.get("youtube_url"):
        from utils.transcriber import get_youtube_transcript
        try:
            await _publish_progress(rid, "agent_progress", node_name="transcribe", agent_name="TranscriptionAgent",
                                    status="running", message="Fetching YouTube transcript...", progress_pct=7)
            t = await get_youtube_transcript(state["youtube_url"])
            # Detect language from the actual transcript if no override was provided
            language_override = state.get("language_override")
            if language_override:
                t.language = language_override
                logger.info("Using language override: '%s'", language_override)
            else:
                try:
                    from langdetect import detect
                    # Sample first 1000 chars for detection
                    sample_text = t.full_text[:1000]
                    detected = detect(sample_text)
                    logger.info("Language auto-detected from transcript: '%s'", detected)
                    t.language = detected
                except Exception as exc:
                    logger.warning("Language detection failed on transcript text: %s — keeping default", exc)

            result = AgentResult(agent_name="TranscriptionAgent", status=AgentStatus.COMPLETED,
                                 message=f"YouTube — {t.word_count} words  {t.duration_secs:.0f}s  lang={t.language}")
            await _publish_progress(rid, "node_end", node_name="transcribe", agent_name="TranscriptionAgent",
                                    status="completed",
                                    message=f"YouTube transcript — {t.word_count} words, lang={t.language}",
                                    progress_pct=10)
            return {"transcript": t, "agent_results": [result],
                    "transcription_used": "youtube"}
        except Exception as exc:
            logger.error("YouTube transcript failed: %s", exc)
            await _publish_progress(rid, "agent_progress", node_name="transcribe", agent_name="TranscriptionAgent",
                                    status="failed", message=f"YouTube transcript error: {exc}", progress_pct=10)

    # 3. Audio file
    if state.get("audio_path"):
        prov = settings.transcription_provider
        await _publish_progress(rid, "agent_progress", node_name="transcribe", agent_name="TranscriptionAgent",
                                status="running", message=f"Transcribing with {prov}...", progress_pct=7)
        if prov == "sarvam":
            from utils.transcriber import transcribe_sarvam, detect_audio_language
            resolved_lang = detect_audio_language(state["audio_path"])
            logger.info("Auto-detected language: %s for file: %s", resolved_lang, state["audio_path"])
            t = await transcribe_sarvam(state["audio_path"], resolved_lang)
            used = "sarvam_stt"
        else:
            from utils.transcriber import transcribe_whisper
            t = transcribe_whisper(state["audio_path"])
            used = "whisper"
        result = AgentResult(agent_name="TranscriptionAgent", status=AgentStatus.COMPLETED,
                             message=f"{used} — {t.word_count} words")
        await _publish_progress(rid, "node_end", node_name="transcribe", agent_name="TranscriptionAgent",
                                status="completed",
                                message=f"{used} transcription — {t.word_count} words", progress_pct=10)
        return {"transcript": t, "agent_results": [result], "transcription_used": used}

    # 4. Nothing — fail
    result = AgentResult(agent_name="TranscriptionAgent", status=AgentStatus.FAILED,
                         message="No input source provided.")
    await _publish_progress(rid, "node_end", node_name="transcribe", agent_name="TranscriptionAgent",
                            status="failed", message="No input source provided", progress_pct=10)
    return {"agent_results": [result], "transcription_used": "none"}


# ── Metadata node ─────────────────────────────────────────────────────
async def node_metadata(state: GraphState) -> dict:
    logger.info("NODE: metadata")
    rid = _get_request_id(state)
    await _publish_progress(rid, "node_start", node_name="extract_metadata", agent_name="MetadataAgent",
                            status="running", message="Extracting podcast metadata...", progress_pct=12)

    result   = MetadataAgent().run(state)
    if result.status == AgentStatus.FAILED:
        logger.error("MetadataAgent failed: %s; using default metadata", result.message)
        metadata = PodcastMetadata()
        speakers = state.get("speakers", [])
        await _publish_progress(rid, "node_end", node_name="extract_metadata", agent_name="MetadataAgent",
                                status="completed", message="Metadata extraction completed (fallback defaults)",
                                progress_pct=15)
    else:
        raw = result.details.get("metadata") or {}
        # Filter out any None values so Pydantic defaults are used instead
        metadata = PodcastMetadata(**{k: v for k, v in raw.items() if v is not None})
        speakers = result.details.get("speakers", [])
        title = metadata.title or "unknown"
        host = metadata.host or "unknown"
        await _publish_progress(rid, "node_end", node_name="extract_metadata", agent_name="MetadataAgent",
                                status="completed",
                                message=f"Title: '{title}' | Host: {host} | Domain: {metadata.domain}",
                                progress_pct=15)
    return {"metadata": metadata, "speakers": speakers, "agent_results": [result]}


# ── Chapter node ──────────────────────────────────────────────────────
async def node_chapters(state: GraphState) -> dict:
    logger.info("NODE: chapters")
    rid = _get_request_id(state)
    await _publish_progress(rid, "node_start", node_name="extract_chapters", agent_name="ChapterAgent",
                            status="running", message="Extracting chapters...", progress_pct=20)

    result   = ChapterAgent().run(state)
    chapters = [Chapter(**c) for c in result.details.get("chapters", [])]
    await _publish_progress(rid, "node_end", node_name="extract_chapters", agent_name="ChapterAgent",
                            status="completed",
                            message=f"Extracted {len(chapters)} chapters", progress_pct=30)
    return {"chapters": chapters, "agent_results": [result]}


# ── Insight node ──────────────────────────────────────────────────────
async def node_insights(state: GraphState) -> dict:
    logger.info("NODE: insights")
    rid = _get_request_id(state)
    await _publish_progress(rid, "node_start", node_name="extract_insights", agent_name="InsightAgent",
                            status="running", message="Extracting key insights...", progress_pct=20)

    result   = InsightAgent().run(state)
    insights = [Insight(**i) for i in result.details.get("insights", [])]
    await _publish_progress(rid, "node_end", node_name="extract_insights", agent_name="InsightAgent",
                            status="completed",
                            message=f"Extracted {len(insights)} key insights", progress_pct=30)
    return {"key_insights": insights, "agent_results": [result]}


# ── Quote node ────────────────────────────────────────────────────────
async def node_quotes(state: GraphState) -> dict:
    logger.info("NODE: quotes")
    rid = _get_request_id(state)
    await _publish_progress(rid, "node_start", node_name="extract_quotes", agent_name="QuoteAgent",
                            status="running", message="Extracting highlight quotes...", progress_pct=20)

    result = QuoteAgent().run(state)
    quotes = [Quote(**q) for q in result.details.get("quotes", [])]
    await _publish_progress(rid, "node_end", node_name="extract_quotes", agent_name="QuoteAgent",
                            status="completed",
                            message=f"Extracted {len(quotes)} highlight quotes", progress_pct=30)
    return {"highlight_quotes": quotes, "agent_results": [result]}


# ── Speaker node ──────────────────────────────────────────────────────
async def node_speakers(state: GraphState) -> dict:
    logger.info("NODE: speakers")
    rid = _get_request_id(state)
    await _publish_progress(rid, "node_start", node_name="extract_speakers", agent_name="SpeakerAgent",
                            status="running", message="Identifying speakers...", progress_pct=20)

    result   = SpeakerAgent().run(state)
    speakers = result.details.get("speakers", state.get("speakers", []))
    await _publish_progress(rid, "node_end", node_name="extract_speakers", agent_name="SpeakerAgent",
                            status="completed",
                            message=f"Identified {len(speakers)} speaker(s)", progress_pct=30)
    return {"speakers": speakers, "agent_results": [result]}


# ── Content factory node ──────────────────────────────────────────────
async def node_content_factory(state: GraphState) -> dict:
    logger.info("NODE: content_factory")
    rid = _get_request_id(state)
    iteration = state.get("validator_iterations", 0)
    iter_str = f" (re-gen #{iteration})" if iteration > 0 else ""
    await _publish_progress(rid, "node_start", node_name="content_factory", agent_name="ContentFactoryAgent",
                            status="running",
                            message=f"Generating content{iter_str} — blog, Twitter, LinkedIn, newsletter...",
                            progress_pct=40)

    result  = ContentFactoryAgent().run(state)
    content = GeneratedContent(**result.details.get("content", {}))

    # Count what was generated
    generated = []
    if content.blog_post: generated.append("blog")
    if content.twitter_thread: generated.append("twitter")
    if content.linkedin_post: generated.append("linkedin")
    if content.newsletter_digest: generated.append("newsletter")
    if content.youtube_description: generated.append("yt_desc")
    if content.show_notes: generated.append("show_notes")

    await _publish_progress(rid, "node_end", node_name="content_factory", agent_name="ContentFactoryAgent",
                            status="completed",
                            message=f"Generated: {', '.join(generated)}", progress_pct=65)
    return {"generated_content": content, "agent_results": [result]}


# ── SEO node ──────────────────────────────────────────────────────────
async def node_seo(state: GraphState) -> dict:
    logger.info("NODE: seo")
    rid = _get_request_id(state)
    await _publish_progress(rid, "node_start", node_name="seo", agent_name="SEOAgent",
                            status="running", message="Running SEO optimisation...", progress_pct=70)

    result = SEOAgent().run(state)
    d      = result.details
    # Inject SEO into generated content
    content: GeneratedContent = state.get("generated_content") or GeneratedContent()
    content.seo_keywords  = d.get("keywords", [])
    content.seo_title     = d.get("seo_title", "")
    content.seo_meta_desc = d.get("meta_description", "")

    kw_count = len(d.get("keywords", []))
    await _publish_progress(rid, "node_end", node_name="seo", agent_name="SEOAgent",
                            status="completed",
                            message=f"SEO done — {kw_count} keywords, title + meta description ready",
                            progress_pct=80)
    return {"seo_keywords": d.get("keywords", []),
            "generated_content": content, "agent_results": [result]}


# ── Validator node ────────────────────────────────────────────────────
async def node_validator(state: GraphState) -> dict:
    logger.info("NODE: validator")
    rid = _get_request_id(state)
    iteration = state.get("validator_iterations", 0) + 1
    await _publish_progress(rid, "node_start", node_name="validator", agent_name="ValidatorAgent",
                            status="running",
                            message=f"Validating quality (iteration #{iteration})...",
                            progress_pct=85)

    result    = ValidatorAgent().run({**state, "validator_iterations": iteration - 1})
    score = result.score
    passed = score >= 75.0 or iteration >= 2

    if passed:
        await _publish_progress(rid, "node_end", node_name="validator", agent_name="ValidatorAgent",
                                status="completed",
                                message=f"Quality score: {score:.1f}/100 ✅ Passed",
                                progress_pct=95)
    else:
        await _publish_progress(rid, "node_end", node_name="validator", agent_name="ValidatorAgent",
                                status="running",
                                message=f"Quality score: {score:.1f}/100 ❌ Below 75 — regenerating...",
                                progress_pct=40)  # Go back to content_factory

    return {
        "quality_score":        score,
        "validator_iterations": iteration,
        "quality_issues":       result.details.get("issues", []),
        "agent_results":        [result],
    }
