# 🎙️ Podcast Intelligence Agent

![Podcast Intelligence Agent Cover](image/CoverImage.png)

An **agentic AI pipeline** that transforms any podcast into a full content suite —
blog post, Twitter thread, LinkedIn post, newsletter, YouTube description, show notes,
and SEO data. Built with **LangGraph** + **LangSmith**. Default LLM: **Sarvam AI**
(India's first multilingual AI — Hindi, Tamil, Marathi, Bengali, Telugu, Kannada and more).

---

## Why Sarvam AI as Default?

Indian podcasters don't speak in one clean language:

> *"Toh basically what happened was, government ne ek policy announce ki which is totally
> game-changing yaar, matlab soch ke dekho..."*

That sentence mixes Hindi, English, and conversational fillers mid-sentence. Sarvam is
built specifically for this — it understands Hinglish, Tanglish, and code-switching natively.
It also generates content **natively in Indian languages** — not translated, natively written.

Switch to any other provider by changing one line in `.env`.

---

## Architecture

```
Input (YouTube URL / Audio File / Transcript Text)
              │
    ┌─────────▼─────────┐
    │   Request Cache    │ ← Returns instantly if this podcast was processed before
    └─────────┬─────────┘
              │ (cache miss)
              ▼
       TranscriptionAgent
              │
       ┌──────┴───────────────────────────────────────┐
       │  YouTube URL  → youtube-transcript-api (FREE) │
       │  Audio file   → Sarvam STT (Indian languages) │
       │               → Whisper (local, all languages) │
       │  Text input   → passthrough (no transcription) │
       └──────┬───────────────────────────────────────┘
              │
              ▼
       MetadataAgent      ← title, host, guest, domain, podcast type
              │
    ┌─────────┼──────────────────────────┐
    ▼         ▼          ▼               ▼
 chapters  insights   quotes          speakers
(segments) (8 types)  (shareable)   (who said what)
    └─────────┼──────────────────────────┘
              │ (fan-in)
              ▼
    ContentFactoryAgent    ← all 6 output formats generated
              │
              ▼
         SEOAgent           ← keywords, title, meta, hashtags
              │
              ▼
        ValidatorAgent  ◄───────────────────────────────┐
              │                                          │
       score ≥ 75                                  score < 75
       OR iter ≥ 2                           → ContentFactory (re-gen)
              │
             END → PodcastIntelligenceResponse
```

---

## The 9 Agents

| Agent | Role | Key Output |
|-------|------|-----------|
| **TranscriptionAgent** | Routes to best transcription source. YouTube (free), Sarvam STT (Indian), Whisper (local), or text passthrough | `Transcript` with segments + timestamps |
| **MetadataAgent** | Extracts podcast metadata from transcript | title, host, guest, domain, podcast type, language |
| **ChapterAgent** | Divides transcript into logical topic segments | Up to 15 chapters with start/end times, summaries, key points |
| **InsightAgent** | Extracts genuinely valuable insights (not generic summaries) | Framework, fact, opinion, prediction, advice, story — up to 8 |
| **QuoteAgent** | Finds the most shareable standalone quotes | Quotes with speaker, timestamp, platform fit tags |
| **SpeakerAgent** | Diarization — who said what | Speaking distribution, host questions, guest key statements |
| **ContentFactoryAgent** | Generates all 6 content formats in one pass | Blog, Twitter thread, LinkedIn, newsletter, YouTube desc, show notes |
| **SEOAgent** | Keyword research and SEO metadata | 10-15 keywords, optimised title, meta description, hashtags |
| **ValidatorAgent** | Quality gate on 5 dimensions | Score 0-100; triggers regeneration if below 75 |

---

## Transcription Sources

| Source | Cost | Best For | How |
|--------|------|---------|-----|
| **YouTube API** | 🆓 Free | Any YouTube podcast | `youtube-transcript-api` — no API key needed |
| **Sarvam STT** | 💳 Paid | Hindi, Hinglish, Tamil, Marathi, Bengali, Telugu, Kannada | `saaras:v1` model via Sarvam API |
| **Whisper** | 🆓 Free | English + 99 languages, runs locally | OpenAI Whisper, runs on your CPU/GPU |
| **Text input** | 🆓 Free | Any podcast where you have the transcript | Direct text paste — skips transcription entirely |

### Indian Podcast Coverage via YouTube (all free)

| Podcast | Host | Language | Works? |
|---------|------|---------|--------|
| WTF with Nikhil Kamath | Nikhil Kamath | English/Hindi | ✅ |
| BeerBiceps | Ranveer Allahbadia | Hindi/English | ✅ |
| The Ranveer Show (TRS) | Ranveer Allahbadia | Hindi/English | ✅ |
| Raj Shamani Clips | Raj Shamani | Hindi/English | ✅ |
| Figuring Out | Raj Shamani | Hindi | ✅ |
| Lex Fridman Podcast | Lex Fridman | English | ✅ |
| Huberman Lab | Andrew Huberman | English | ✅ |
| Cyrus Says | Cyrus Broacha | English | ✅ (YouTube version) |

---

## LLM Providers

| Provider | Env key | Default model | Best for |
|----------|---------|--------------|---------|
| **Sarvam** ⭐ DEFAULT | `SARVAM_API_KEY` | `sarvam-2b-v0.5` | Indian languages, Hinglish, code-switching |
| OpenAI | `OPENAI_API_KEY` | `gpt-4o` | Best English quality |
| Anthropic | `ANTHROPIC_API_KEY` | `claude-sonnet-4-20250514` | Long context, nuance |
| DeepSeek | `DEEPSEEK_API_KEY` | `deepseek-chat` | Cost-effective |
| Groq (Llama) | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | Fastest inference |
| Ollama | *(none needed)* | `llama3.2` | Local / offline |

---

## Output Formats Generated

| Format | Size | Platform | Toggle in .env |
|--------|------|---------|----------------|
| **Blog post** | 800-1200 words | Website / Medium | `GENERATE_BLOG=true` |
| **Twitter/X thread** | Up to 15 tweets | Twitter/X | `GENERATE_TWITTER=true` |
| **LinkedIn post** | ~300 words | LinkedIn | `GENERATE_LINKEDIN=true` |
| **Newsletter digest** | ~250 words | Email / Substack | `GENERATE_NEWSLETTER=true` |
| **YouTube description** | + timestamps | YouTube Studio | `GENERATE_YOUTUBE_DESC=true` |
| **Show notes** | Full structured | Podcast website | `GENERATE_SHOW_NOTES=true` |
| **SEO package** | Keywords + meta | All platforms | Always generated |

All output generated in `OUTPUT_LANGUAGE` — set to `hi-IN` for Hindi, `ta-IN` for Tamil, etc.

---

## Supported Output Languages (via Sarvam)

| Code | Language |
|------|---------|
| `en-IN` | Indian English |
| `hi-IN` | Hindi (default) |
| `ta-IN` | Tamil |
| `mr-IN` | Marathi |
| `bn-IN` | Bengali |
| `te-IN` | Telugu |
| `kn-IN` | Kannada |
| `ml-IN` | Malayalam |
| `gu-IN` | Gujarati |
| `pa-IN` | Punjabi |
| `od-IN` | Odia |

---

## Project Structure

```
podcast_agent/
├── main.py                           ← FastAPI — 3 endpoints
├── startup.sh                        ← Linux/Mac startup script
├── requirements.txt
├── .env.example                      ← Copy to .env, fill API keys
├── README.md
│
├── html/
│   └── graph.html                    ← ★ Interactive orchestration graph
│                                        Open in browser — click nodes for details
│
├── core/
│   ├── config.py                     ← All settings — Sarvam default, all URLs external
│   ├── llm_client.py                 ← CachedLLM — Sarvam + 5 other providers
│   ├── models.py                     ← All Pydantic schemas + LangGraph GraphState
│   ├── cache.py                      ← Two-tier disk cache (transcripts + LLM)
│   ├── logging_config.py             ← Rotating structured logger
│   └── __init__.py
│
├── agents/
│   ├── base_agent.py                 ← Abstract base with CachedLLM
│   ├── metadata_agent.py             ← Title, host, guest, domain extraction
│   ├── chapter_agent.py              ← Topic segmentation with timestamps
│   ├── insight_agent.py              ← 6-category insight extraction
│   ├── quote_speaker_agent.py        ← Shareable quotes + speaker diarization
│   ├── content_factory.py            ← All 6 content formats in one agent
│   ├── seo_validator_agent.py        ← SEO data + quality validation
│   └── __init__.py
│
├── graphs/
│   ├── nodes.py                      ← LangGraph node functions
│   ├── pipeline.py                   ← StateGraph + routing + run_pipeline()
│   └── __init__.py
│
├── utils/
│   ├── transcriber.py                ← YouTube / Sarvam STT / Whisper / text
│   └── __init__.py
│
├── tests/
│   ├── test_podcast_agent.py         ← Unit tests (all external calls mocked)
│   └── __init__.py
│
├── cache/                            ← Auto-created — llm/ and transcripts/
└── logs/                             ← Auto-created — rotating log files
```

---

## Setup & Running

### Prerequisites
- Python 3.11+ installed
- `venv` created in the repo root: `python -m venv venv`
- API key for at least one LLM provider (default: Sarvam)
- LangSmith account (free at https://smith.langchain.com)

### 1. Create virtual environment (one time)
```bash
python -m venv venv
```

### 2. Configure
```bash
cp .env.example .env
```

Minimum `.env` for Sarvam (default):
```dotenv
LLM_PROVIDER=sarvam
SARVAM_API_KEY=your_sarvam_key_here
LANGCHAIN_API_KEY=ls__your_langsmith_key
OUTPUT_LANGUAGE=hi-IN
```

For OpenAI instead:
```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OUTPUT_LANGUAGE=en-IN
```

### 3. Start
```bash
chmod +x startup.sh
./startup.sh
```

The startup script:
- Checks Python is available
- Creates venv if not present
- Activates `venv/`
- Installs all dependencies from `requirements.txt`
- Creates `cache/` and `logs/` directories
- Checks for ffmpeg (needed for audio chunking)
- Prints active config summary
- Starts uvicorn on port 8000

### 4. Access
| URL | What |
|-----|------|
| `http://localhost:8000` | Health check + active config |
| `http://localhost:8000/docs` | Swagger UI — test all endpoints |
| `http://localhost:8000/graph` | Interactive HTML orchestration graph |
| `http://localhost:8000/graph/visualise` | Mermaid diagram source |
| `open html/graph.html` | Graph directly in browser (no server needed) |
| `https://smith.langchain.com` | LangSmith traces |

---

## API Reference

### `POST /process_youtube`
```json
{
  "url": "https://www.youtube.com/watch?v=VIDEO_ID",
  "output_language": "hi-IN"
}
```

**curl example:**
```bash
curl -X POST http://localhost:8000/process_youtube \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}'
```

---

### `POST /process_audio`
```bash
curl -X POST http://localhost:8000/process_audio \
  -F "file=@podcast_episode.mp3" \
  -F "output_language=ta-IN" \
  -F "transcription_provider=sarvam"
```

Supported formats: `.mp3`, `.mp4`, `.m4a`, `.wav`, `.ogg`, `.flac`, `.webm`

---

### `POST /process_text`
```json
{
  "text": "Full transcript text here... (minimum 100 characters)",
  "language": "hi-IN",
  "output_language": "hi-IN"
}
```

---

### Response — `PodcastIntelligenceResponse`
```json
{
  "metadata": {
    "title": "Building India's Future | Nikhil Kamath with Ritesh Agarwal",
    "host": "Nikhil Kamath",
    "guest": "Ritesh Agarwal",
    "domain": "business",
    "podcast_type": "interview",
    "language": "en-IN"
  },
  "transcript": {
    "source": "youtube",
    "word_count": 12450,
    "duration_secs": 4320
  },
  "chapters": [
    {
      "number": 1,
      "title": "Ritesh's Early Life and OYO Origin",
      "start_time": "00:00:00",
      "end_time": "00:12:30",
      "summary": "Ritesh shares how he dropped out of college at 17...",
      "key_points": ["Dropped out at 17", "First hotel at ₹1200/month"]
    }
  ],
  "key_insights": [
    {
      "title": "Speed over perfection in early stage",
      "description": "Ritesh argues that moving fast and learning from real customers beats planning...",
      "category": "advice",
      "sources": ["Ritesh Agarwal"]
    }
  ],
  "highlight_quotes": [
    {
      "text": "The best way to learn is to start before you're ready",
      "speaker": "Ritesh Agarwal",
      "timestamp": "00:23:45",
      "platform_fit": ["twitter", "linkedin"]
    }
  ],
  "content": {
    "blog_post": "# How Ritesh Agarwal Built OYO from a ₹1200 Hotel Room\n\n...",
    "twitter_thread": [
      "🎙️ Just finished the @NikhilKamath x Ritesh Agarwal episode. Here are the 10 biggest lessons: 🧵",
      "1/ Speed > Perfection. Ritesh launched OYO before he had a single investor. Real customers taught him more than any MBA.",
      "..."
    ],
    "linkedin_post": "Three years ago, Ritesh Agarwal was a college dropout with ₹1200 and a dream...",
    "newsletter_digest": "Subject: The OYO Origin Story Nobody Talks About\n\nThis week's episode...",
    "youtube_description": "In this episode, Nikhil Kamath sits down with OYO founder Ritesh Agarwal...\n\n⏱️ Chapters:\n00:00 Introduction\n00:12 OYO Origin Story\n...",
    "show_notes": "## Guest\n**Ritesh Agarwal** — Founder & CEO, OYO Rooms...",
    "seo_keywords": ["oyo founder", "ritesh agarwal podcast", "nikhil kamath wft", "indian startup story"],
    "seo_title": "How Ritesh Agarwal Built OYO | Nikhil Kamath Podcast",
    "seo_meta_desc": "OYO founder Ritesh Agarwal shares the untold story of building India's largest hotel chain from a single room."
  },
  "quality_score": 87.5,
  "provider_used": "sarvam",
  "model_used": "sarvam-2b-v0.5",
  "transcription_used": "youtube",
  "output_language": "hi-IN",
  "cached": false
}
```

---

## Caching

Two-tier disk cache using `diskcache`:

| Cache | Key | TTL |
|-------|-----|-----|
| **Request cache** | Hash of YouTube URL / text | 24h (`CACHE_TTL_SECONDS`) |
| **LLM cache** | provider + model + prompt hash | 24h |
| **Transcript cache** | File/URL hash | 7 days (`CACHE_TRANSCRIPT_TTL`) |

Same YouTube video processed twice → served from cache in milliseconds.
Same audio file → transcript cached, re-processing is fast.

---

## Logging

```
2025-01-15 14:23:01 | INFO     | graphs.pipeline          | Pipeline START — youtube=True
2025-01-15 14:23:02 | INFO     | utils.transcriber        | YouTube transcript — 245 segments  12450 words  4320s
2025-01-15 14:23:03 | INFO     | agents.metadata_agent    | MetadataAgent — title='Building India's Future'
2025-01-15 14:23:05 | INFO     | agents.insight_agent     | InsightAgent — 8 insights extracted
2025-01-15 14:23:09 | INFO     | agents.content_factory   | ContentFactory — generated: blog, twitter_thread, linkedin, newsletter, youtube_desc, show_notes
2025-01-15 14:23:10 | INFO     | agents.seo_validator_agent| ValidatorAgent iter 1 — score=87.5  passed=True
2025-01-15 14:23:10 | INFO     | main                     | Pipeline done — quality=87.5  time=9.2s  provider=sarvam
```

Logs to `./logs/podcast_agent.log` with daily rotation.

---

## Sarvam STT — How Audio Chunking Works

Sarvam STT works best on short audio clips. The transcriber automatically:

1. Loads the audio file using `pydub`
2. Splits into 30-second chunks (configurable via `SARVAM_AUDIO_CHUNK_SECONDS`)
3. Sends each chunk to Sarvam STT in sequence
4. Stitches transcripts together with correct timestamp offsets
5. Caches the final transcript for 7 days

**ffmpeg required** for audio format conversion. Install with:
```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# macOS
brew install ffmpeg

# Windows
winget install ffmpeg
```

---

## Running Tests

```bash
source venv/bin/activate
pip install pytest pytest-asyncio
pytest tests/ -v
```

---

## Environment Variables — Full Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `sarvam` | Active LLM — sarvam \| openai \| anthropic \| deepseek \| groq \| ollama |
| `SARVAM_API_KEY` | — | Sarvam API key (dashboard.sarvam.ai) |
| `SARVAM_LANGUAGE` | `hi-IN` | Sarvam response language |
| `TRANSCRIPTION_PROVIDER` | `sarvam` | sarvam \| whisper \| youtube \| none |
| `OUTPUT_LANGUAGE` | `hi-IN` | Language for all generated content |
| `WHISPER_MODEL` | `medium` | tiny \| base \| small \| medium \| large |
| `WHISPER_LANGUAGE` | `auto` | auto-detect or specify e.g. `hi` |
| `YOUTUBE_TRANSCRIPT_LANGUAGES` | `en,hi,ta,mr...` | Preferred transcript languages |
| `GENERATE_BLOG` | `true` | Toggle blog post generation |
| `GENERATE_TWITTER` | `true` | Toggle Twitter thread |
| `GENERATE_LINKEDIN` | `true` | Toggle LinkedIn post |
| `GENERATE_NEWSLETTER` | `true` | Toggle newsletter digest |
| `GENERATE_YOUTUBE_DESC` | `true` | Toggle YouTube description |
| `GENERATE_SHOW_NOTES` | `true` | Toggle show notes |
| `BLOG_WORD_MIN` | `800` | Minimum blog word count |
| `BLOG_WORD_MAX` | `1200` | Maximum blog word count |
| `TWITTER_CHAR_LIMIT` | `280` | Per-tweet character limit |
| `MAX_INSIGHTS` | `8` | Max insights to extract |
| `MAX_QUOTES_TO_EXTRACT` | `10` | Max quotes to extract |
| `MAX_CHAPTERS` | `15` | Max chapters to create |
| `CACHE_ENABLED` | `true` | Enable/disable all caching |
| `CACHE_TTL_SECONDS` | `86400` | LLM + request cache TTL (24h) |
| `CACHE_TRANSCRIPT_TTL` | `604800` | Transcript cache TTL (7 days) |
| `LOG_LEVEL` | `INFO` | DEBUG \| INFO \| WARNING \| ERROR |
| `LOG_ROTATION` | `daily` | daily \| weekly \| size |
| `SARVAM_AUDIO_CHUNK_SECONDS` | `30` | Chunk duration for Sarvam STT |
| `ENABLE_FACT_CHECK` | `false` | Set true to cross-check claims |
