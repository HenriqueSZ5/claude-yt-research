#!/usr/bin/env python3
"""Search YouTube videos using yt-dlp and return structured JSON results."""

import sys
import subprocess
import argparse
import json
from datetime import datetime, timedelta

try:
    import yt_dlp
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "yt-dlp", "-q"])
    import yt_dlp


def search_videos(query, count, months):
    cutoff_date = datetime.now() - timedelta(days=months * 30)
    cutoff_str = cutoff_date.strftime("%Y%m%d")

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "ignoreerrors": True,
    }

    search_query = f"ytsearch{count * 2}:{query}"

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        result = ydl.extract_info(search_query, download=False)

    if not result or "entries" not in result:
        return []

    videos = []
    for entry in result["entries"]:
        if entry is None:
            continue
        upload_date = entry.get("upload_date", "")
        if upload_date and upload_date < cutoff_str:
            continue
        videos.append(entry)
        if len(videos) >= count:
            break

    # Enrich videos missing channel_follower_count
    needs_enrichment = [
        (i, v) for i, v in enumerate(videos)
        if v.get("channel_follower_count") is None and v.get("url") or v.get("webpage_url")
    ]

    if needs_enrichment:
        import concurrent.futures

        print(f"Enriching {len(needs_enrichment)} videos for subscriber data...", file=sys.stderr)

        def fetch_subs(item):
            idx, video = item
            url = video.get("webpage_url") or video.get("url")
            if not url:
                return idx, None
            try:
                with yt_dlp.YoutubeDL({
                    "quiet": True,
                    "no_warnings": True,
                    "skip_download": True,
                }) as ydl2:
                    info = ydl2.extract_info(url, download=False)
                    return idx, info.get("channel_follower_count")
            except Exception:
                return idx, None

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            for idx, subs in executor.map(fetch_subs, needs_enrichment):
                if subs is not None:
                    videos[idx]["channel_follower_count"] = subs

    # Build output
    output = []
    for v in videos:
        subs = v.get("channel_follower_count")
        views = v.get("view_count")
        engagement = None
        if subs and views and subs > 0:
            engagement = round(views / subs, 2)

        output.append({
            "title": v.get("title", "Unknown"),
            "channel": v.get("channel") or v.get("uploader") or "Unknown",
            "channel_follower_count": subs,
            "view_count": views,
            "duration": v.get("duration"),
            "duration_string": v.get("duration_string", ""),
            "upload_date": v.get("upload_date", ""),
            "url": v.get("webpage_url") or v.get("url") or "",
            "engagement_ratio": engagement,
        })

    return output


def main():
    parser = argparse.ArgumentParser(description="Search YouTube videos")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--count", type=int, default=20, help="Number of results")
    parser.add_argument("--months", type=int, default=6, help="Filter to last N months")
    args = parser.parse_args()

    try:
        results = search_videos(args.query, args.count, args.months)
        json.dump(results, sys.stdout, ensure_ascii=False, indent=2)
    except Exception as e:
        json.dump({"error": str(e)}, sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
