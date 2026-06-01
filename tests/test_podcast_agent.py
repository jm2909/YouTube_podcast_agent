"""Unit tests — all LLM and external calls mocked."""
from __future__ import annotations
import json
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from core.models import Chapter, Insight, PodcastMetadata, Quote, Transcript, TranscriptSource


SAMPLE_TRANSCRIPT = Transcript(
    source=TranscriptSource.YOUTUBE,
    language="en-IN",
    full_text="Host: Welcome to the show. Today we have a special guest. Guest: Thank you for having me. " * 50,
    word_count=400,
    duration_secs=1200,
)

def mock_llm(payload):
    return patch("agents.base_agent.CachedLLM.invoke", return_value=json.dumps(payload))


class TestMetadataAgent:
    def test_extracts_metadata(self):
        from agents.metadata_agent import MetadataAgent
        payload = {"title": "Building India's Future", "host": "Nikhil Kamath",
                   "guest": "Ritesh Agarwal", "podcast_type": "interview",
                   "domain": "business", "language": "en-IN", "speakers": ["Nikhil", "Ritesh"]}
        state = {"transcript": SAMPLE_TRANSCRIPT, "youtube_url": "https://youtube.com/watch?v=abc"}
        with mock_llm(payload):
            result = MetadataAgent().run(state)
        assert result.details["metadata"]["host"] == "Nikhil Kamath"
        assert result.details["metadata"]["podcast_type"] == "interview"

    def test_fails_gracefully_without_transcript(self):
        from agents.metadata_agent import MetadataAgent
        result = MetadataAgent().run({"transcript": None})
        assert result.status.value == "failed"


class TestChapterAgent:
    def test_creates_chapters(self):
        from agents.chapter_agent import ChapterAgent
        payload = {"chapters": [
            {"number": 1, "title": "Introduction", "start_time": "00:00:00",
             "end_time": "00:05:00", "summary": "Guest intro", "key_points": ["point 1"]},
            {"number": 2, "title": "Main Discussion", "start_time": "00:05:00",
             "end_time": "00:25:00", "summary": "Core topic", "key_points": ["point 2"]},
        ]}
        with mock_llm(payload):
            result = ChapterAgent().run({"transcript": SAMPLE_TRANSCRIPT})
        assert len(result.details["chapters"]) == 2


class TestInsightAgent:
    def test_extracts_insights(self):
        from agents.insight_agent import InsightAgent
        payload = {"insights": [
            {"title": "Rule of 1000 customers", "description": "Focus on 1000 true fans first",
             "category": "framework", "sources": ["Guest Name"]},
        ]}
        state = {"transcript": SAMPLE_TRANSCRIPT, "metadata": PodcastMetadata(title="Test", host="Host")}
        with mock_llm(payload):
            result = InsightAgent().run(state)
        assert len(result.details["insights"]) == 1
        assert result.details["insights"][0]["category"] == "framework"


class TestQuoteAgent:
    def test_extracts_quotes(self):
        from agents.quote_speaker_agent import QuoteAgent
        payload = {"quotes": [
            {"text": "The best time to start was yesterday", "speaker": "Guest",
             "timestamp": "00:12:34", "context": "Advice on entrepreneurship",
             "is_shareable": True, "platform_fit": ["twitter", "linkedin"]},
        ]}
        state = {"transcript": SAMPLE_TRANSCRIPT, "metadata": PodcastMetadata(), "speakers": []}
        with mock_llm(payload):
            result = QuoteAgent().run(state)
        assert len(result.details["quotes"]) == 1
        assert "twitter" in result.details["quotes"][0]["platform_fit"]


class TestSEOAgent:
    def test_generates_seo(self):
        from agents.seo_validator_agent import SEOAgent
        payload = {
            "keywords": ["startup india", "nikhil kamath", "entrepreneurship india"],
            "seo_title": "Ritesh Agarwal on Building OYO | Nikhil Kamath",
            "meta_description": "OYO founder Ritesh Agarwal shares the story of building India's largest hotel chain from scratch.",
            "hashtags": ["#StartupIndia", "#OYO", "#NikhilKamath"],
        }
        from core.models import GeneratedContent
        state = {
            "metadata": PodcastMetadata(title="Test", host="Host"),
            "generated_content": GeneratedContent(blog_post="This is the blog post content " * 50),
            "key_insights": [],
        }
        with mock_llm(payload):
            result = SEOAgent().run(state)
        assert len(result.details["keywords"]) == 3
        assert result.details["seo_title"] != ""


class TestTranscriber:
    @pytest.mark.asyncio
    async def test_youtube_transcript(self):
        from utils.transcriber import get_youtube_transcript

        # Mock FetchedTranscriptSnippet dataclass
        from youtube_transcript_api._transcripts import FetchedTranscriptSnippet
        from youtube_transcript_api import FetchedTranscript

        mock_snippets = [
            FetchedTranscriptSnippet(text="Welcome to the show", start=0.0, duration=5.0),
            FetchedTranscriptSnippet(text="Today we discuss startups", start=5.0, duration=4.0),
        ]
        mock_fetched = FetchedTranscript(
            snippets=mock_snippets,
            video_id="dQw4w9WgXcQ",
            language="English",
            language_code="en",
            is_generated=False,
        )

        # Mock YouTubeTranscriptApi instance and its fetch method
        mock_api = MagicMock()
        mock_api.fetch.return_value = mock_fetched

        with patch("youtube_transcript_api.YouTubeTranscriptApi", return_value=mock_api):
            # Also patch cache to avoid disk writes in tests
            with patch("utils.transcriber.get_transcript", return_value=None), \
                 patch("utils.transcriber.set_transcript"):
                t = await get_youtube_transcript("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert t.source == TranscriptSource.YOUTUBE
        assert "Welcome" in t.full_text

    def test_transcript_from_text(self):
        from utils.transcriber import transcript_from_text
        t = transcript_from_text("This is a sample podcast transcript about entrepreneurship in India.")
        assert t.source == TranscriptSource.TEXT
        assert t.word_count > 0


class TestCache:
    def test_roundtrip(self):
        from core.cache import get_request, set_request
        key  = "test podcast cache unique key 987"
        data = {"summary": "Test podcast", "quality_score": 82.0}
        set_request(key, data)
        result = get_request(key)
        assert result is not None

    def test_stats(self):
        from core.cache import cache_stats
        s = cache_stats()
        assert "enabled" in s


class TestAPI:
    def test_health_check(self):
        from fastapi.testclient import TestClient
        from main import app
        resp = TestClient(app).get("/")
        assert resp.status_code == 200
        body = resp.json()
        assert "llm_provider" in body
        assert "transcription" in body

    def test_youtube_bad_url(self):
        from fastapi.testclient import TestClient
        from main import app
        resp = TestClient(app).post("/process_youtube",
                                    json={"url": "https://example.com/not-youtube"})
        assert resp.status_code == 400

    def test_text_too_short(self):
        from fastapi.testclient import TestClient
        from main import app
        resp = TestClient(app).post("/process_text", json={"text": "too short"})
        assert resp.status_code == 422

    def test_cache_stats_endpoint(self):
        from fastapi.testclient import TestClient
        from main import app
        resp = TestClient(app).get("/cache/stats")
        assert resp.status_code == 200
