from __future__ import annotations

import argparse
import datetime as dt
import textwrap
from pathlib import Path
from typing import Iterable, List, Sequence

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_YOUTUBE_RAW = ROOT / "data" / "raw" / "youtube_comments_raw.csv"
DEFAULT_YOUTUBE_CLEAN = ROOT / "data" / "clean" / "comments_clean.csv"
DEFAULT_YOUTUBE_SOURCE_SUMMARY = ROOT / "outputs" / "tables" / "crawl_source_summary.csv"
DEFAULT_YOUTUBE_QUALITY_SUMMARY = ROOT / "outputs" / "tables" / "crawl_quality_summary.csv"
DEFAULT_YOUTUBE_LOG = ROOT / "outputs" / "logs" / "crawl_youtube_comments.log"

DEFAULT_REDDIT_RAW = ROOT / "data" / "raw" / "reddit_comments_raw.csv"
DEFAULT_REDDIT_CLEAN = ROOT / "data" / "clean" / "reddit_comments_clean.csv"
DEFAULT_REDDIT_QUALITY_SUMMARY = ROOT / "outputs" / "tables" / "reddit_quality_summary.csv"
DEFAULT_REDDIT_SUBREDDIT_SUMMARY = ROOT / "outputs" / "tables" / "reddit_subreddit_summary.csv"
DEFAULT_REDDIT_QUERY_SUMMARY = ROOT / "outputs" / "tables" / "reddit_query_summary.csv"
DEFAULT_REDDIT_LOG = ROOT / "outputs" / "logs" / "crawl_reddit_comments.log"

DEFAULT_OUTPUT = ROOT / "outputs" / "reports" / "laporan_crawling_data.pdf"

