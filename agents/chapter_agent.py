from agents.base_agent import BaseAgent
from core.config import settings
from core.models import AgentResult, Chapter, Transcript

SYSTEM = """You are a podcast chapter creator. Divide the transcript into logical chapters/segments.
Each chapter should represent a distinct topic or conversation segment.
If timestamps are in the transcript, use them. Otherwise estimate.

Respond ONLY with valid JSON (no markdown):
{
  "chapters": [
    {
      "number": 1,
      "title": "Introduction and Guest Background",
      "start_time": "00:00:00",
      "end_time": "00:08:30",
      "summary": "Host introduces the guest and they discuss their journey...",
      "key_points": ["point 1", "point 2"]
    }
  ]
}"""

class ChapterAgent(BaseAgent):
    def run(self, state: dict) -> AgentResult:
        transcript: Transcript = state.get("transcript")
        if not transcript:
            return self._fail("ChapterAgent", "No transcript available.")
        try:
            # Use segments with timestamps if available
            if transcript.segments and transcript.segments[0].start > 0:
                text_with_ts = "\n".join(
                    f"[{_fmt_time(s.start)}] {s.text}"
                    for s in transcript.segments[::5]   # sample every 5th segment
                )
            else:
                text_with_ts = transcript.full_text

            raw  = self._invoke(SYSTEM,
                                f"Create chapters (max {settings.max_chapters}) for this transcript:\n\n{text_with_ts[:6000]}")
            data = self._json(raw)
            chapters = [Chapter(**c) for c in data.get("chapters", [])]
            self.logger.info("ChapterAgent — %d chapters created", len(chapters))
            return self._ok("ChapterAgent", f"{len(chapters)} chapters created.",
                            details={"chapters": [c.model_dump() for c in chapters]})
        except Exception as exc:
            return self._fail("ChapterAgent", str(exc))

def _fmt_time(secs: float) -> str:
    h = int(secs // 3600)
    m = int((secs % 3600) // 60)
    s = int(secs % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
