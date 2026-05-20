from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import re
import sys
import time
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set

import pandas as pd
from dotenv import load_dotenv
from tqdm import tqdm


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGETS = ROOT / "data" / "video_targets.csv"
DEFAULT_OUTPUT = ROOT / "data" / "raw" / "youtube_comments_raw.csv"
DEFAULT_LOG = ROOT / "outputs" / "logs" / "crawl_youtube_comments.log"

TEXT_FIELDS = [
    "comment_id",
    "video_id",
    "video_url",
    "video_title",
    "channel_title",
    "published_at",
    "published_at_source",
    "like_count",
    "reply_count",
    "text_original",
    "source_keyword",
    "crawl_method",
    "collected_at",
]


def log(message: str, path: Path) -> None:
    line = f"{dt.datetime.now().isoformat(timespec='seconds')} {message}"
    print(line)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(line + "\n")


def normalize_int(value: object) -> int:
    if value is None or pd.isna(value):
        return 0
    text = str(value).strip().replace(",", "")
    if not text or text.upper() == "NA":
        return 0
    try:
        return int(float(text))
    except ValueError:
        return 0


def normalize_vote_count(value: object) -> int:
    if value is None:
        return 0
    text = str(value).strip().lower().replace(",", "")
    if not text:
        return 0
    multiplier = 1
    if text.endswith("k"):
        multiplier = 1_000
        text = text[:-1]
    elif text.endswith("m"):
        multiplier = 1_000_000
        text = text[:-1]
    try:
        return int(float(text) * multiplier)
    except ValueError:
        return 0


def parse_timestamp(value: object) -> str:
    try:
        timestamp = float(value)
    except (TypeError, ValueError):
        return ""
    return dt.datetime.fromtimestamp(timestamp, tz=dt.timezone.utc).isoformat()


def ensure_output(path: Path) -> Set[str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with path.open("w", encoding="utf-8", newline="") as fp:
            csv.DictWriter(fp, fieldnames=TEXT_FIELDS).writeheader()
        return set()

    seen: Set[str] = set()
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            comment_id = row.get("comment_id")
            if comment_id:
                seen.add(comment_id)
    return seen


def append_rows(path: Path, rows: List[Dict[str, object]]) -> None:
    if not rows:
        return
    with path.open("a", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=TEXT_FIELDS)
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in TEXT_FIELDS})