MONTHS_ID = {
    1: "Januari",
    2: "Februari",
    3: "Maret",
    4: "April",
    5: "Mei",
    6: "Juni",
    7: "Juli",
    8: "Agustus",
    9: "September",
    10: "Oktober",
    11: "November",
    12: "Desember",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def get_metric(summary: pd.DataFrame, metric: str, default: object = 0) -> object:
    if summary.empty or "metric" not in summary.columns or "value" not in summary.columns:
        return default
    row = summary.loc[summary["metric"] == metric, "value"]
    if row.empty:
        return default
    return row.iloc[0]


def metric_int(summary: pd.DataFrame, metric: str, default: int = 0) -> int:
    value = get_metric(summary, metric, default)
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def count_rows(df: pd.DataFrame) -> int:
    return 0 if df.empty else len(df)


def nunique(df: pd.DataFrame, column: str) -> int:
    if df.empty or column not in df.columns:
        return 0
    return int(df[column].nunique())


def wrap(value: object, width: int, max_lines: int = 2) -> str:
    text = str(value or "").replace("\n", " ").strip()
    return "\n".join(textwrap.wrap(text, width=width, max_lines=max_lines, placeholder="..."))


def format_int(value: object) -> str:
    try:
        return f"{int(float(value)):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(value)


def add_text_page(pdf: PdfPages, title: str, lines: Iterable[str]) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.patch.set_facecolor("white")
    fig.text(0.08, 0.94, title, fontsize=18, weight="bold", color="#111827")

    y = 0.9
    for line in lines:
        if y < 0.06:
            break
        if line == "":
            y -= 0.025
            continue
        if line.startswith("## "):
            y -= 0.012
            fig.text(0.08, y, line[3:], fontsize=12, weight="bold", color="#111827")
            y -= 0.028
            continue
        wrapped = "\n".join(textwrap.wrap(str(line), width=94, replace_whitespace=False)) or str(line)
        fig.text(0.1, y, wrapped, fontsize=9.7, color="#1f2937", va="top")
        y -= 0.033 + (wrapped.count("\n") * 0.023)

    pdf.savefig(fig)
    plt.close(fig)


def add_table_page(
    pdf: PdfPages,
    title: str,
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    col_widths: Sequence[float],
    footer: str,
    font_size: float = 7.6,
) -> None:
    fig, ax = plt.subplots(figsize=(11.69, 8.27))
    fig.patch.set_facecolor("white")
    ax.axis("off")
    ax.set_title(title, fontsize=15, weight="bold", loc="left", pad=16)

    table = ax.table(
        cellText=rows,
        colLabels=headers,
        colWidths=col_widths,
        loc="upper left",
        cellLoc="left",
        bbox=[0, 0.06, 1, 0.86],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(font_size)
    table.scale(1, 1.5)

    for (row, _col), cell in table.get_celld().items():
        cell.set_edgecolor("#d1d5db")
        cell.set_linewidth(0.4)
        if row == 0:
            cell.set_facecolor("#111827")
            cell.get_text().set_color("white")
            cell.get_text().set_weight("bold")
        elif row % 2 == 0:
            cell.set_facecolor("#f9fafb")

    fig.text(0.02, 0.02, footer, fontsize=8, color="#4b5563")
    pdf.savefig(fig)
    plt.close(fig)


def latest_log_events(log_path: Path, limit: int = 5) -> List[str]:
    if not log_path.exists():
        return []
    lines = [line.strip() for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    events = []
    for line in lines:
        if "[start]" in line or "[resume]" in line or "[finish]" in line:
            events.append(line.replace(str(ROOT) + "/", ""))
    return events[-limit:]


def youtube_source_rows(source_summary: pd.DataFrame, limit: int = 18) -> List[List[object]]:
    if source_summary.empty:
        return []
    data = source_summary.sort_values("comment_rows", ascending=False).head(limit).reset_index(drop=True)
    rows: List[List[object]] = []
    for index, row in data.iterrows():
        rows.append(
            [
                index + 1,
                format_int(row["comment_rows"]),
                row["video_id"],
                wrap(row["channel_title"], 20),
                wrap(row["source_keyword"], 24),
                wrap(row["video_title"], 48),
            ]
        )
    return rows


def reddit_subreddit_rows(summary: pd.DataFrame, limit: int = 25) -> List[List[object]]:
    if summary.empty:
        return []
    rows: List[List[object]] = []
    for index, row in summary.head(limit).iterrows():
        rows.append([index + 1, wrap(row["subreddit"], 32), format_int(row["clean_rows"])])
    return rows


def reddit_query_rows(summary: pd.DataFrame, limit: int = 20) -> List[List[object]]:
    if summary.empty:
        return []
    rows: List[List[object]] = []
    for index, row in summary.head(limit).iterrows():
        rows.append([index + 1, wrap(row["source_keyword"], 42), format_int(row["clean_rows"])])
    return rows


def build_report(args: argparse.Namespace) -> Path:
    youtube_raw = read_csv(args.youtube_raw)
    youtube_clean = read_csv(args.youtube_clean)
    youtube_source_summary = read_csv(args.youtube_source_summary)
    youtube_quality = read_csv(args.youtube_quality_summary)

    reddit_raw = read_csv(args.reddit_raw)
    reddit_clean = read_csv(args.reddit_clean)
    reddit_quality = read_csv(args.reddit_quality_summary)
    reddit_subreddit_summary = read_csv(args.reddit_subreddit_summary)
    reddit_query_summary = read_csv(args.reddit_query_summary)

    yt_raw_rows = metric_int(youtube_quality, "raw_rows", count_rows(youtube_raw))
    yt_clean_rows = metric_int(youtube_quality, "clean_rows", count_rows(youtube_clean))
    yt_raw_sources = metric_int(youtube_quality, "raw_video_sources", nunique(youtube_raw, "video_id"))
    yt_clean_sources = metric_int(youtube_quality, "clean_video_sources", nunique(youtube_clean, "video_id"))
    yt_removed = metric_int(youtube_quality, "removed_during_cleaning", yt_raw_rows - yt_clean_rows)

    reddit_raw_rows = metric_int(reddit_quality, "raw_rows", count_rows(reddit_raw))
    reddit_valid_before_cap = metric_int(reddit_quality, "valid_rows_before_target_cap", count_rows(reddit_clean))
    reddit_clean_rows = metric_int(reddit_quality, "clean_rows", count_rows(reddit_clean))
    reddit_subreddits = metric_int(reddit_quality, "clean_subreddits", nunique(reddit_clean, "subreddit"))
    reddit_queries = metric_int(reddit_quality, "clean_source_queries", nunique(reddit_clean, "source_keyword"))
    reddit_removed_or_capped = metric_int(reddit_quality, "removed_or_capped_total", reddit_raw_rows - reddit_clean_rows)

    total_raw = yt_raw_rows + reddit_raw_rows
    total_clean = yt_clean_rows + reddit_clean_rows
    minimum = metric_int(youtube_quality, "minimum_required_clean_rows", 25_000)
    surplus = total_clean - minimum

    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)

    now = dt.datetime.now()
    generated_at = f"{now.day:02d} {MONTHS_ID[now.month]} {now.year} {now:%H:%M}"

    with PdfPages(output) as pdf:
        add_text_page(
            pdf,
            "Laporan Crawling Data Opini AI",
            [
                f"Dibuat: {generated_at} WITA",
                "Tujuan data: bahan clustering opini publik tentang AI/ChatGPT dan risiko pekerjaan menggunakan K-Means.",
                "",
                "## Hasil Utama Terbaru",
                f"1. Total raw terkumpul: {format_int(total_raw)} data.",
                f"2. Total data bersih tersedia: {format_int(total_clean)} data.",
                f"3. Target minimal bersih dari blueprint: {format_int(minimum)} data.",
                f"4. Posisi saat ini: surplus {format_int(surplus)} data bersih dari target minimal.",
                f"5. Platform yang berhasil digunakan: YouTube dan Reddit.",
                "",
                "## Komposisi Platform",
                f"1. YouTube raw: {format_int(yt_raw_rows)} komentar dari {format_int(yt_raw_sources)} video.",
                f"2. YouTube clean: {format_int(yt_clean_rows)} komentar valid dari {format_int(yt_clean_sources)} video.",
                f"3. Reddit raw: {format_int(reddit_raw_rows)} komentar.",
                f"4. Reddit valid sebelum target cap: {format_int(reddit_valid_before_cap)} komentar.",
                f"5. Reddit clean final: {format_int(reddit_clean_rows)} komentar dari {format_int(reddit_subreddits)} subreddit dan {format_int(reddit_queries)} query.",
                "",
                "## Keputusan Sumber",
                "YouTube tetap menjadi sumber utama karena data bersihnya sudah besar dan relevan.",
                "Reddit ditambahkan sebagai sumber opini publik tambahan dari forum diskusi.",
                "X/Twitter tidak digunakan karena API membutuhkan credits berbayar dan akun yang diuji memiliki balance 0.",
                "Berita online ditahan dulu karena karakternya bukan opini publik mentah, melainkan narasi media yang sudah diolah.",
            ],
        )

        add_text_page(
            pdf,
            "Proses dan Kualitas Data",
            [
                "## YouTube",
                "Metode: public YouTube comment downloader, karena API key YouTube tidak tersedia di environment.",
                "Topik: AI will replace jobs, ChatGPT/OpenAI, ChatGPT Indonesia, kecerdasan buatan Indonesia, serta AI menggantikan pekerjaan.",
                f"Cleaning YouTube membuang {format_int(yt_removed)} baris melalui filter teks kosong, terlalu pendek, dan duplikat.",
                "",
                "## Reddit",
                "Metode: PullPush Reddit comment archive, karena akses langsung Reddit JSON dari environment mengalami SSL/reset connection.",
                "Topik: AI replace jobs, AI taking jobs, AI layoffs, ChatGPT jobs, automation unemployment, robots replace jobs, dan variasi sejenis.",
                f"Cleaning Reddit menghasilkan {format_int(reddit_valid_before_cap)} baris valid sebelum dipotong ke target {format_int(reddit_clean_rows)} data clean.",
                f"Total data yang dibuang atau tidak dipakai setelah cap target Reddit: {format_int(reddit_removed_or_capped)} baris.",
                "",
                "## Status Analisis Berikutnya",
                "Dataset sudah cukup untuk preprocessing gabungan, TF-IDF, K-Means, Silhouette Score, Davies-Bouldin Index, Elbow/Inertia, dan interpretasi cluster.",
                "Jika laporan akhir perlu tetap 25.000 data, dataset bisa disampling dari YouTube + Reddit dengan kolom source_platform agar proporsi sumber terkontrol.",
            ],
        )

        add_text_page(
            pdf,
            "Log Crawl Terakhir dan File Output",
            [
                "## Log YouTube Terakhir",
                *(latest_log_events(args.youtube_log) or ["Log YouTube tidak ditemukan."]),
                "",
                "## Log Reddit Terakhir",
                *(latest_log_events(args.reddit_log) or ["Log Reddit tidak ditemukan."]),
                "",
                "## File Dataset",
                "YouTube raw: data/raw/youtube_comments_raw.csv",
                "YouTube clean: data/clean/comments_clean.csv",
                "Reddit raw: data/raw/reddit_comments_raw.csv",
                "Reddit clean: data/clean/reddit_comments_clean.csv",
                "",
                "## File Audit",
                "YouTube quality: outputs/tables/crawl_quality_summary.csv",
                "YouTube source: outputs/tables/crawl_source_summary.csv",
                "Reddit quality: outputs/tables/reddit_quality_summary.csv",
                "Reddit subreddit: outputs/tables/reddit_subreddit_summary.csv",
                "Reddit query: outputs/tables/reddit_query_summary.csv",
            ],
        )

        add_table_page(
            pdf,
            "Sumber Video YouTube Terbesar",
            ["No", "Komentar", "Video ID", "Channel", "Keyword", "Judul video"],
            youtube_source_rows(youtube_source_summary, limit=18),
            [0.04, 0.08, 0.11, 0.17, 0.18, 0.42],
            "Detail lengkap tersedia di outputs/tables/crawl_source_summary.csv",
        )

        add_table_page(
            pdf,
            "Subreddit Reddit Terbesar",
            ["No", "Subreddit", "Clean rows"],
            reddit_subreddit_rows(reddit_subreddit_summary, limit=25),
            [0.08, 0.62, 0.3],
            "Detail lengkap tersedia di outputs/tables/reddit_subreddit_summary.csv",
            font_size=8.4,
        )

        add_table_page(
            pdf,
            "Query Reddit Terbesar",
            ["No", "Query", "Clean rows"],
            reddit_query_rows(reddit_query_summary, limit=20),
            [0.08, 0.62, 0.3],
            "Detail lengkap tersedia di outputs/tables/reddit_query_summary.csv",
            font_size=8.4,
        )

    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a PDF report for YouTube and Reddit crawling results.")
    parser.add_argument("--youtube-raw", type=Path, default=DEFAULT_YOUTUBE_RAW)
    parser.add_argument("--youtube-clean", type=Path, default=DEFAULT_YOUTUBE_CLEAN)
    parser.add_argument("--youtube-source-summary", type=Path, default=DEFAULT_YOUTUBE_SOURCE_SUMMARY)
    parser.add_argument("--youtube-quality-summary", type=Path, default=DEFAULT_YOUTUBE_QUALITY_SUMMARY)
    parser.add_argument("--youtube-log", type=Path, default=DEFAULT_YOUTUBE_LOG)
    parser.add_argument("--reddit-raw", type=Path, default=DEFAULT_REDDIT_RAW)
    parser.add_argument("--reddit-clean", type=Path, default=DEFAULT_REDDIT_CLEAN)
    parser.add_argument("--reddit-quality-summary", type=Path, default=DEFAULT_REDDIT_QUALITY_SUMMARY)
    parser.add_argument("--reddit-subreddit-summary", type=Path, default=DEFAULT_REDDIT_SUBREDDIT_SUMMARY)
    parser.add_argument("--reddit-query-summary", type=Path, default=DEFAULT_REDDIT_QUERY_SUMMARY)
    parser.add_argument("--reddit-log", type=Path, default=DEFAULT_REDDIT_LOG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    output = build_report(args)
    print(f"report={output}")


if __name__ == "__main__":
    main()
