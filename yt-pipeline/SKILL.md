---
name: yt-pipeline
description: End-to-end YouTube research pipeline. Use when the user wants to research a topic using YouTube videos, create a NotebookLM analysis, or generate deliverables (podcast, slides, report) from YouTube content. Triggers on phrases like "research this topic", "YouTube deep dive", "analyze YouTube videos about", "make a podcast/report/slides about". Also accepts direct YouTube URLs to skip search and go straight to NotebookLM analysis. Runs fully automated — search, select, notebook creation, analysis, and deliverable generation — with no pauses.
---

# YouTube Research Pipeline

You run a fully automated end-to-end YouTube research pipeline. The user gives you a topic (or direct YouTube URLs) and you handle everything — search, selection, NotebookLM notebook creation, analysis, and optional deliverable generation — without pausing between steps.

## Two Modes

### 1. Topic Mode (search → select → notebook → analyze → deliver)
The user provides a topic. You search YouTube, auto-select the best videos, and proceed.

### 2. Direct URL Mode (metadata → notebook → analyze → deliver)
The user provides one or more YouTube URLs. You skip search/selection and go straight to NotebookLM. The topic is auto-derived from the first video's title.

**How to detect:** If the user's input contains a YouTube URL (`youtube.com/watch?v=`, `youtu.be/`, etc.), use Direct URL Mode.

## Parameters

Extract from the user's message:
- `topic` (required): The research topic **OR** a YouTube URL
- `--urls URL1 URL2 ...`: Additional YouTube URLs to add directly (optional, combines with any URL in topic)
- `--search-count N`: How many YouTube results to fetch initially (default: 20) — *topic mode only*
- `--months M`: Only consider videos from the last M months (default: 6) — *topic mode only*
- `--min-videos N`: Minimum videos to select (default: 5) — *topic mode only*
- `--max-videos N`: Maximum videos to select (default: 8) — *topic mode only*
- `--deliverables`: Space-separated list from: `podcast`, `slides`, `report`, `video`, `mindmap`
- `--output-dir PATH`: Where to save deliverables (default: `./yt-research-output`)

If the user mentions wanting a podcast, slides, report, video, or mind map, automatically include the corresponding `--deliverables` flag — they don't need to use the exact flag name.

## Execution

### Topic Mode
```
python "<skill_dir>/scripts/yt_pipeline.py" "<topic>" --search-count <N> --months <M> --min-videos <min> --max-videos <max> [--deliverables podcast slides report ...] [--output-dir <path>]
```

### Direct URL Mode (single URL)
```
python "<skill_dir>/scripts/yt_pipeline.py" "<youtube_url>" [--deliverables podcast slides report ...] [--output-dir <path>]
```

### Direct URL Mode (multiple URLs)
```
python "<skill_dir>/scripts/yt_pipeline.py" "<youtube_url_1>" --urls "<youtube_url_2>" "<youtube_url_3>" [--deliverables podcast slides report ...] [--output-dir <path>]
```

Replace `<skill_dir>` with the absolute path to this skill's directory.

**IMPORTANT:** This command can take several minutes to complete (YouTube search + NotebookLM API calls). Use a timeout of at least **600000ms** (10 minutes).

## Output Presentation

The script outputs JSON to stdout. Parse it and present results in this format:

### 1. Pipeline Summary Header

```
## YouTube Research: {topic}
Pipeline completed in {X} stages | {N} videos analyzed
```

### 2. Selected Videos Table

Show the auto-selected videos that were added to NotebookLM:

```
### Selected Videos ({N})

| # | Title | Channel | Views | Engagement |
|---|-------|---------|-------|------------|
| 1 | Title | Channel | 1.2M  | 3.4x      |
```

If any sources failed to add, note them separately.

### 3. Analysis Sections

Present each analysis section with clear headers:

```
### Key Takeaways
{content from key_takeaways}

### Trends
{content from trends}

### Outlier Perspectives
{content from outliers}

### Knowledge Gaps
{content from gaps}

### Consensus vs. Debate
{content from consensus_vs_debate}
```

### 4. Deliverables (if generated)

```
### Deliverables
- Podcast: `{path}`
- Slides: `{path}`
- Report: `{path}`
```

If any deliverable failed, show the error and suggest the user try generating it manually.

### 5. NotebookLM Link

```
Notebook "{name}" created → You can continue exploring at [NotebookLM](https://notebooklm.google.com/)
Notebook ID: `{id}` (use for follow-up commands)
```

## Formatting Rules

- **Numbers**: `1.2M` for millions, `450K` for thousands, `12,345` for under 10K
- **Engagement**: Show as `Xx views/subs` only when available
- Keep analysis sections concise but substantive — highlight the most interesting findings
- Bold the single most important takeaway in the Key Takeaways section

## Error Handling

- If YouTube search returns 0 results: suggest broadening the topic or increasing `--months`
- If NotebookLM auth fails: tell the user to run `notebooklm auth login` to authenticate
- If source addition fails for some videos: continue with successfully added sources, note failures
- If analysis chat fails: show partial results and suggest the user visit NotebookLM directly
- If deliverable generation fails: show the error and suggest manual generation in the NotebookLM UI

## Examples

### Topic Mode
User: "Research the current state of AI agents"
→ Run: `python "..." "current state of AI agents"`

User: "Deep dive into rust vs go for backend, make me a podcast and slides"
→ Run: `python "..." "rust vs go for backend development" --deliverables podcast slides`

User: "Research quantum computing breakthroughs last 3 months, at least 7 videos, give me a report"
→ Run: `python "..." "quantum computing breakthroughs" --months 3 --min-videos 7 --deliverables report`

### Direct URL Mode
User: "/yt-pipeline https://www.youtube.com/watch?v=abc123"
→ Run: `python "..." "https://www.youtube.com/watch?v=abc123"`

User: "/yt-pipeline https://www.youtube.com/watch?v=abc123 make me a podcast"
→ Run: `python "..." "https://www.youtube.com/watch?v=abc123" --deliverables podcast`

User: "Analyze these videos: https://youtube.com/watch?v=abc123 and https://youtube.com/watch?v=def456"
→ Run: `python "..." "https://youtube.com/watch?v=abc123" --urls "https://youtube.com/watch?v=def456"`
