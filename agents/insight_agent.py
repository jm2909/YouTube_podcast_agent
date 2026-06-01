from agents.base_agent import BaseAgent
from core.config import settings
from core.models import AgentResult, Insight, PodcastMetadata, Transcript

SYSTEM = """You are an insight extraction expert for podcasts. Extract the most valuable,
distinct, and actionable insights from this podcast transcript.

Insight categories:
  framework   — mental model or structured way of thinking
  fact        — surprising or counter-intuitive factual claim
  opinion     — strong opinion from an expert/guest
  prediction  — forward-looking claim about the future
  advice      — practical, actionable advice
  story       — powerful anecdote that illustrates a point

Only extract insights that are genuinely valuable — not generic or obvious.

Respond ONLY with valid JSON (no markdown):
{
  "insights": [
    {
      "title": "Short snappy title",
      "description": "2-3 sentence explanation of the insight",
      "category": "framework",
      "sources": ["Guest Name"]
    }
  ]
}"""

class InsightAgent(BaseAgent):
    def run(self, state: dict) -> AgentResult:
        transcript: Transcript      = state.get("transcript")
        metadata:   PodcastMetadata = state.get("metadata") or PodcastMetadata()
        if not transcript:
            return self._fail("InsightAgent", "No transcript available.")
        try:
            context = f"Podcast: {metadata.title}\nGuest: {metadata.guest or 'N/A'}\nDomain: {metadata.domain}"
            user    = f"{context}\n\nExtract up to {settings.max_insights} key insights from:\n\n{transcript.full_text[:7000]}"
            raw     = self._invoke(SYSTEM, user)
            data    = self._json(raw)
            insights = [Insight(**i) for i in data.get("insights", [])]
            self.logger.info("InsightAgent — %d insights extracted", len(insights))
            return self._ok("InsightAgent", f"{len(insights)} insights extracted.",
                            details={"insights": [i.model_dump() for i in insights]})
        except Exception as exc:
            return self._fail("InsightAgent", str(exc))
