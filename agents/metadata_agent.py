from agents.base_agent import BaseAgent
from core.models import AgentResult, PodcastMetadata, Transcript

SYSTEM = """You are a podcast metadata extraction expert. From the transcript text, extract:
- podcast title, host name, guest name(s)
- episode number if mentioned
- podcast type: interview | solo | panel | debate
- domain: business | tech | health | politics | culture | entertainment | spirituality | general
- main language spoken
- approximate duration hints

Respond ONLY with valid JSON (no markdown):
{
  "title": "Episode title if discernible",
  "host": "Host name",
  "guest": "Guest name or null",
  "episode_number": "EP123 or null",
  "podcast_type": "interview",
  "domain": "business",
  "language": "hi-IN",
  "speakers": ["Host Name", "Guest Name"]
}"""

class MetadataAgent(BaseAgent):
    def run(self, state: dict) -> AgentResult:
        transcript: Transcript = state.get("transcript")
        if not transcript:
            return self._fail("MetadataAgent", "No transcript available.")
        sample = transcript.full_text[:3000]
        try:
            raw  = self._invoke(SYSTEM, f"Transcript sample:\n\n{sample}")
            data = self._json(raw)
            meta = PodcastMetadata(
                title       =data.get("title") or "Untitled Episode",
                host        =data.get("host") or "Unknown",
                guest       =data.get("guest"),
                episode_number=data.get("episode_number"),
                podcast_type=data.get("podcast_type", "interview"),
                domain      =data.get("domain", "general"),
                language    =data.get("language", transcript.language) or transcript.language,
                platform    =_guess_platform(state),
                url         =state.get("youtube_url") or state.get("rss_url"),
            )
            speakers = data.get("speakers", [])
            self.logger.info("MetadataAgent — title='%s'  type=%s  domain=%s",
                             meta.title[:50], meta.podcast_type, meta.domain)
            return self._ok("MetadataAgent", f"Extracted metadata for '{meta.title}'",
                            details={"metadata": meta.model_dump(), "speakers": speakers})
        except Exception as exc:
            return self._fail("MetadataAgent", str(exc))

def _guess_platform(state: dict) -> str:
    if state.get("youtube_url"): return "youtube"
    if state.get("rss_url"):     return "rss"
    if state.get("audio_path"):  return "upload"
    return "text"
