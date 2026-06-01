"""
ContentFactoryAgent — generates all output formats in one agent.
Each format is generated conditionally based on settings.
"""
from __future__ import annotations
from agents.base_agent import BaseAgent
from core.config import settings
from core.models import (
    AgentResult, Chapter, GeneratedContent, Insight, PodcastMetadata, Quote, Transcript,
)

BLOG_SYSTEM = """You are a professional content writer specialising in podcast recaps.
Write a compelling blog post ({word_min}-{word_max} words) from this podcast.
Structure: Hook → Guest intro → Key insights with quotes → Actionable takeaways → CTA
Use H2/H3 headings. Include inline quotes with attribution.
Do NOT pad with filler — every paragraph must add value."""

TWITTER_SYSTEM = """You are a Twitter/X thread writer. Create a compelling thread from this podcast.
Format: Hook tweet → numbered insight tweets → CTA tweet.
Each tweet must be under {char_limit} characters and standalone.
Respond with JSON: {{"tweets": ["tweet 1", "tweet 2", ...]}}"""

LINKEDIN_SYSTEM = """You are a LinkedIn content creator. Write a professional LinkedIn post
({word_limit} words max) about the key lessons from this podcast.
Tone: thoughtful, professional, insightful. Use 3-5 bullet points. End with a question.
No hashtag spam — max 3 relevant hashtags."""

NEWSLETTER_SYSTEM = """You are a podcast newsletter writer. Write a concise email digest
({word_limit} words) summarising this podcast for busy subscribers.
Format: Subject line suggestion + 3-paragraph summary + 3 bullet takeaways + quote of the episode."""

YOUTUBE_SYSTEM = """You are a YouTube SEO specialist. Write a YouTube description for this podcast episode.
Include: 2-paragraph summary, timestamps (use provided chapters), links section placeholder,
social media placeholder, subscribe CTA. SEO-optimised but natural."""

SHOW_NOTES_SYSTEM = """You are a podcast show notes writer. Create comprehensive show notes including:
Guest bio (1 paragraph), Episode overview, Key topics with timestamps,
Resources mentioned, Key quotes, Transcript excerpt (2-3 key exchanges).
Professional format, scannable."""


class ContentFactoryAgent(BaseAgent):
    def run(self, state: dict) -> AgentResult:
        transcript: Transcript      = state.get("transcript")
        metadata:   PodcastMetadata = state.get("metadata") or PodcastMetadata()
        insights:   list[Insight]   = state.get("key_insights", [])
        quotes:     list[Quote]     = state.get("highlight_quotes", [])
        chapters:   list[Chapter]   = state.get("chapters", [])

        if not transcript:
            return self._fail("ContentFactoryAgent", "No transcript available.")

        # Build rich context
        context = self._build_context(transcript, metadata, insights, quotes, chapters)
        content = GeneratedContent()
        generated = []

        if settings.generate_blog:
            content.blog_post = self._gen_blog(context)
            generated.append("blog")

        if settings.generate_twitter:
            content.twitter_thread = self._gen_twitter(context)
            generated.append("twitter_thread")

        if settings.generate_linkedin:
            content.linkedin_post = self._gen_linkedin(context)
            generated.append("linkedin")

        if settings.generate_newsletter:
            content.newsletter_digest = self._gen_newsletter(context)
            generated.append("newsletter")

        if settings.generate_youtube_desc:
            content.youtube_description = self._gen_youtube(context, chapters)
            generated.append("youtube_desc")

        if settings.generate_show_notes:
            content.show_notes = self._gen_show_notes(context, chapters)
            generated.append("show_notes")

        self.logger.info("ContentFactory — generated: %s", ", ".join(generated))
        return self._ok("ContentFactoryAgent",
                        f"Generated: {', '.join(generated)}",
                        details={"generated_formats": generated,
                                 "content": content.model_dump()})

    def _build_context(self, t, m, insights, quotes, chapters) -> str:
        parts = [
            f"PODCAST: {m.title}",
            f"HOST: {m.host}",
            f"GUEST: {m.guest or 'N/A'}",
            f"DOMAIN: {m.domain}",
            f"TYPE: {m.podcast_type}",
            "\nKEY INSIGHTS:",
        ]
        for i in insights[:6]:
            parts.append(f"  • {i.title}: {i.description}")
        parts.append("\nHIGHLIGHT QUOTES:")
        for q in quotes[:5]:
            parts.append(f'  "{q.text}" — {q.speaker}')
        parts.append(f"\nTRANSCRIPT EXCERPT:\n{t.full_text[:4000]}")
        return "\n".join(parts)

    def _gen_blog(self, context: str) -> str:
        system = BLOG_SYSTEM.format(word_min=settings.blog_word_min, word_max=settings.blog_word_max)
        return self._invoke(system, f"Write a blog post from:\n\n{context}")

    def _gen_twitter(self, context: str) -> list[str]:
        system = TWITTER_SYSTEM.format(char_limit=settings.twitter_char_limit)
        raw    = self._invoke(system, f"Create a Twitter thread from:\n\n{context}")
        data   = self._json(raw)
        tweets = data.get("tweets", [])
        if not tweets:
            # Fallback: split by newlines
            tweets = [t.strip() for t in raw.split("\n") if t.strip() and len(t.strip()) > 10]
        return tweets[:15]

    def _gen_linkedin(self, context: str) -> str:
        system = LINKEDIN_SYSTEM.format(word_limit=settings.linkedin_word_limit)
        return self._invoke(system, f"Write a LinkedIn post from:\n\n{context}")

    def _gen_newsletter(self, context: str) -> str:
        system = NEWSLETTER_SYSTEM.format(word_limit=settings.newsletter_word_limit)
        return self._invoke(system, f"Write a newsletter digest from:\n\n{context}")

    def _gen_youtube(self, context: str, chapters: list[Chapter]) -> str:
        chapters_text = "\n".join(
            f"{c.start_time} {c.title}" for c in chapters
        ) if chapters else "Timestamps not available"
        return self._invoke(YOUTUBE_SYSTEM,
                            f"Chapters:\n{chapters_text}\n\nContext:\n{context}")

    def _gen_show_notes(self, context: str, chapters: list[Chapter]) -> str:
        chapters_text = "\n".join(
            f"{c.start_time} - {c.title}: {c.summary}"
            for c in chapters
        ) if chapters else "No chapters available"
        return self._invoke(SHOW_NOTES_SYSTEM,
                            f"Chapters:\n{chapters_text}\n\nContext:\n{context}")
