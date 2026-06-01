"""
Three transcription routes:
  1. YouTube URL  → youtube-transcript-api (free, instant)
  2. Audio file   → Sarvam STT (Indian languages) or Whisper (local)
  3. Text input   → pass through directly
"""
from __future__ import annotations
import io
import math
import os
from pathlib import Path
from typing import Optional
import httpx
from core.cache import get_transcript, set_transcript, transcript_key
from core.config import settings
from core.logging_config import get_logger
from core.models import Transcript, TranscriptSegment, TranscriptSource

logger = get_logger(__name__)


# ════════════════════════════════════════════════════════════════════
#  1. YouTube Transcript (free)
# ════════════════════════════════════════════════════════════════════
async def get_youtube_transcript(url: str) -> Transcript:
    ck = transcript_key(url)
    if cached := get_transcript(ck):
        return Transcript(**cached)

    video_id = _extract_video_id(url)
    if not video_id:
        raise ValueError(f"Could not extract YouTube video ID from: {url}")

    logger.info("Fetching YouTube transcript — video_id=%s", video_id)
    try:
        # youtube-transcript-api v1.x uses instance methods
        from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound

        ytt_api = YouTubeTranscriptApi()
        lang_list = settings.youtube_language_list

        try:
            fetched = ytt_api.fetch(video_id, languages=lang_list)
        except NoTranscriptFound:
            # Fallback: get auto-generated in any language
            transcript_list = ytt_api.list(video_id)
            raw_transcript  = transcript_list.find_generated_transcript(lang_list)
            fetched = raw_transcript.fetch()

        # FetchedTranscript is iterable and yields FetchedTranscriptSnippet dataclass objects
        segments = [
            TranscriptSegment(
                start=snippet.start,
                end=snippet.start + snippet.duration,
                text=snippet.text.strip(),
            )
            for snippet in fetched
        ]
        full_text = " ".join(s.text for s in segments)
        duration  = segments[-1].end if segments else 0.0

        # Detect the language from the fetched transcript metadata
        transcript_language = getattr(fetched, "language_code", "en-IN") or "en-IN"

        transcript = Transcript(
            source=TranscriptSource.YOUTUBE,
            language=transcript_language,
            full_text=full_text,
            segments=segments,
            duration_secs=duration,
            word_count=len(full_text.split()),
        )
        set_transcript(ck, transcript.model_dump())
        logger.info("YouTube transcript — %d segments  %d words  %.0fs  lang=%s",
                    len(segments), transcript.word_count, duration, transcript_language)
        return transcript

    except Exception as exc:
        logger.error("YouTube transcript error: %s", exc)
        raise


def _extract_video_id(url: str) -> Optional[str]:
    import re
    patterns = [
        r"(?:v=|youtu\.be/|/embed/|/shorts/)([A-Za-z0-9_-]{11})",
    ]
    for pat in patterns:
        m = re.search(pat, url)
        if m:
            return m.group(1)
    return None


# ════════════════════════════════════════════════════════════════════
#  2. Sarvam STT (Indian languages)
# ════════════════════════════════════════════════════════════════════
async def transcribe_sarvam(audio_path: str, language: str = "hi-IN") -> Transcript:
    ck = transcript_key(f"sarvam_{audio_path}_{language}")
    if cached := get_transcript(ck):
        return Transcript(**cached)

    logger.info("Sarvam STT — file=%s  lang=%s", audio_path, language)

    chunks = _split_audio(audio_path)
    all_segments: list[TranscriptSegment] = []
    time_offset = 0.0

    async with httpx.AsyncClient(timeout=60.0) as client:
        for i, chunk_path in enumerate(chunks):
            logger.info("Sarvam STT chunk %d/%d", i + 1, len(chunks))
            with open(chunk_path, "rb") as f:
                audio_bytes = f.read()

            resp = await client.post(
                settings.sarvam_stt_url,
                headers={"api-subscription-key": settings.sarvam_api_key or ""},
                files={"file": (Path(chunk_path).name, audio_bytes, "audio/mpeg")},
                data={
                    "model":           settings.sarvam_stt_model,
                    "language_code":   language,
                    "with_timestamps": "true",
                },
            )
            resp.raise_for_status()
            data = resp.json()

            # Parse Sarvam response
            chunk_text = data.get("transcript", "")
            words      = data.get("words", [])
            if words:
                for w in words:
                    all_segments.append(TranscriptSegment(
                        start=time_offset + float(w.get("start", 0)),
                        end  =time_offset + float(w.get("end",   0)),
                        text =w.get("word", ""),
                    ))
            else:
                all_segments.append(TranscriptSegment(
                    start=time_offset,
                    end  =time_offset + settings.sarvam_audio_chunk_seconds,
                    text =chunk_text,
                ))
            time_offset += settings.sarvam_audio_chunk_seconds

    full_text = " ".join(s.text for s in all_segments)
    transcript = Transcript(
        source=TranscriptSource.SARVAM,
        language=language,
        full_text=full_text,
        segments=all_segments,
        duration_secs=time_offset,
        word_count=len(full_text.split()),
    )
    set_transcript(ck, transcript.model_dump())
    logger.info("Sarvam STT done — %d words  %.0fs", transcript.word_count, time_offset)
    return transcript


