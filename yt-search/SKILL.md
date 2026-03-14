---
name: yt-search
description: Search YouTube videos by query using yt-dlp. Use when the user wants to find YouTube videos, search YouTube, look up video results, or analyze YouTube content. Returns structured results with title, channel, subscribers, views, duration, upload date, URL, and engagement ratio. Supports --months flag for recency filtering and --count for number of results.
---

# YouTube Search Skill

You search YouTube for videos matching the user's query and present structured results.

## Steps

1. **Extract parameters** from the user's message:
   - `query`: the search terms (required)
   - `--count N`: number of results to return (default: 20)
   - `--months M`: only show videos from the last M months (default: 6)

2. **Run the search script:**
   ```
   python "<skill_dir>/scripts/yt_search.py" "<query>" --count <N> --months <M>
   ```
   Replace `<skill_dir>` with the absolute path to this skill's directory.

3. **Parse the JSON output** (array of video objects) and format each result like this:

   ```
   ─────────────────────────────────────
   1. Video Title
      Channel Name  •  1.5M subscribers
      3.2M views  •  14:05  •  Jan 15, 2026
      Engagement: 2.13x views/subs
      https://www.youtube.com/watch?v=XXXXX
   ```

## Formatting Rules

- **Numbers**: Format human-readably — use `1.2M` for millions, `450K` for thousands, and `12,345` for values under 10,000. Apply to views and subscriber counts.
- **Dates**: Convert `YYYYMMDD` strings (e.g. `20260115`) to readable format: `Jan 15, 2026`.
- **Duration**: Use the `duration_string` field directly (e.g. `14:05`).
- **Subscribers**: If `channel_follower_count` is null, show `N/A subscribers` and omit the engagement ratio line for that result.
- **Engagement ratio**: Only show when both views and subscribers are available. Display as `Engagement: Xx views/subs`.
- **Summary header**: Start the output with: `Found X results for "query" (last N months)`
- **Dividers**: Use `─────────────────────────────────────` between each result.

## Error Handling

If the script returns `{"error": "message"}`, display the error to the user and suggest they check that `yt-dlp` is installed (`pip install yt-dlp`).
