"""
Podcast Intelligence LangGraph Pipeline.

Graph topology
──────────────
  START
    │
    ▼
  transcribe          ← YouTube free / Sarvam STT / Whisper / text
    │
    ▼
  metadata            ← title, host, guest, domain, type
    │
    ├── chapters  ─────────────────────────────────┐
    ├── insights  ─────────────────────────────────┤  (parallel fan-out)
    ├── quotes    ─────────────────────────────────┤
    └── speakers  ─────────────────────────────────┘
                          │
                          ▼ (fan-in)
                   content_factory      ← blog, thread, LinkedIn, newsletter, YT desc, show notes
                          │
                          ▼
                        seo              ← keywords, title, meta description
                          │
                          ▼
                      validator  ◄──────────────────────────────────┐
                          │                                          │
                    score ≥ 75                                score < 75
                    OR iter ≥ 2                          → content_factory (re-gen)
                          │
                         END

LangSmith traces every node + every LLM call automatically.
"""
from __future__ import annotations
from langgraph.graph import END, START, StateGraph
from core.config import settings
from core.logging_config import get_logger
from core.models import (
    GeneratedContent, GraphState, PodcastIntelligenceResponse,
    PodcastMetadata, Transcript,
)
from graphs.nodes import (
    node_chapters, node_content_factory, node_insights,
    node_metadata, node_quotes, node_seo, node_speakers,
    node_transcribe, node_validator,
)

logger = get_logger(__name__)


def _route_validator(state: GraphState) -> str:
    score = state.get("quality_score", 0.0)
    iters = state.get("validator_iterations", 1)
    if score >= 75.0 or iters >= 2:
        logger.info("Validator PASS — score=%.1f  iter=%d", score, iters)
        return END
    logger.info("Validator FAIL — re-generating content. score=%.1f", score)
    return "content_factory"


def build_graph() -> StateGraph:
    g = StateGraph(GraphState)

    # All node functions are async so they can publish progress events
    g.add_node("transcribe",       node_transcribe)
    g.add_node("extract_metadata",  node_metadata)
    g.add_node("extract_chapters",  node_chapters)
    g.add_node("extract_insights",  node_insights)
    g.add_node("extract_quotes",    node_quotes)
    g.add_node("extract_speakers",  node_speakers)
    g.add_node("content_factory",   node_content_factory)
    g.add_node("seo",              node_seo)
    g.add_node("validator",        node_validator)

    # Linear start
    g.add_edge(START,        "transcribe")
    g.add_edge("transcribe", "extract_metadata")

    # Parallel fan-out from metadata
    for node in ("extract_chapters", "extract_insights", "extract_quotes", "extract_speakers"):
        g.add_edge("extract_metadata", node)

    # Fan-in to content_factory
    for node in ("extract_chapters", "extract_insights", "extract_quotes", "extract_speakers"):
        g.add_edge(node, "content_factory")

    g.add_edge("content_factory", "seo")
    g.add_edge("seo",             "validator")
    g.add_conditional_edges("validator", _route_validator)

    return g


_compiled = build_graph().compile()


async def run_pipeline(
    youtube_url:     str | None = None,
    audio_path:      str | None = None,
    transcript_text: str | None = None,
    rss_url:         str | None = None,
    requested_outputs: list[str] | None = None,
    language:        str | None = None,
    request_id:      str | None = None,  # For SSE progress streaming
) -> PodcastIntelligenceResponse:

    logger.info("Pipeline START — youtube=%s  audio=%s  text=%s  lang=%s",
                bool(youtube_url), bool(audio_path), bool(transcript_text), language or "auto-detect")

    initial: GraphState = {
        "youtube_url":       youtube_url,
        "audio_path":        audio_path,
        "transcript_text":   transcript_text,
        "rss_url":           rss_url,
        "requested_outputs": requested_outputs or [],
        "language_override": language,  # user-requested language override
        "metadata":          None,
        "transcript":        None,
        "chapters":          [],
        "key_insights":      [],
        "highlight_quotes":  [],
        "claims":            [],
        "speakers":          [],
        "generated_content": None,
        "seo_keywords":      [],
        "quality_score":     0.0,
        "validator_iterations": 0,
        "quality_issues":    [],
        "agent_results":     [],
        "provider_used":     settings.llm_provider,
        "model_used":        settings.active_model,
        "transcription_used":settings.transcription_provider,
        "output_language":   language if language else settings.output_language,
        "progress_request_id": request_id,  # Pass into state for nodes to publish events
    }

    ls_config = {
        "run_name": f"podcast-intel | {settings.llm_provider} | {youtube_url or 'upload'}",
        "tags":     ["podcast-intelligence", settings.llm_provider],
        "metadata": {"youtube_url": youtube_url, "provider": settings.llm_provider,
                     "output_language": settings.output_language},
    }

    final: GraphState = await _compiled.ainvoke(initial, config=ls_config)

    metadata = final.get("metadata") or PodcastMetadata()
    content  = final.get("generated_content") or GeneratedContent()
    # Inject SEO into content if separate
    if final.get("seo_keywords"):
        content.seo_keywords = final["seo_keywords"]

    # Summary
    agents_run = list({r.agent_name for r in final.get("agent_results", [])})
    summary = (
        f"Processed '{metadata.title}' by {metadata.host}. "
        f"Provider: {settings.llm_provider}/{settings.active_model}. "
        f"Transcription: {final.get('transcription_used','unknown')}. "
        f"Chapters: {len(final.get('chapters', []))}. "
        f"Insights: {len(final.get('key_insights', []))}. "
        f"Quotes: {len(final.get('highlight_quotes', []))}. "
        f"Quality score: {final.get('quality_score', 0):.1f}/100."
    )

    logger.info("Pipeline END — %s", summary)

    return PodcastIntelligenceResponse(
        metadata=metadata,
        transcript=final.get("transcript"),
        chapters=final.get("chapters", []),
        key_insights=final.get("key_insights", []),
        highlight_quotes=final.get("highlight_quotes", []),
        claims=final.get("claims", []),
        content=content,
        agent_results=final.get("agent_results", []),
        quality_score=final.get("quality_score", 0.0),
        provider_used=settings.llm_provider,
        model_used=settings.active_model,
        transcription_used=final.get("transcription_used", ""),
        output_language=settings.output_language,
        summary=summary,
    )