# ════════════════════════════════════════════════════════════════════
#  3. Whisper (local, free)
# ════════════════════════════════════════════════════════════════════
def transcribe_whisper(audio_path: str) -> Transcript:
    ck = transcript_key(f"whisper_{audio_path}")
    if cached := get_transcript(ck):
        return Transcript(**cached)

    logger.info("Whisper transcribing — model=%s  file=%s",
                settings.whisper_model, audio_path)
    try:
        import whisper
        model  = whisper.load_model(settings.whisper_model)
        lang   = None if settings.whisper_language == "auto" else settings.whisper_language
        result = model.transcribe(audio_path, language=lang, verbose=False)

        segments = [
            TranscriptSegment(
                start=s["start"], end=s["end"], text=s["text"].strip()
            )
            for s in result.get("segments", [])
        ]
        full_text   = result.get("text", "").strip()
        detected    = result.get("language", "en")
        duration    = segments[-1].end if segments else 0.0

        transcript = Transcript(
            source=TranscriptSource.WHISPER,
            language=detected,
            full_text=full_text,
            segments=segments,
            duration_secs=duration,
            word_count=len(full_text.split()),
        )
        set_transcript(ck, transcript.model_dump())
        logger.info("Whisper done — lang=%s  %d words  %.0fs",
                    detected, transcript.word_count, duration)
        return transcript
    except ImportError:
        raise RuntimeError("Whisper not installed. Run: pip install openai-whisper")


# ════════════════════════════════════════════════════════════════════
#  4. Plain text input
# ════════════════════════════════════════════════════════════════════
def transcript_from_text(text: str, language: str = "en-IN") -> Transcript:
    return Transcript(
        source=TranscriptSource.TEXT,
        language=language,
        full_text=text.strip(),
        word_count=len(text.split()),
    )


def detect_language_from_text(text: str, default: str = "en-IN") -> str:
    """Detect language from a text sample. Falls back to default on failure."""
    try:
        from langdetect import detect
        sample = text[:1000].strip()
        if not sample:
            return default
        detected = detect(sample)
        return detected
    except ImportError:
        return default
    except Exception:
        return default


# ════════════════════════════════════════════════════════════════════
#  Language Detection (auto-detect audio language for Sarvam STT)
# ════════════════════════════════════════════════════════════════════
WHISPER_TO_SARVAM: dict[str, str] = {
    "hi":  "hi-IN",
    "en":  "en-IN",
    "bn":  "bn-IN",
    "gu":  "gu-IN",
    "kn":  "kn-IN",
    "ml":  "ml-IN",
    "mr":  "mr-IN",
    "or":  "od-IN",
    "pa":  "pa-IN",
    "raj": "ra-IN",
    "ta":  "ta-IN",
    "te":  "te-IN",
    "ur":  "ur-IN",
}

def detect_audio_language(audio_path: str, sample_secs: int = 15) -> str:
    if not settings.sarvam_auto_detect_language:
        return settings.sarvam_language

    try:
        import whisper
        audio = whisper.load_audio(audio_path)
        sample = audio[:sample_secs * whisper.audio.SAMPLE_RATE]
        mel = whisper.log_mel_spectrogram(sample)

        model = whisper.load_model("tiny")
        _, probs = whisper.detect_language(model, mel)

        detected = max(probs, key=probs.get)
        top_prob = probs[detected]

        if top_prob < 0.60:
            logger.warning("Low confidence language detection (%.2f) — falling back to %s",
                          top_prob, settings.sarvam_language)
            return settings.sarvam_language

        resolved = WHISPER_TO_SARVAM.get(detected)
        if resolved:
            return resolved

        logger.warning("Detected language %s not in Sarvam's supported set; falling back to %s",
                      detected, settings.sarvam_language)
        return settings.sarvam_language

    except Exception as exc:
        logger.exception("Language detection failed: %s; falling back to %s", exc, settings.sarvam_language)
        return settings.sarvam_language


# ── Audio chunker ─────────────────────────────────────────────────────
def _split_audio(audio_path: str, chunk_secs: int | None = None) -> list[str]:
    """Split audio into chunks using pydub. Returns list of chunk file paths."""
    chunk_secs = chunk_secs or settings.sarvam_audio_chunk_seconds
    try:
        from pydub import AudioSegment
        audio  = AudioSegment.from_file(audio_path)
        total  = len(audio)  # milliseconds
        chunks_ms = chunk_secs * 1000
        n_chunks  = math.ceil(total / chunks_ms)

        if n_chunks == 1:
            return [audio_path]

        out_paths = []
        base      = Path(audio_path).stem
        out_dir   = Path(audio_path).parent / f"{base}_chunks"
        out_dir.mkdir(exist_ok=True)

        for i in range(n_chunks):
            start  = i * chunks_ms
            end    = min((i + 1) * chunks_ms, total)
            chunk  = audio[start:end]
            cpath  = str(out_dir / f"{base}_chunk_{i:03d}.mp3")
            chunk.export(cpath, format="mp3")
            out_paths.append(cpath)

        logger.info("Audio split into %d chunks of %ds each", len(out_paths), chunk_secs)
        return out_paths
    except ImportError:
        logger.warning("pydub not available — using whole file as single chunk")
        return [audio_path]
