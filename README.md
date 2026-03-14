# claude-yt-research

Custom skills for [Claude Code](https://claude.ai/code) that turn YouTube into a powerful research tool — search videos, auto-select the best ones, analyze them with NotebookLM, and generate deliverables like podcasts, slides, and reports.

## Skills

### yt-search

Search YouTube videos with structured, engagement-ranked results.

```
"Search YouTube for videos about AI agents"
```

**What it does:**
- Searches YouTube using `yt-dlp`
- Returns structured results: title, channel, subscribers, views, duration, upload date, URL
- Calculates engagement ratio (views/subscribers)
- Filters by recency (default: last 6 months)
- Enriches missing subscriber data via parallel fetching

**Parameters:**

| Parameter | Default | Description |
|-----------|---------|-------------|
| `query` | — | Search terms (required) |
| `--count` | 20 | Number of results |
| `--months` | 6 | Only show videos from last N months |

---

### yt-pipeline

End-to-end YouTube research pipeline powered by NotebookLM. While `yt-search` only finds videos, `yt-pipeline` goes further — it sends the videos to Google's NotebookLM, which processes the video content and provides AI-powered analysis and deliverables.

```
"Deep dive into rust vs go for backend, make me a podcast and slides"
```

**What it does:**
1. **Search** — Finds YouTube videos on the topic (uses `yt-search` internally)
2. **Select** — Auto-scores and picks the best videos based on views, engagement, recency, duration, and channel diversity (max 2 per channel)
3. **Notebook** — Creates a NotebookLM notebook and adds selected videos as sources
4. **Analyze** — NotebookLM processes the video content and returns: key takeaways, trends, outlier perspectives, knowledge gaps, and consensus vs. debate
5. **Deliver** — Optionally generates: podcast, slides, report, video, or mindmap

**Parameters:**

| Parameter | Default | Description |
|-----------|---------|-------------|
| `topic` | — | Research topic (required) |
| `--search-count` | 20 | YouTube results to fetch |
| `--months` | 6 | Recency filter in months |
| `--min-videos` | 5 | Minimum videos to select |
| `--max-videos` | 8 | Maximum videos to select |
| `--deliverables` | — | `podcast` `slides` `report` `video` `mindmap` |
| `--output-dir` | `./yt-research-output` | Where to save deliverables |

**Examples:**

```
"Research the current state of AI agents"

"Research quantum computing breakthroughs last 3 months, at least 7 videos, give me a report"

"Deep dive into rust vs go for backend, make me a podcast and slides"
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/HenriqueSZ5/claude-yt-research.git
```

### 2. Copy skills to Claude Code

```bash
# Global (available in all projects)
cp -r claude-yt-research/yt-search ~/.claude/skills/
cp -r claude-yt-research/yt-pipeline ~/.claude/skills/

# Or project-specific
cp -r claude-yt-research/yt-search .claude/skills/
cp -r claude-yt-research/yt-pipeline .claude/skills/
```

### 3. Install dependencies

```bash
pip install yt-dlp
```

### 4. Setup NotebookLM (only for yt-pipeline)

The `yt-pipeline` skill uses [notebooklm-py](https://github.com/teng-lin/notebooklm-py) to interact with Google's NotebookLM. It requires a one-time browser authentication with your Google account.

```bash
# Install with browser authentication support
pip install "notebooklm-py[browser]"

# Install Chromium for the auth flow
playwright install chromium

# Login with your Google account (opens a browser window)
notebooklm login
```

> **Note:** `notebooklm-py` uses undocumented Google APIs. If authentication fails after an update, check the [notebooklm-py repo](https://github.com/teng-lin/notebooklm-py) for fixes.

## Usage

Once installed, the skills activate automatically in Claude Code when the context matches. You can also invoke them directly:

```
/yt-search
/yt-pipeline
```

## How It Works

```
User asks about a topic
        │
        ▼
  ┌─────────────┐
  │  yt-search   │  Search YouTube via yt-dlp
  └──────┬──────┘
         │
         ▼
  ┌─────────────┐
  │ Auto-select  │  Score by views, engagement, recency, diversity
  └──────┬──────┘
         │
         ▼
  ┌─────────────┐
  │ NotebookLM   │  Create notebook + add videos as sources
  └──────┬──────┘
         │
         ▼
  ┌─────────────┐
  │  Analysis    │  Key takeaways, trends, outliers, gaps, consensus
  └──────┬──────┘
         │
         ▼
  ┌─────────────┐
  │ Deliverables │  Podcast, slides, report, video, mindmap
  └─────────────┘
```

## Project Structure

```
claude-yt-research/
├── yt-search/
│   ├── SKILL.md                 # Skill definition
│   └── scripts/
│       └── yt_search.py         # YouTube search via yt-dlp
├── yt-pipeline/
│   ├── SKILL.md                 # Skill definition
│   └── scripts/
│       └── yt_pipeline.py       # Full research pipeline
└── README.md
```

## Requirements

- Python 3.10+
- [Claude Code](https://claude.ai/code)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [notebooklm-py](https://github.com/teng-lin/notebooklm-py) (for yt-pipeline only)
- [Playwright](https://playwright.dev/) + Chromium (for NotebookLM authentication)

## License

MIT
