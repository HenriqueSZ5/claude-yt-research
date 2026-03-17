#!/usr/bin/env python3
"""End-to-end YouTube research pipeline: search → select → NotebookLM → analysis."""

import sys
import subprocess
import argparse
import json
import asyncio
import os
import re
import time
from pathlib import Path

# Ensure dependencies
for pkg, import_name in [("yt-dlp", "yt_dlp"), ("notebooklm-py", "notebooklm")]:
    try:
        __import__(import_name)
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg, "-q"])


def is_youtube_url(text):
    """Check if the text is a YouTube URL."""
    pattern = r'(https?://)?(www\.)?(youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)'
    return bool(re.search(pattern, text))


def extract_youtube_urls(text):
    """Extract all YouTube URLs from text."""
    pattern = r'https?://(?:www\.)?(?:youtube\.com/watch\?v=[\w-]+(?:&\S*)?|youtu\.be/[\w-]+|youtube\.com/shorts/[\w-]+)'
    return re.findall(pattern, text)


def get_video_metadata(urls):
    """Fetch metadata for given YouTube URLs using yt-dlp."""
    videos = []
    for url in urls:
        # Clean URL - remove extra params after video ID for cleaner processing
        clean_url = re.sub(r'(&(?:authuser|feature|si)=\S*)', '', url)
        try:
            result = subprocess.run(
                [sys.executable, "-m", "yt_dlp", "--dump-json", "--no-download", clean_url],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0:
                data = json.loads(result.stdout)
                videos.append({
                    "title": data.get("title", "Unknown"),
                    "channel": data.get("channel", data.get("uploader", "Unknown")),
                    "url": clean_url,
                    "view_count": data.get("view_count", 0),
                    "duration": data.get("duration", 0),
                    "upload_date": data.get("upload_date", ""),
                    "channel_follower_count": data.get("channel_follower_count", 0),
                    "engagement_ratio": 0,
                })
                print(json.dumps({"status": "metadata_fetched", "title": data.get("title")}), file=sys.stderr)
            else:
                # Still add with minimal info so it gets sent to NotebookLM
                videos.append({
                    "title": f"Video: {clean_url}",
                    "channel": "Unknown",
                    "url": clean_url,
                    "view_count": 0,
                    "duration": 0,
                })
                print(json.dumps({"status": "metadata_fallback", "url": clean_url}), file=sys.stderr)
        except Exception as e:
            videos.append({
                "title": f"Video: {clean_url}",
                "channel": "Unknown",
                "url": clean_url,
                "view_count": 0,
                "duration": 0,
            })
            print(json.dumps({"status": "metadata_error", "url": clean_url, "error": str(e)}), file=sys.stderr)
    return videos


def search_youtube(query, count, months):
    """Run yt-search and return parsed results."""
    script_dir = Path(__file__).parent.parent.parent / "yt-search" / "scripts"
    script = script_dir / "yt_search.py"
    result = subprocess.run(
        [sys.executable, str(script), query, "--count", str(count), "--months", str(months)],
        capture_output=True, text=True, timeout=300
    )
    if result.returncode != 0:
        raise RuntimeError(f"yt-search failed: {result.stderr}")
    return json.loads(result.stdout)


def auto_select_videos(videos, min_count=5, max_count=8):
    """Score and select the best videos based on relevance, engagement, recency, and source diversity."""
    from datetime import datetime

    now = datetime.now()
    scored = []

    for v in videos:
        score = 0.0

        # Engagement score (0-30 points)
        views = v.get("view_count") or 0
        subs = v.get("channel_follower_count") or 0
        engagement = v.get("engagement_ratio") or 0

        if views >= 1_000_000:
            score += 20
        elif views >= 100_000:
            score += 15
        elif views >= 10_000:
            score += 10
        elif views >= 1_000:
            score += 5

        if engagement >= 5:
            score += 10
        elif engagement >= 2:
            score += 7
        elif engagement >= 1:
            score += 4

        # Recency score (0-25 points)
        upload = v.get("upload_date", "")
        if upload:
            try:
                upload_dt = datetime.strptime(upload, "%Y%m%d")
                days_ago = (now - upload_dt).days
                if days_ago <= 30:
                    score += 25
                elif days_ago <= 90:
                    score += 20
                elif days_ago <= 180:
                    score += 15
                elif days_ago <= 365:
                    score += 10
                else:
                    score += 5
            except ValueError:
                score += 5

        # Duration score (0-15 points) — prefer substantive content (5-30 min)
        duration = v.get("duration") or 0
        if 300 <= duration <= 1800:
            score += 15
        elif 180 <= duration <= 3600:
            score += 10
        elif duration > 60:
            score += 5

        # Channel authority (0-15 points)
        if subs >= 1_000_000:
            score += 15
        elif subs >= 100_000:
            score += 12
        elif subs >= 10_000:
            score += 8
        elif subs >= 1_000:
            score += 4

        scored.append((score, v))

    # Sort by score descending
    scored.sort(key=lambda x: x[0], reverse=True)

    # Select with channel diversity — max 2 videos per channel
    selected = []
    channel_counts = {}
    for score, v in scored:
        channel = (v.get("channel") or "unknown").lower()
        if channel_counts.get(channel, 0) >= 2:
            continue
        selected.append(v)
        channel_counts[channel] = channel_counts.get(channel, 0) + 1
        if len(selected) >= max_count:
            break

    # Ensure minimum count if possible
    if len(selected) < min_count:
        for score, v in scored:
            if v not in selected:
                selected.append(v)
                if len(selected) >= min_count:
                    break

    return selected


async def create_notebook_and_add_sources(topic, videos):
    """Create a NotebookLM notebook and add selected YouTube videos as sources."""
    from notebooklm import NotebookLMClient

    notebook_name = f"YT Research: {topic[:50]}"

    async with await NotebookLMClient.from_storage() as client:
        # Create notebook
        nb = await client.notebooks.create(notebook_name)
        notebook_id = nb.id
        print(json.dumps({"status": "notebook_created", "id": notebook_id, "name": notebook_name}), file=sys.stderr)

        # Add each video URL as a source
        added = []
        failed = []
        for v in videos:
            url = v.get("url", "")
            if not url:
                continue
            try:
                await client.sources.add_url(notebook_id, url, wait=True)
                added.append({"title": v["title"], "url": url})
                print(json.dumps({"status": "source_added", "title": v["title"]}), file=sys.stderr)
            except Exception as e:
                failed.append({"title": v["title"], "url": url, "error": str(e)})
                print(json.dumps({"status": "source_failed", "title": v["title"], "error": str(e)}), file=sys.stderr)

        return {
            "notebook_id": notebook_id,
            "notebook_name": notebook_name,
            "sources_added": added,
            "sources_failed": failed,
        }


async def run_analysis(notebook_id, topic):
    """Ask NotebookLM to analyze the sources for trends, outliers, and gaps."""
    from notebooklm import NotebookLMClient

    analyses = {}

    async with await NotebookLMClient.from_storage() as client:
        prompts = {
            "key_takeaways": (
                f"Based on all the sources about '{topic}', provide the top 5-7 key takeaways. "
                "For each takeaway, cite which source(s) support it."
            ),
            "trends": (
                f"Identify the main trends across these sources about '{topic}'. "
                "What patterns emerge? What direction is the conversation heading?"
            ),
            "outliers": (
                f"Are there any outlier perspectives or contrarian views in these sources about '{topic}'? "
                "What claims or positions differ from the consensus?"
            ),
            "gaps": (
                f"What important aspects of '{topic}' are NOT covered by these sources? "
                "What questions remain unanswered? What perspectives are missing?"
            ),
            "consensus_vs_debate": (
                f"For '{topic}', what do most sources agree on, and where do they disagree? "
                "Highlight the strongest points of consensus and the most contentious areas."
            ),
        }

        for key, prompt in prompts.items():
            try:
                result = await client.chat.ask(notebook_id, prompt)
                analyses[key] = result.answer
                print(json.dumps({"status": "analysis_done", "section": key}), file=sys.stderr)
            except Exception as e:
                analyses[key] = f"[Analysis failed: {e}]"
                print(json.dumps({"status": "analysis_failed", "section": key, "error": str(e)}), file=sys.stderr)

    return analyses


async def generate_deliverable(notebook_id, deliverable_type, topic, output_dir):
    """Generate a deliverable (podcast, slides, report, etc.)."""
    from notebooklm import NotebookLMClient

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    safe_topic = "".join(c if c.isalnum() or c in " -_" else "" for c in topic)[:40].strip()

    async with await NotebookLMClient.from_storage() as client:
        if deliverable_type == "podcast":
            status = await client.artifacts.generate_audio(
                notebook_id,
                instructions=f"Create an engaging deep-dive podcast about {topic}. Cover the key findings, interesting debates, and what the audience should pay attention to."
            )
            await client.artifacts.wait_for_completion(notebook_id, status.task_id)
            output_path = output_dir / f"{safe_topic} - podcast.mp3"
            await client.artifacts.download_audio(notebook_id, str(output_path))
            return {"type": "podcast", "path": str(output_path)}

        elif deliverable_type == "slides":
            status = await client.artifacts.generate_slide_deck(notebook_id)
            await client.artifacts.wait_for_completion(notebook_id, status.task_id)
            output_path = output_dir / f"{safe_topic} - slides.pdf"
            await client.artifacts.download_slide_deck(notebook_id, str(output_path))
            return {"type": "slides", "path": str(output_path)}

        elif deliverable_type == "report":
            # Use chat to generate a comprehensive report, then save as markdown
            result = await client.chat.ask(
                notebook_id,
                f"Write a comprehensive research report about '{topic}' based on all sources. "
                "Include: Executive Summary, Key Findings (with citations), Trend Analysis, "
                "Contrarian Views, Knowledge Gaps, and Recommendations. Use markdown formatting."
            )
            output_path = output_dir / f"{safe_topic} - report.md"
            output_path.write_text(result.answer, encoding="utf-8")
            return {"type": "report", "path": str(output_path)}

        elif deliverable_type == "video":
            status = await client.artifacts.generate_video(notebook_id)
            await client.artifacts.wait_for_completion(notebook_id, status.task_id)
            output_path = output_dir / f"{safe_topic} - video.mp4"
            await client.artifacts.download_video(notebook_id, str(output_path))
            return {"type": "video", "path": str(output_path)}

        elif deliverable_type == "mindmap":
            status = await client.artifacts.generate_mind_map(notebook_id)
            await client.artifacts.wait_for_completion(notebook_id, status.task_id)
            output_path = output_dir / f"{safe_topic} - mindmap.json"
            await client.artifacts.download_mind_map(notebook_id, str(output_path))
            return {"type": "mindmap", "path": str(output_path)}

        else:
            raise ValueError(f"Unknown deliverable type: {deliverable_type}")


async def async_main(args):
    output = {"topic": args.topic, "stages": {}}

    # Check if topic contains YouTube URLs (direct link mode)
    urls = extract_youtube_urls(args.topic) + (args.urls or [])

    if urls:
        # Direct URL mode — skip search and select
        output["mode"] = "direct_url"
        print(json.dumps({"stage": "metadata", "status": "starting", "url_count": len(urls)}), file=sys.stderr)
        selected = get_video_metadata(urls)
        output["stages"]["metadata"] = {
            "video_count": len(selected),
            "videos": [{"title": v["title"], "channel": v["channel"], "url": v["url"],
                         "views": v.get("view_count"), "engagement": v.get("engagement_ratio")}
                        for v in selected]
        }
        print(json.dumps({"stage": "metadata", "status": "done", "count": len(selected)}), file=sys.stderr)

        # Derive topic from video title if topic is just a URL
        if is_youtube_url(args.topic) and selected and selected[0]["title"] != f"Video: {urls[0]}":
            args.topic = selected[0]["title"]
            output["topic"] = args.topic
    else:
        # Standard mode — search and select
        # Stage 1: Search YouTube
        print(json.dumps({"stage": "search", "status": "starting"}), file=sys.stderr)
        videos = search_youtube(args.topic, args.search_count, args.months)
        output["stages"]["search"] = {"total_found": len(videos)}
        print(json.dumps({"stage": "search", "status": "done", "count": len(videos)}), file=sys.stderr)

        if not videos:
            output["error"] = "No videos found for this topic"
            json.dump(output, sys.stdout, ensure_ascii=False, indent=2)
            return

        # Stage 2: Auto-select best videos
        print(json.dumps({"stage": "select", "status": "starting"}), file=sys.stderr)
        selected = auto_select_videos(videos, min_count=args.min_videos, max_count=args.max_videos)
        output["stages"]["select"] = {
            "selected_count": len(selected),
            "videos": [{"title": v["title"], "channel": v["channel"], "url": v["url"],
                         "views": v.get("view_count"), "engagement": v.get("engagement_ratio")}
                        for v in selected]
        }
        print(json.dumps({"stage": "select", "status": "done", "count": len(selected)}), file=sys.stderr)

    # Stage 3: Create NotebookLM notebook and add sources
    print(json.dumps({"stage": "notebook", "status": "starting"}), file=sys.stderr)
    nb_result = create_notebook_and_add_sources(args.topic, selected)
    if asyncio.iscoroutine(nb_result):
        nb_result = await nb_result
    output["stages"]["notebook"] = nb_result
    print(json.dumps({"stage": "notebook", "status": "done", "id": nb_result["notebook_id"]}), file=sys.stderr)

    # Stage 4: Run analysis
    print(json.dumps({"stage": "analysis", "status": "starting"}), file=sys.stderr)
    analyses = await run_analysis(nb_result["notebook_id"], args.topic)
    output["stages"]["analysis"] = analyses
    print(json.dumps({"stage": "analysis", "status": "done"}), file=sys.stderr)

    # Stage 5: Generate deliverables (if requested)
    if args.deliverables:
        output["stages"]["deliverables"] = []
        for d in args.deliverables:
            print(json.dumps({"stage": "deliverable", "status": "starting", "type": d}), file=sys.stderr)
            try:
                result = await generate_deliverable(
                    nb_result["notebook_id"], d, args.topic, args.output_dir
                )
                output["stages"]["deliverables"].append(result)
                print(json.dumps({"stage": "deliverable", "status": "done", "type": d}), file=sys.stderr)
            except Exception as e:
                output["stages"]["deliverables"].append({"type": d, "error": str(e)})
                print(json.dumps({"stage": "deliverable", "status": "failed", "type": d, "error": str(e)}), file=sys.stderr)

    json.dump(output, sys.stdout, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="YouTube Research Pipeline")
    parser.add_argument("topic", help="Research topic or YouTube URL")
    parser.add_argument("--urls", nargs="*", default=None, help="Additional YouTube URLs to add directly (skips search)")
    parser.add_argument("--search-count", type=int, default=20, help="Number of YouTube results to fetch (default: 20)")
    parser.add_argument("--months", type=int, default=6, help="Filter to videos from last N months (default: 6)")
    parser.add_argument("--min-videos", type=int, default=5, help="Minimum videos to select (default: 5)")
    parser.add_argument("--max-videos", type=int, default=8, help="Maximum videos to select (default: 8)")
    parser.add_argument("--deliverables", nargs="*", choices=["podcast", "slides", "report", "video", "mindmap"],
                        help="Deliverables to generate after analysis")
    parser.add_argument("--output-dir", default="./yt-research-output", help="Output directory for deliverables")
    args = parser.parse_args()

    try:
        asyncio.run(async_main(args))
    except Exception as e:
        json.dump({"error": str(e)}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
