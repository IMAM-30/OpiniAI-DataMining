from __future__ import annotations

import argparse
import csv
import datetime as dt
from pathlib import Path
from typing import Dict, Iterable, List

from yt_dlp import YoutubeDL


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUERIES_FILE = ROOT / "data" / "video_search_queries.txt"
DEFAULT_OUTPUT = ROOT / "data" / "video_targets.csv"


def read_queries(path: Path) -> List[str]:
    queries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            queries.append(line)
    return queries


def search_videos(query: str, limit: int) -> Iterable[Dict[str, object]]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "ignoreerrors": True,
    }
    with YoutubeDL(ydl_opts) as ydl:
        result = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
    for item in (result or {}).get("entries") or []:
        if not item or not item.get("id"):
            continue
        yield {
            "video_id": item.get("id"),
            "video_url": f"https://www.youtube.com/watch?v={item.get('id')}",
            "video_title": item.get("title") or "",
            "channel_title": item.get("channel") or item.get("uploader") or "",
            "view_count": item.get("view_count") or "",
            "comment_count": item.get("comment_count") or "",
            "duration": item.get("duration") or "",
            "upload_date": item.get("upload_date") or "",
            "source_keyword": query,
            "discovered_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }


def normalize_int(value: object) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Discover YouTube videos for AI-opinion comment crawling."
    )
    parser.add_argument("--queries-file", type=Path, default=DEFAULT_QUERIES_FILE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--per-query", type=int, default=20)
    args = parser.parse_args()

    queries = read_queries(args.queries_file)
    seen = {}
    for query in queries:
        print(f"[discover] searching: {query}")
        for row in search_videos(query, args.per_query):
            video_id = str(row["video_id"])
            existing = seen.get(video_id)
            if not existing:
                seen[video_id] = row
                continue
            if row["source_keyword"] not in str(existing["source_keyword"]).split(" | "):
                existing["source_keyword"] = f"{existing['source_keyword']} | {row['source_keyword']}"

    rows = sorted(
        seen.values(),
        key=lambda row: (normalize_int(row["comment_count"]), normalize_int(row["view_count"])),
        reverse=True,
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "video_id",
        "video_url",
        "video_title",
        "channel_title",
        "view_count",
        "comment_count",
        "duration",
        "upload_date",
        "source_keyword",
        "discovered_at",
    ]
    with args.output.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    total_comments = sum(normalize_int(row["comment_count"]) for row in rows)
    print(f"[discover] saved {len(rows)} unique videos to {args.output}")
    print(f"[discover] reported comments across targets: {total_comments:,}")


if __name__ == "__main__":
    main()

