"""SEO Agent and Validator Agent."""
from __future__ import annotations
from agents.base_agent import BaseAgent
from core.models import AgentResult, GeneratedContent, PodcastMetadata

# ── SEO Agent ─────────────────────────────────────────────────────────
SEO_SYSTEM = """You are a podcast SEO specialist. Generate:
- 10-15 SEO keywords for this podcast episode
- An optimised title (60 chars max)
- A meta description (155 chars max)
- 5 relevant hashtags for social media

Focus on what people would search to find this content.

Respond ONLY with valid JSON:
{
  "keywords": ["keyword 1", "keyword 2"],
  "seo_title": "Optimised title here",
  "meta_description": "155 char description here",
  "hashtags": ["#hashtag1", "#hashtag2"]
}"""


class SEOAgent(BaseAgent):
    def run(self, state: dict) -> AgentResult:
        metadata: PodcastMetadata   = state.get("metadata") or PodcastMetadata()
        content:  GeneratedContent  = state.get("generated_content") or GeneratedContent()
        insights  = state.get("key_insights", [])

        context = (
            f"Title: {metadata.title}\nHost: {metadata.host}\nGuest: {metadata.guest}\n"
            f"Domain: {metadata.domain}\n"
            f"Key insights: {'; '.join(i.title for i in insights[:5])}\n"
            f"Blog excerpt: {content.blog_post[:500]}"
        )
        try:
            raw  = self._invoke(SEO_SYSTEM, f"Generate SEO for:\n\n{context}")
            data = self._json(raw)
            self.logger.info("SEOAgent — %d keywords generated", len(data.get("keywords", [])))
            return self._ok("SEOAgent", "SEO data generated.",
                            details={
                                "keywords":         data.get("keywords", []),
                                "seo_title":        data.get("seo_title", ""),
                                "meta_description": data.get("meta_description", ""),
                                "hashtags":         data.get("hashtags", []),
                            })
        except Exception as exc:
            return self._fail("SEOAgent", str(exc))


# ── Validator Agent ───────────────────────────────────────────────────
VALIDATOR_SYSTEM = """You are a content quality auditor for podcast intelligence outputs.
Score the generated content across these dimensions (each 0-20):

1. Accuracy        — does the content faithfully represent the podcast?
2. Completeness    — are all key insights and moments captured?
3. Readability     — is the content well-written and engaging?
4. Platform fit    — is each format appropriate for its platform?
5. Value add       — does the content provide value beyond just summarising?

Respond ONLY with valid JSON:
{
  "scores": {"accuracy": 18, "completeness": 16, "readability": 17, "platform_fit": 15, "value_add": 16},
  "quality_score": 82.0,
  "passed": true,
  "issues": ["Twitter thread tweets 4-6 are too similar"],
  "recommendation": "Diversify the middle tweets in the thread."
}"""


class ValidatorAgent(BaseAgent):
    def run(self, state: dict) -> AgentResult:
        content: GeneratedContent = state.get("generated_content") or GeneratedContent()
        iteration = state.get("validator_iterations", 0) + 1

        content_summary = (
            f"Blog (chars): {len(content.blog_post)}\n"
            f"Twitter tweets: {len(content.twitter_thread)}\n"
            f"LinkedIn (chars): {len(content.linkedin_post)}\n"
            f"Newsletter (chars): {len(content.newsletter_digest)}\n"
            f"Blog excerpt:\n{content.blog_post[:500]}"
        )
        try:
            raw  = self._invoke(VALIDATOR_SYSTEM,
                                f"Iteration {iteration}.\n\nContent to validate:\n{content_summary}")
            data = self._json(raw)
            score = float(data.get("quality_score", 70.0))
            self.logger.info("ValidatorAgent iter %d — score=%.1f  passed=%s",
                             iteration, score, data.get("passed", False))
            return self._ok("ValidatorAgent",
                            f"Quality: {score:.1f}/100. Passed: {data.get('passed', False)}",
                            score=score,
                            details={
                                "scores":         data.get("scores", {}),
                                "passed":         data.get("passed", score >= 75),
                                "issues":         data.get("issues", []),
                                "recommendation": data.get("recommendation", ""),
                                "iteration":      iteration,
                            })
        except Exception as exc:
            return self._fail("ValidatorAgent", str(exc))
