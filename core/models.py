from __future__ import annotations
import operator
from enum import Enum
from typing import Annotated, Optional
from pydantic import BaseModel, Field
from typing_extensions import TypedDict


class TranscriptSource(str, Enum):
    YOUTUBE  = "youtube"
    SARVAM   = "sarvam_stt"
    WHISPER  = "whisper"
    TEXT     = "text_input"
    RSS      = "rss_feed"


class PodcastLanguage(str, Enum):
    EN_IN = "en-IN"
    HI_IN = "hi-IN"
    BN_IN = "bn-IN"
    GU_IN = "gu-IN"
    KN_IN = "kn-IN"
    ML_IN = "ml-IN"
    MR_IN = "mr-IN"
    OD_IN = "od-IN"
    PA_IN = "pa-IN"
    TA_IN = "ta-IN"
    TE_IN = "te-IN"


# ── Transcript segment ────────────────────────────────────────────────
class TranscriptSegment(BaseModel):
    start:    float = 0.0
    end:      float = 0.0
    text:     str   = ""
    speaker:  Optional[str] = None   # Speaker diarization if available


# ── Full transcript ───────────────────────────────────────────────────
class Transcript(BaseModel):
    source:         TranscriptSource
    language:       str              = "en-IN"
    full_text:      str              = ""
    segments:       list[TranscriptSegment] = []
    duration_secs:  float            = 0.0
    word_count:     int              = 0
    speakers:       list[str]        = []
    is_multilingual:bool             = False


# ── Podcast metadata ──────────────────────────────────────────────────
class PodcastMetadata(BaseModel):
    title:          str              = ""
    host:           str              = ""
    guest:          Optional[str]    = None
    episode_number: Optional[str]    = None
    channel:        Optional[str]    = None
    platform:       str              = ""  # youtube | spotify | rss | upload
    url:            Optional[str]    = None
    duration:       Optional[str]    = None
    publish_date:   Optional[str]    = None
    language:       str              = "en-IN"
    domain:         str              = ""  # business | tech | health | politics | culture | general
    podcast_type:   str              = "interview"  # interview | solo | panel | debate


# ── Chapter ───────────────────────────────────────────────────────────
class Chapter(BaseModel):
    number:     int
    title:      str
    start_time: str        = ""  # "00:12:34"
    end_time:   str        = ""
    summary:    str        = ""
    key_points: list[str]  = []


# ── Quote ─────────────────────────────────────────────────────────────
class Quote(BaseModel):
    text:       str
    speaker:    str         = ""
    timestamp:  str         = ""
    context:    str         = ""
    is_shareable: bool      = True
    platform_fit: list[str] = []  # twitter | linkedin | instagram


# ── Insight ───────────────────────────────────────────────────────────
class Insight(BaseModel):
    title:       str
    description: str
    category:    str       = ""   # framework | fact | opinion | prediction | advice
    sources:     list[str] = []   # speaker attributed


# ── Claim (for fact-checking) ─────────────────────────────────────────
class PodcastClaim(BaseModel):
    text:      str
    speaker:   str  = ""
    timestamp: str  = ""
    needs_verification: bool = False


# ── Generated content ─────────────────────────────────────────────────
class GeneratedContent(BaseModel):
    blog_post:         str = ""
    twitter_thread:    list[str] = []   # list of tweets
    linkedin_post:     str = ""
    newsletter_digest: str = ""
    youtube_description: str = ""
    show_notes:        str = ""
    seo_keywords:      list[str] = []
    seo_title:         str = ""
    seo_meta_desc:     str = ""


# ── Agent result ──────────────────────────────────────────────────────
class AgentStatus(str, Enum):
    COMPLETED = "completed"
    FAILED    = "failed"
    SKIPPED   = "skipped"

class AgentResult(BaseModel):
    agent_name: str
    status:     AgentStatus = AgentStatus.COMPLETED
    message:    str         = ""
    score:      float       = 0.0
    details:    dict        = {}


# ── Full API response ─────────────────────────────────────────────────
class PodcastIntelligenceResponse(BaseModel):
    metadata:          PodcastMetadata
    transcript:        Optional[Transcript]     = None
    chapters:          list[Chapter]            = []
    key_insights:      list[Insight]            = []
    highlight_quotes:  list[Quote]              = []
    claims_extracted:  list[PodcastClaim]       = []
    content:           GeneratedContent
    agent_results:     list[AgentResult]        = []
    quality_score:     float                    = 0.0
    provider_used:     str                      = ""
    model_used:        str                      = ""
    transcription_used:str                      = ""
    output_language:   str                      = ""
    cached:            bool                     = False
    summary:           str                      = ""


# ── LangGraph State ───────────────────────────────────────────────────
class GraphState(TypedDict):
    # Input
    youtube_url:    Optional[str]
    audio_path:     Optional[str]
    transcript_text:Optional[str]
    rss_url:        Optional[str]
    requested_outputs: list[str]
    language_override: Optional[str]  # user-requested language override

    # Progress tracking (SSE)
    progress_request_id: Optional[str]  # request_id for SSE progress events

    # Metadata
    metadata: Optional[PodcastMetadata]

    # Transcript
    transcript: Optional[Transcript]

    # Extracted knowledge
    chapters:         list[Chapter]
    key_insights:     list[Insight]
    highlight_quotes: list[Quote]
    claims:           list[PodcastClaim]
    speakers:         list[str]

    # Generated content (accumulated)
    generated_content: Optional[GeneratedContent]

    # SEO
    seo_keywords: list[str]

    # Quality
    quality_score:        float
    validator_iterations: int
    quality_issues:       list[str]

    # Accumulated agent results
    agent_results: Annotated[list[AgentResult], operator.add]

    # Meta
    provider_used:      str
    model_used:         str
    transcription_used: str
    output_language:    str
