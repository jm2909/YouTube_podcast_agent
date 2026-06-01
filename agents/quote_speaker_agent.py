"""QuoteAgent and SpeakerAgent — both handle speaker-aware content."""
from __future__ import annotations
from agents.base_agent import BaseAgent
from core.config import settings
from core.models import AgentResult, PodcastMetadata, Quote, Transcript

# ── Quote Agent ───────────────────────────────────────────────────────
QUOTE_SYSTEM = """You are a quote curator for podcast content. Extract the most shareable,
impactful quotes from the transcript. A good quote:
  - Stands alone without context
  - Is surprising, provocative, or deeply insightful
  - Is concise (under 60 words ideally)
  - Attributes clearly to a speaker

Mark platform fit: twitter (under 280 chars), linkedin (professional), instagram (visual/inspirational)

Respond ONLY with valid JSON (no markdown):
{
  "quotes": [
    {
      "text": "The actual quote text",
      "speaker": "Speaker Name",
      "timestamp": "00:23:45",
      "context": "Brief context for why this is significant",
      "is_shareable": true,
      "platform_fit": ["twitter", "linkedin"]
    }
  ]
}"""

class QuoteAgent(BaseAgent):
    def run(self, state: dict) -> AgentResult:
        transcript: Transcript      = state.get("transcript")
        metadata:   PodcastMetadata = state.get("metadata") or PodcastMetadata()
        if not transcript:
            return self._fail("QuoteAgent", "No transcript available.")
        try:
            user = (f"Podcast: {metadata.title}\nSpeakers: {', '.join(state.get('speakers', []))}\n\n"
                    f"Extract up to {settings.max_quotes_to_extract} highlight quotes from:\n\n{transcript.full_text[:7000]}")
            raw  = self._invoke(QUOTE_SYSTEM, user)
            data = self._json(raw)
            quotes = [Quote(**q) for q in data.get("quotes", [])]
            self.logger.info("QuoteAgent — %d quotes extracted", len(quotes))
            return self._ok("QuoteAgent", f"{len(quotes)} highlight quotes extracted.",
                            details={"quotes": [q.model_dump() for q in quotes]})
        except Exception as exc:
            return self._fail("QuoteAgent", str(exc))


# ── Speaker Agent (diarization) ───────────────────────────────────────
SPEAKER_SYSTEM = """You are a speaker diarization analyst. From the transcript, identify:
- Who the speakers are (host vs guest vs multiple guests)
- Attribute specific statements to the correct speaker
- Identify the speaking time distribution

Respond ONLY with valid JSON (no markdown):
{
  "speakers": ["Host Name", "Guest Name"],
  "host": "Host Name",
  "guests": ["Guest Name"],
  "speaking_distribution": {"Host Name": 35, "Guest Name": 65},
  "host_questions": ["Question 1?", "Question 2?"],
  "guest_key_statements": ["Statement 1", "Statement 2"]
}"""

class SpeakerAgent(BaseAgent):
    def run(self, state: dict) -> AgentResult:
        transcript: Transcript      = state.get("transcript")
        metadata:   PodcastMetadata = state.get("metadata") or PodcastMetadata()
        if not transcript:
            return self._fail("SpeakerAgent", "No transcript available.")
        try:
            user = (f"Known speakers: {metadata.host}, {metadata.guest or 'unknown guest'}\n\n"
                    f"Analyse speaker attribution in:\n\n{transcript.full_text[:5000]}")
            raw  = self._invoke(SPEAKER_SYSTEM, user)
            data = self._json(raw)
            speakers = data.get("speakers", [metadata.host])
            self.logger.info("SpeakerAgent — %d speakers identified: %s", len(speakers), speakers)
            return self._ok("SpeakerAgent", f"Identified {len(speakers)} speakers.",
                            details={
                                "speakers":             speakers,
                                "speaking_distribution":data.get("speaking_distribution", {}),
                                "host_questions":       data.get("host_questions", [])[:5],
                                "guest_key_statements": data.get("guest_key_statements", [])[:5],
                            })
        except Exception as exc:
            return self._fail("SpeakerAgent", str(exc))
