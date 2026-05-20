from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import time
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set
from urllib import error, parse, request

from tqdm import tqdm


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUERIES = ROOT / "data" / "reddit_search_queries.txt"
DEFAULT_OUTPUT = ROOT / "data" / "raw" / "reddit_comments_raw.csv"
DEFAULT_LOG = ROOT / "outputs" / "logs" / "crawl_reddit_comments.log"
DEFAULT_STATE = ROOT / "outputs" / "logs" / "crawl_reddit_comments_state.json"

PULLPUSH_COMMENTS_URL = "https://api.pullpush.io/reddit/search/comment/"
USER_AGENT = "DataMiningTugasAkhir/0.1 by ImamHudzaifah"

FIELDS = [
    "comment_id",
    "source_platform",
    "subreddit",
    "reddit_permalink",
    "link_id",
    "parent_id",
    "created_at",
    "created_utc",
    "score",
    "author_hash",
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


def read_queries(path: Path) -> List[str]:
    if not path.exists():
        raise FileNotFoundError(f"Query file not found: {path}")
    queries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if text and not text.startswith("#"):
            queries.append(text)
    if not queries:
        raise ValueError(f"No usable queries in {path}")
    return queries


def load_state(path: Path) -> Dict[str, Dict[str, int]]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def save_state(path: Path, state: Dict[str, Dict[str, int]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def ensure_output(path: Path) -> Set[str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with path.open("w", encoding="utf-8", newline="") as fp:
            csv.DictWriter(fp, fieldnames=FIELDS).writeheader()
        return set()

    seen: Set[str] = set()
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            comment_id = row.get("comment_id")
            if comment_id:
                seen.add(comment_id)
    return seen


def count_existing_rows(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8", newline="") as fp:
        return sum(1 for _ in csv.DictReader(fp))


def append_rows(path: Path, rows: List[Dict[str, object]]) -> None:
    if not rows:
        return
    with path.open("a", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=FIELDS)
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in FIELDS})


def normalize_int(value: object) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def iso_from_utc(value: object) -> str:
    try:
        timestamp = float(value)
    except (TypeError, ValueError):
        return ""
    return dt.datetime.fromtimestamp(timestamp, tz=dt.timezone.utc).isoformat()


def author_hash(value: object) -> str:
    text = str(value or "").strip()
    if not text or text in {"[deleted]", "AutoModerator"}:
        return ""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def usable_body(value: object) -> bool:
    text = str(value or "").strip()
    if not text:
        return False
    lowered = text.lower()
    if lowered in {"[deleted]", "[removed]", "deleted", "removed"}:
        return False
    if len(text) < 20:
        return False
    return True


def fetch_json(url: str, retries: int, base_sleep: float) -> Dict[str, object]:
    req = request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries + 1):
        try:
            with request.urlopen(req, timeout=45) as res:
                return json.loads(res.read().decode("utf-8"))
        except error.HTTPError as exc:
            if exc.code in {429, 500, 502, 503, 504} and attempt < retries:
                time.sleep(base_sleep * (attempt + 2))
                continue
            raise
        except error.URLError:
            if attempt < retries:
                time.sleep(base_sleep * (attempt + 2))
                continue
            raise
    return {}


def build_url(query: str, page_size: int, before: Optional[int]) -> str:
    params = {
        "q": query,
        "size": str(page_size),
        "sort": "desc",
        "sort_type": "created_utc",
    }
    if before:
        params["before"] = str(before)
    return PULLPUSH_COMMENTS_URL + "?" + parse.urlencode(params)


def rows_from_payload(payload: Dict[str, object], query: str, seen_ids: Set[str]) -> Iterable[Dict[str, object]]:
    for item in payload.get("data", []) or []:
        if not isinstance(item, dict):
            continue
        comment_id = str(item.get("id") or "").strip()
        body = str(item.get("body") or "").strip()
        if not comment_id or comment_id in seen_ids or not usable_body(body):
            continue

        permalink = str(item.get("permalink") or "").strip()
        if permalink.startswith("/"):
            permalink = "https://www.reddit.com" + permalink

        yield {
            "comment_id": comment_id,
            "source_platform": "reddit",
            "subreddit": item.get("subreddit", ""),
            "reddit_permalink": permalink,
            "link_id": item.get("link_id", ""),
            "parent_id": item.get("parent_id", ""),
            "created_at": iso_from_utc(item.get("created_utc")),
            "created_utc": item.get("created_utc", ""),
            "score": normalize_int(item.get("score")),
            "author_hash": author_hash(item.get("author")),
            "text_original": body,
            "source_keyword": query,
            "crawl_method": "pullpush-reddit-comment-search",
            "collected_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect Reddit comments about AI and job-risk opinions.")
    parser.add_argument("--queries", type=Path, default=DEFAULT_QUERIES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--target-raw", type=int, default=25_000)
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--sleep", type=float, default=0.35)
    parser.add_argument("--retries", type=int, default=4)
    parser.add_argument("--max-empty-pages", type=int, default=4)
    args = parser.parse_args()

    queries = read_queries(args.queries)
    seen_ids = ensure_output(args.output)
    current_count = count_existing_rows(args.output)
    state = load_state(args.state)

    log(
        f"[start] method=pullpush-comment-search queries={len(queries)} "
        f"target_raw={args.target_raw} existing_rows={current_count} output={args.output}",
        args.log,
    )

    progress = tqdm(total=args.target_raw, initial=min(current_count, args.target_raw), unit="comments")
    total_new = 0

    try:
        while current_count < args.target_raw:
            made_progress = False
            for query in queries:
                if current_count >= args.target_raw:
                    break

                query_state = state.setdefault(query, {})
                before = query_state.get("before")
                empty_pages = query_state.get("empty_pages", 0)
                if empty_pages >= args.max_empty_pages:
                    continue

                url = build_url(query, args.page_size, before)
                payload = fetch_json(url, retries=args.retries, base_sleep=args.sleep)
                items = payload.get("data", []) or []

                rows = []
                min_created: Optional[int] = None
                for item in items:
                    if isinstance(item, dict):
                        created = normalize_int(item.get("created_utc"))
                        if created:
                            min_created = created if min_created is None else min(min_created, created)
                for row in rows_from_payload(payload, query, seen_ids):
                    if current_count + len(rows) >= args.target_raw:
                        break
                    seen_ids.add(str(row["comment_id"]))
                    rows.append(row)

                append_rows(args.output, rows)
                if rows:
                    made_progress = True
                    total_new += len(rows)
                    current_count += len(rows)
                    progress.update(len(rows))

                if min_created:
                    query_state["before"] = max(0, min_created - 1)
                query_state["empty_pages"] = 0 if rows else empty_pages + 1
                query_state["last_seen_items"] = len(items)
                query_state["last_new_rows"] = len(rows)
                save_state(args.state, state)

                log(
                    f"[page] query={query!r} items={len(items)} new_rows={len(rows)} "
                    f"total_rows={current_count} before={query_state.get('before')} "
                    f"empty_pages={query_state.get('empty_pages')}",
                    args.log,
                )
                time.sleep(args.sleep)

            if not made_progress:
                log("[stop] no_progress_across_queries=true", args.log)
                break
    finally:
        progress.close()

    log(f"[finish] final_rows={current_count} new_rows={total_new} output={args.output}", args.log)


if __name__ == "__main__":
    main()