def load_targets(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = {"video_id", "video_url", "video_title", "channel_title", "source_keyword"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {path}: {', '.join(sorted(missing))}")
    df["_comment_count_sort"] = df.get("comment_count", 0).map(normalize_int)
    df["_view_count_sort"] = df.get("view_count", 0).map(normalize_int)
    return df.sort_values(["_comment_count_sort", "_view_count_sort"], ascending=False)


def rows_from_public_downloader(target: Dict[str, object], per_video_limit: int, sleep: float) -> Iterable[Dict[str, object]]:
    from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader

    downloader = YoutubeCommentDownloader()
    comments = downloader.get_comments_from_url(
        str(target["video_url"]),
        sort_by=SORT_BY_POPULAR,
        language=None,
        sleep=sleep,
    )
    for index, comment in enumerate(comments):
        if per_video_limit and index >= per_video_limit:
            break
        published_at = parse_timestamp(comment.get("time_parsed"))
        yield {
            "comment_id": comment.get("cid") or f'{target["video_id"]}:{index}',
            "video_id": target["video_id"],
            "video_url": target["video_url"],
            "video_title": target.get("video_title", ""),
            "channel_title": target.get("channel_title", ""),
            "published_at": published_at,
            "published_at_source": comment.get("time", ""),
            "like_count": normalize_vote_count(comment.get("votes")),
            "reply_count": normalize_int(comment.get("replies")),
            "text_original": comment.get("text", ""),
            "source_keyword": target.get("source_keyword", ""),
            "crawl_method": "youtube-comment-downloader",
            "collected_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }


def rows_from_youtube_api(target: Dict[str, object], api_key: str, per_video_limit: int) -> Iterable[Dict[str, object]]:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError

    youtube = build("youtube", "v3", developerKey=api_key)
    fetched = 0
    page_token: Optional[str] = None
    while True:
        if per_video_limit and fetched >= per_video_limit:
            break
        request = youtube.commentThreads().list(
            part="snippet",
            videoId=str(target["video_id"]),
            maxResults=min(100, per_video_limit - fetched if per_video_limit else 100),
            pageToken=page_token,
            textFormat="plainText",
            order="relevance",
        )
        try:
            response = request.execute()
        except HttpError as exc:
            raise RuntimeError(f"YouTube API error for {target['video_id']}: {exc}") from exc

        for item in response.get("items", []):
            snippet = item["snippet"]["topLevelComment"]["snippet"]
            yield {
                "comment_id": item["snippet"]["topLevelComment"]["id"],
                "video_id": target["video_id"],
                "video_url": target["video_url"],
                "video_title": target.get("video_title", ""),
                "channel_title": target.get("channel_title", ""),
                "published_at": snippet.get("publishedAt", ""),
                "published_at_source": "youtube_api_publishedAt",
                "like_count": snippet.get("likeCount", 0),
                "reply_count": item["snippet"].get("totalReplyCount", 0),
                "text_original": snippet.get("textDisplay", ""),
                "source_keyword": target.get("source_keyword", ""),
                "crawl_method": "youtube-data-api-v3",
                "collected_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            }
            fetched += 1

        page_token = response.get("nextPageToken")
        if not page_token:
            break


def count_existing_rows(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8", newline="") as fp:
        return sum(1 for _ in csv.DictReader(fp))


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect public YouTube comments for AI-opinion clustering.")
    parser.add_argument("--targets", type=Path, default=DEFAULT_TARGETS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--target-raw", type=int, default=35_000)
    parser.add_argument("--per-video-limit", type=int, default=2_500)
    parser.add_argument("--flush-every", type=int, default=200)
    parser.add_argument("--sleep", type=float, default=0.08)
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    api_key = os.getenv("YOUTUBE_API_KEY", "").strip()
    method = "youtube-data-api-v3" if api_key else "youtube-comment-downloader"
    log(f"[start] method={method} target_raw={args.target_raw} output={args.output}", args.log)

    targets = load_targets(args.targets)
    seen_ids = ensure_output(args.output)
    current_count = count_existing_rows(args.output)
    log(f"[resume] existing_rows={current_count} existing_unique_ids={len(seen_ids)}", args.log)

    progress = tqdm(total=args.target_raw, initial=min(current_count, args.target_raw), unit="comments")
    total_new = 0

    try:
        for _, target_row in targets.iterrows():
            if current_count >= args.target_raw:
                break

            target = target_row.to_dict()
            video_id = str(target["video_id"])
            log(
                f"[video] start video_id={video_id} reported_comments={target.get('comment_count', '')} title={target.get('video_title', '')[:90]!r}",
                args.log,
            )
            batch: List[Dict[str, object]] = []
            video_new = 0
            try:
                if api_key:
                    rows = rows_from_youtube_api(target, api_key, args.per_video_limit)
                else:
                    rows = rows_from_public_downloader(target, args.per_video_limit, args.sleep)

                for row in rows:
                    text = str(row.get("text_original") or "").strip()
                    comment_id = str(row.get("comment_id") or "")
                    if not text or comment_id in seen_ids:
                        continue
                    seen_ids.add(comment_id)
                    batch.append(row)
                    video_new += 1
                    total_new += 1
                    progress.update(1)

                    if len(batch) >= args.flush_every:
                        current_count += len(batch)
                        append_rows(args.output, batch)
                        batch.clear()

                    if current_count + len(batch) >= args.target_raw:
                        break
            except KeyboardInterrupt:
                raise
            except Exception as exc:
                log(f"[video] error video_id={video_id} error={type(exc).__name__}: {exc}", args.log)
            finally:
                current_count += len(batch)
                append_rows(args.output, batch)
                log(f"[video] done video_id={video_id} new_rows={video_new}", args.log)
                time.sleep(max(args.sleep, 0))

    except KeyboardInterrupt:
        log("[stop] interrupted by user", args.log)
        sys.exit(130)
    finally:
        progress.close()

    final_rows = count_existing_rows(args.output)
    log(f"[finish] final_rows={final_rows} new_rows={total_new} output={args.output}", args.log)


if __name__ == "__main__":
    main()
