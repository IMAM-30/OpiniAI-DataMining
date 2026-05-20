from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Iterable

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.metrics.pairwise import euclidean_distances


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "clean" / "final_comments_25k_youtube15k_reddit10k.csv"
DEFAULT_CLUSTERED = ROOT / "data" / "clean" / "final_comments_25k_with_clusters.csv"
TABLES_DIR = ROOT / "outputs" / "tables"
CHARTS_DIR = ROOT / "outputs" / "charts"
REPORTS_DIR = ROOT / "outputs" / "reports"
DEFAULT_REPORT = REPORTS_DIR / "ai_opinion_cluster_explorer.html"

RANDOM_STATE = 42

STOP_WORDS = set(ENGLISH_STOP_WORDS) | {
    "a",
    "about",
    "ada",
    "adalah",
    "agar",
    "ai",
    "akan",
    "aku",
    "all",
    "am",
    "an",
    "and",
    "apa",
    "are",
    "as",
    "atau",
    "away",
    "bang",
    "baru",
    "banyak",
    "begitu",
    "belum",
    "benar",
    "bukan",
    "be",
    "because",
    "bisa",
    "bikin",
    "better",
    "bring",
    "but",
    "by",
    "cuma",
    "dah",
    "dan",
    "can",
    "dalam",
    "dari",
    "dengan",
    "di",
    "dia",
    "did",
    "didnt",
    "does",
    "doesnt",
    "do",
    "don",
    "dont",
    "even",
    "actually",
    "for",
    "from",
    "gak",
    "ga",
    "gitu",
    "going",
    "gta",
    "gue",
    "gw",
    "have",
    "he",
    "i",
    "if",
    "isn",
    "in",
    "ini",
    "is",
    "it",
    "itu",
    "jadi",
    "juga",
    "just",
    "kalo",
    "kalau",
    "kan",
    "jadi",
    "karena",
    "kata",
    "kamu",
    "ke",
    "kok",
    "kita",
    "lah",
    "lagi",
    "lebih",
    "like",
    "lot",
    "lo",
    "lu",
    "me",
    "memang",
    "mereka",
    "maybe",
    "mungkin",
    "my",
    "need",
    "nggak",
    "nih",
    "no",
    "not",
    "nya",
    "of",
    "oh",
    "oleh",
    "on",
    "or",
    "orang",
    "pada",
    "paling",
    "people",
    "person",
    "probably",
    "pun",
    "punya",
    "really",
    "right",
    "saja",
    "sangat",
    "saya",
    "seperti",
    "si",
    "sih",
    "someone",
    "sudah",
    "so",
    "suka",
    "sure",
    "supaya",
    "that",
    "the",
    "their",
    "them",
    "they",
    "this",
    "tidak",
    "thing",
    "things",
    "think",
    "time",
    "to",
    "tuh",
    "tapi",
    "untuk",
    "was",
    "what",
    "we",
    "way",
    "will",
    "with",
    "yang",
    "ya",
    "yaitu",
    "yes",
    "year",
    "years",
    "you",
    "your",
    "use",
    "using",
    "used",
    "users",
    "video",
    "videos",
    "sam",
    "make",
    "makes",
    "making",
    "know",
    "good",
    "guy",
    "hanya",
    "jika",
    "real",
    "want",
    "doing",
    "problem",
    "lol",
    "masih",
    "buat",
    "sama",
    "sendiri",
    "semua",
}

CLUSTER_NAME_RULES = [
    (
        "AI dan Pekerjaan Kreatif",
        {
            "art",
            "artist",
            "artists",
            "creative",
            "creator",
            "creators",
            "voice",
            "actors",
            "taking",
            "jobs",
        },
    ),
    (
        "Ekonomi dan Pengangguran",
        {
            "money",
            "unemployment",
            "economy",
            "ubi",
            "income",
            "wage",
            "wages",
            "salary",
            "companies",
            "company",
            "market",
            "buy",
            "profit",
        },
    ),
    (
        "AI Menggantikan Pekerjaan",
        {
            "jobs",
            "taking",
            "replace",
            "replaced",
            "replacing",
            "replacement",
            "automation",
            "automated",
            "robots",
            "robot",
            "pekerjaan",
            "kerja",
            "menggantikan",
            "diganti",
        },
    ),
    (
        "Dampak AI pada Dunia Kerja",
        {
            "job",
            "work",
            "worker",
            "workers",
            "career",
            "careers",
            "labor",
            "labour",
            "layoff",
            "layoffs",
            "workforce",
            "task",
            "tasks",
            "profession",
            "professions",
            "karir",
            "tenaga",
        },
    ),
    (
        "AI untuk Belajar",
        {
            "learn",
            "learning",
            "school",
            "student",
            "students",
            "education",
            "teacher",
            "college",
            "university",
            "belajar",
            "sekolah",
            "kuliah",
            "mahasiswa",
            "siswa",
            "tugas",
            "pendidikan",
        },
    ),
    (
        "ChatGPT dan Platform AI",
        {
            "chatgpt",
            "openai",
            "gemini",
            "copilot",
            "claude",
            "gpt",
            "chat",
            "curhat",
            "model",
            "models",
            "tool",
            "tools",
            "app",
            "apps",
        },
    ),
    (
        "Produktivitas dan Coding",
        {
            "code",
            "coding",
            "programmer",
            "developer",
            "software",
            "productivity",
            "write",
            "writing",
            "design",
            "business",
            "aplikasi",
            "program",
            "produktif",
        },
    ),
    (
        "Risiko, Etika, dan Privasi",
        {
            "privacy",
            "data",
            "ethics",
            "ethical",
            "risk",
            "risks",
            "danger",
            "dangerous",
            "scam",
            "deepfake",
            "security",
            "privasi",
            "bahaya",
            "etika",
            "risiko",
        },
    ),
    (
        "Masa Depan Manusia dan AI",
        {
            "human",
            "humans",
            "future",
            "world",
            "society",
            "robot",
            "robots",
            "technology",
            "intelligence",
            "manusia",
            "masa",
            "depan",
            "teknologi",
        },
    ),
]


def ensure_dirs() -> None:
    for path in [TABLES_DIR, CHARTS_DIR, REPORTS_DIR, DEFAULT_CLUSTERED.parent]:
        path.mkdir(parents=True, exist_ok=True)


def parse_k_range(value: str) -> list[int]:
    if "-" in value:
        start, end = value.split("-", 1)
        return list(range(int(start), int(end) + 1))
    return [int(item.strip()) for item in value.split(",") if item.strip()]


def safe_text(value: object) -> str:
    return str(value if value is not None else "").strip()


def load_dataset(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, keep_default_na=False)
    required = {"final_id", "source_platform", "source_keyword", "text_original", "text_clean"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Input dataset missing columns: {', '.join(missing)}")

    df = df.copy()
    df["text_clean"] = df["text_clean"].map(safe_text)
    df = df[df["text_clean"].ne("")]
    df = df.drop_duplicates(subset=["text_clean"]).reset_index(drop=True)
    return df


def vectorize_text(texts: Iterable[str], max_features: int) -> tuple[TfidfVectorizer, object]:
    vectorizer = TfidfVectorizer(
        min_df=5,
        max_df=0.90,
        max_features=max_features,
        ngram_range=(1, 2),
        sublinear_tf=True,
        norm="l2",
        stop_words=list(STOP_WORDS),
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9_]{2,}\b",
    )
    matrix = vectorizer.fit_transform(texts)
    return vectorizer, matrix


def reduce_for_metrics(matrix: object, n_components: int) -> tuple[TruncatedSVD, np.ndarray]:
    max_components = max(2, min(n_components, matrix.shape[1] - 1))
    svd = TruncatedSVD(n_components=max_components, random_state=RANDOM_STATE)
    reduced = svd.fit_transform(matrix)
    return svd, reduced


def evaluate_k_values(matrix: object, reduced: np.ndarray, k_values: list[int]) -> pd.DataFrame:
    rows = []
    for k in k_values:
        model = KMeans(
            n_clusters=k,
            random_state=RANDOM_STATE,
            n_init=5,
            max_iter=300,
        )
        labels = model.fit_predict(matrix)
        sil = silhouette_score(
            matrix,
            labels,
            sample_size=min(5000, matrix.shape[0]),
            random_state=RANDOM_STATE,
        )
        dbi = davies_bouldin_score(reduced, labels)
        counts = pd.Series(labels).value_counts(normalize=True)
        rows.append(
            {
                "k": k,
                "inertia": model.inertia_,
                "silhouette_score": sil,
                "davies_bouldin_index": dbi,
                "largest_cluster_share": counts.max(),
                "smallest_cluster_share": counts.min(),
            }
        )

    evaluation = pd.DataFrame(rows)
    sil_norm = normalize_series(evaluation["silhouette_score"], higher_is_better=True)
    dbi_norm = normalize_series(evaluation["davies_bouldin_index"], higher_is_better=False)
    balance = 1 - evaluation["largest_cluster_share"]
    balance_norm = normalize_series(balance, higher_is_better=True)
    evaluation["selection_score"] = (0.55 * sil_norm) + (0.35 * dbi_norm) + (0.10 * balance_norm)
    return evaluation


def normalize_series(series: pd.Series, higher_is_better: bool) -> pd.Series:
    values = series.astype(float)
    spread = values.max() - values.min()
    if spread == 0:
        return pd.Series(np.ones(len(values)), index=series.index)
    normalized = (values - values.min()) / spread
    if not higher_is_better:
        normalized = 1 - normalized
    return normalized


def fit_final_model(matrix: object, best_k: int) -> tuple[KMeans, np.ndarray]:
    model = KMeans(
        n_clusters=best_k,
        random_state=RANDOM_STATE,
        n_init=10,
        max_iter=300,
    )
    labels = model.fit_predict(matrix)
    return model, labels


def extract_top_terms(
    model: KMeans,
    vectorizer: TfidfVectorizer,
    top_n: int,
) -> pd.DataFrame:
    terms = np.array(vectorizer.get_feature_names_out())
    rows = []
    for cluster_id, center in enumerate(model.cluster_centers_):
        top_indices = center.argsort()[::-1][:top_n]
        for rank, idx in enumerate(top_indices, start=1):
            rows.append(
                {
                    "cluster": cluster_id,
                    "rank": rank,
                    "term": terms[idx],
                    "weight": center[idx],
                }
            )
    return pd.DataFrame(rows)


def infer_cluster_names(top_terms: pd.DataFrame) -> dict[int, str]:
    names: dict[int, str] = {}
    for cluster_id, group in top_terms.groupby("cluster"):
        tokens = set()
        for term in group.head(20)["term"]:
            tokens.update(str(term).lower().split())
        scores = []
        for name, keywords in CLUSTER_NAME_RULES:
            scores.append((len(tokens & keywords), name))
        best_score, best_name = max(scores, key=lambda item: item[0])
        names[int(cluster_id)] = best_name if best_score > 0 else "Tema Opini Campuran"

    used: dict[str, int] = {}
    for cluster_id in sorted(names):
        base = names[cluster_id]
        used[base] = used.get(base, 0) + 1
        if used[base] > 1:
            top_three = (
                top_terms[top_terms["cluster"].eq(cluster_id)]
                .sort_values("rank")
                .head(3)["term"]
                .tolist()
            )
            names[cluster_id] = f"{base}: {', '.join(top_three)}"
    return names


def representative_comments(
    df: pd.DataFrame,
    matrix: object,
    model: KMeans,
    labels: np.ndarray,
    cluster_names: dict[int, str],
    per_cluster: int,
) -> pd.DataFrame:
    rows = []
    for cluster_id in sorted(set(labels)):
        indices = np.where(labels == cluster_id)[0]
        distances = euclidean_distances(matrix[indices], model.cluster_centers_[cluster_id].reshape(1, -1)).ravel()
        nearest_positions = np.argsort(distances)[:per_cluster]
        for rank, pos in enumerate(nearest_positions, start=1):
            row = df.iloc[indices[pos]]
            rows.append(
                {
                    "cluster": int(cluster_id),
                    "cluster_name": cluster_names[int(cluster_id)],
                    "rank": rank,
                    "final_id": row["final_id"],
                    "source_platform": row["source_platform"],
                    "source_keyword": row["source_keyword"],
                    "distance_to_centroid": distances[pos],
                    "text_original": row["text_original"],
                    "text_clean": row["text_clean"],
                }
            )
    return pd.DataFrame(rows)


def build_cluster_summary(
    df: pd.DataFrame,
    top_terms: pd.DataFrame,
    cluster_names: dict[int, str],
) -> pd.DataFrame:
    rows = []
    total = len(df)
    for cluster_id in sorted(df["cluster"].unique()):
        cluster_df = df[df["cluster"].eq(cluster_id)]
        platform_counts = cluster_df["source_platform"].value_counts().to_dict()
        terms = (
            top_terms[top_terms["cluster"].eq(cluster_id)]
            .sort_values("rank")
            .head(10)["term"]
            .tolist()
        )
        rows.append(
            {
                "cluster": int(cluster_id),
                "cluster_name": cluster_names[int(cluster_id)],
                "total_comments": len(cluster_df),
                "share_percent": round(len(cluster_df) / total * 100, 2),
                "youtube_comments": int(platform_counts.get("youtube", 0)),
                "reddit_comments": int(platform_counts.get("reddit", 0)),
                "top_terms": ", ".join(terms),
            }
        )
    return pd.DataFrame(rows)


def save_evaluation_charts(evaluation: pd.DataFrame) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(evaluation["k"], evaluation["inertia"], marker="o", color="#2563eb", linewidth=2)
    ax.set_title("Elbow Plot K-Means")
    ax.set_xlabel("Jumlah Cluster (k)")
    ax.set_ylabel("Inertia")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "elbow_plot.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(evaluation["k"], evaluation["silhouette_score"], marker="o", color="#059669", linewidth=2)
    ax.set_title("Silhouette Score per k")
    ax.set_xlabel("Jumlah Cluster (k)")
    ax.set_ylabel("Silhouette Score")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "silhouette_by_k.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(evaluation["k"], evaluation["davies_bouldin_index"], marker="o", color="#dc2626", linewidth=2)
    ax.set_title("Davies-Bouldin Index per k")
    ax.set_xlabel("Jumlah Cluster (k)")
    ax.set_ylabel("Davies-Bouldin Index")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "davies_bouldin_by_k.png", dpi=180)
    plt.close(fig)


def save_cluster_charts(
    df: pd.DataFrame,
    summary: pd.DataFrame,
    top_terms: pd.DataFrame,
    scatter_points: np.ndarray,
) -> None:
    colors = ["#2563eb", "#059669", "#f59e0b", "#dc2626", "#7c3aed", "#0891b2", "#db2777", "#65a30d"]

    fig, ax = plt.subplots(figsize=(9, 5))
    plot_summary = summary.sort_values("cluster")
    ax.bar(
        plot_summary["cluster"].astype(str),
        plot_summary["total_comments"],
        color=[colors[int(c) % len(colors)] for c in plot_summary["cluster"]],
    )
    ax.set_title("Distribusi Komentar per Cluster")
    ax.set_xlabel("Cluster")
    ax.set_ylabel("Jumlah Komentar")
    for idx, row in plot_summary.iterrows():
        ax.text(str(row["cluster"]), row["total_comments"], str(row["total_comments"]), ha="center", va="bottom")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "cluster_distribution.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 6))
    sample_df = df.copy()
    if len(sample_df) > 8000:
        sample_df = sample_df.sample(8000, random_state=RANDOM_STATE)
    point_subset = scatter_points[sample_df.index]
    for cluster_id in sorted(sample_df["cluster"].unique()):
        mask = sample_df["cluster"].eq(cluster_id).to_numpy()
        ax.scatter(
            point_subset[mask, 0],
            point_subset[mask, 1],
            s=8,
            alpha=0.55,
            color=colors[int(cluster_id) % len(colors)],
            label=f"Cluster {cluster_id}",
        )
    ax.set_title("Peta Opini AI 2D (TruncatedSVD)")
    ax.set_xlabel("Dimensi opini 1")
    ax.set_ylabel("Dimensi opini 2")
    ax.legend(markerscale=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "scatter_svd_cluster.png", dpi=180)
    plt.close(fig)

    for cluster_id in sorted(df["cluster"].unique()):
        terms = (
            top_terms[top_terms["cluster"].eq(cluster_id)]
            .sort_values("rank")
            .head(12)
            .sort_values("weight")
        )
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh(terms["term"], terms["weight"], color=colors[int(cluster_id) % len(colors)])
        ax.set_title(f"Top Terms Cluster {cluster_id}")
        ax.set_xlabel("Bobot centroid")
        fig.tight_layout()
        fig.savefig(CHARTS_DIR / f"top_terms_cluster_{cluster_id}.png", dpi=180)
        plt.close(fig)


def image_tag(filename: str, alt: str) -> str:
    return f'<img src="../charts/{filename}" alt="{html.escape(alt)}" loading="lazy">'


def write_dashboard(
    report_path: Path,
    df: pd.DataFrame,
    evaluation: pd.DataFrame,
    summary: pd.DataFrame,
    top_terms: pd.DataFrame,
    reps: pd.DataFrame,
    best_k: int,
    clustered_path: Path,
) -> None:
    best_row = evaluation[evaluation["k"].eq(best_k)].iloc[0]
    platform_counts = df["source_platform"].value_counts().to_dict()

    summary_cards = "\n".join(
        f"""
        <article class="cluster-card">
          <div class="cluster-k">Cluster {int(row.cluster)}</div>
          <h3>{html.escape(row.cluster_name)}</h3>
          <p class="metric">{int(row.total_comments):,} komentar <span>{row.share_percent:.2f}%</span></p>
          <p class="source-mix">YouTube {int(row.youtube_comments):,} | Reddit {int(row.reddit_comments):,}</p>
          <p class="terms">{html.escape(row.top_terms)}</p>
        </article>
        """
        for row in summary.itertuples()
    )

    eval_rows = "\n".join(
        f"""
        <tr class="{ 'selected' if int(row.k) == best_k else '' }">
          <td>{int(row.k)}</td>
          <td>{row.inertia:,.2f}</td>
          <td>{row.silhouette_score:.4f}</td>
          <td>{row.davies_bouldin_index:.4f}</td>
          <td>{row.selection_score:.4f}</td>
        </tr>
        """
        for row in evaluation.itertuples()
    )

    rep_blocks = []
    for cluster_id, group in reps.groupby("cluster"):
        cluster_name = group.iloc[0]["cluster_name"]
        items = "\n".join(
            f"""
            <li>
              <span>{html.escape(row.source_platform)} | {html.escape(row.source_keyword)}</span>
              {html.escape(str(row.text_original)[:380])}
            </li>
            """
            for row in group.head(3).itertuples()
        )
        rep_blocks.append(
            f"""
            <section class="rep-card">
              <h3>Cluster {int(cluster_id)} - {html.escape(cluster_name)}</h3>
              <ol>{items}</ol>
            </section>
            """
        )

    top_terms_grid = "\n".join(
        f"""
        <figure>
          {image_tag(f"top_terms_cluster_{int(row.cluster)}.png", f"Top terms cluster {int(row.cluster)}")}
          <figcaption>Cluster {int(row.cluster)} - {html.escape(row.cluster_name)}</figcaption>
        </figure>
        """
        for row in summary.itertuples()
    )

    payload = {
        "total_rows": int(len(df)),
        "youtube_rows": int(platform_counts.get("youtube", 0)),
        "reddit_rows": int(platform_counts.get("reddit", 0)),
        "best_k": int(best_k),
        "silhouette_score": round(float(best_row["silhouette_score"]), 4),
        "davies_bouldin_index": round(float(best_row["davies_bouldin_index"]), 4),
    }

    html_doc = f"""<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>AI Opinion Cluster Explorer</title>
  <style>
    :root {{
      color-scheme: light;
      --ink: #162033;
      --muted: #607086;
      --line: #d9e1ea;
      --panel: #ffffff;
      --soft: #f5f7fb;
      --blue: #2563eb;
      --green: #059669;
      --amber: #d97706;
      --red: #dc2626;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #eef3f8;
      color: var(--ink);
    }}
    header {{
      padding: 34px 28px 22px;
      background: linear-gradient(135deg, #10233f 0%, #1e5aa7 58%, #11a37f 100%);
      color: white;
    }}
    header .wrap, main {{ max-width: 1180px; margin: 0 auto; }}
    .eyebrow {{ text-transform: uppercase; letter-spacing: .12em; font-size: 12px; opacity: .85; }}
    h1 {{ margin: 8px 0 8px; font-size: clamp(30px, 4vw, 54px); line-height: 1.02; }}
    header p {{ margin: 0; max-width: 760px; color: #d9ecff; font-size: 16px; }}
    main {{ padding: 22px 20px 46px; }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(5, minmax(150px, 1fr));
      gap: 12px;
      margin-top: -42px;
      margin-bottom: 22px;
    }}
    .metric-card, .panel, .cluster-card, .rep-card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: 0 10px 25px rgba(28, 43, 64, .08);
    }}
    .metric-card {{ padding: 16px; }}
    .metric-card span {{ display: block; color: var(--muted); font-size: 12px; }}
    .metric-card strong {{ display: block; margin-top: 5px; font-size: 26px; }}
    .section-title {{ margin: 26px 0 12px; display: flex; justify-content: space-between; gap: 16px; align-items: end; }}
    .section-title h2 {{ margin: 0; font-size: 22px; }}
    .section-title p {{ margin: 0; color: var(--muted); max-width: 620px; }}
    .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
    .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
    .panel {{ padding: 14px; overflow: hidden; }}
    img {{ display: block; width: 100%; height: auto; border-radius: 6px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--line); text-align: left; }}
    th {{ color: var(--muted); font-weight: 700; background: var(--soft); }}
    tr.selected td {{ background: #eaf3ff; color: #0f3c8a; font-weight: 700; }}
    .cluster-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
    .cluster-card {{ padding: 16px; }}
    .cluster-k {{ color: var(--blue); font-size: 12px; font-weight: 800; text-transform: uppercase; letter-spacing: .08em; }}
    .cluster-card h3 {{ margin: 7px 0 8px; font-size: 18px; }}
    .metric {{ font-size: 20px; font-weight: 800; margin: 0; }}
    .metric span {{ color: var(--muted); font-size: 13px; font-weight: 600; }}
    .source-mix, .terms {{ color: var(--muted); }}
    .terms {{ font-size: 13px; line-height: 1.5; }}
    figure {{ margin: 0; background: white; border: 1px solid var(--line); border-radius: 8px; padding: 10px; }}
    figcaption {{ margin-top: 8px; color: var(--muted); font-size: 13px; }}
    .rep-card {{ padding: 16px; }}
    .rep-card h3 {{ margin: 0 0 10px; }}
    .rep-card ol {{ margin: 0; padding-left: 22px; }}
    .rep-card li {{ margin: 0 0 10px; line-height: 1.45; }}
    .rep-card span {{ display: block; color: var(--green); font-size: 12px; font-weight: 800; margin-bottom: 3px; }}
    footer {{ color: var(--muted); margin-top: 28px; font-size: 13px; }}
    code {{ background: #e7edf5; padding: 2px 5px; border-radius: 4px; }}
    @media (max-width: 900px) {{
      .metrics, .grid-2, .grid-3, .cluster-grid {{ grid-template-columns: 1fr; }}
      .metrics {{ margin-top: 14px; }}
      header {{ padding-inline: 20px; }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="wrap">
      <div class="eyebrow">Data Mining Final Project</div>
      <h1>AI Opinion Cluster Explorer</h1>
      <p>Sistem sederhana untuk mengelompokkan opini publik tentang Artificial Intelligence memakai TF-IDF dan K-Means. Fokusnya clustering, bukan klasifikasi sentimen.</p>
    </div>
  </header>
  <main>
    <section class="metrics">
      <div class="metric-card"><span>Total Data</span><strong>{len(df):,}</strong></div>
      <div class="metric-card"><span>YouTube</span><strong>{platform_counts.get("youtube", 0):,}</strong></div>
      <div class="metric-card"><span>Reddit</span><strong>{platform_counts.get("reddit", 0):,}</strong></div>
      <div class="metric-card"><span>Cluster Terpilih</span><strong>k={best_k}</strong></div>
      <div class="metric-card"><span>Silhouette</span><strong>{best_row["silhouette_score"]:.3f}</strong></div>
    </section>

    <section class="section-title">
      <div>
        <h2>Peta Opini</h2>
        <p>Setiap titik adalah komentar. Warna menunjukkan cluster yang dibentuk dari kemiripan teks.</p>
      </div>
    </section>
    <section class="grid-2">
      <div class="panel">{image_tag("scatter_svd_cluster.png", "Peta opini AI")}</div>
      <div class="panel">{image_tag("cluster_distribution.png", "Distribusi cluster")}</div>
    </section>

    <section class="section-title">
      <div>
        <h2>Ringkasan Cluster</h2>
        <p>Nama cluster dibuat dari top terms dan contoh komentar representatif, sehingga tetap sesuai aturan unsupervised learning.</p>
      </div>
    </section>
    <section class="cluster-grid">{summary_cards}</section>

    <section class="section-title">
      <div>
        <h2>Evaluasi Jumlah Cluster</h2>
        <p>Nilai k dipilih dari gabungan Silhouette, Davies-Bouldin, dan keseimbangan distribusi cluster.</p>
      </div>
    </section>
    <section class="grid-3">
      <div class="panel">{image_tag("elbow_plot.png", "Elbow plot")}</div>
      <div class="panel">{image_tag("silhouette_by_k.png", "Silhouette score")}</div>
      <div class="panel">{image_tag("davies_bouldin_by_k.png", "Davies-Bouldin index")}</div>
    </section>
    <section class="panel" style="margin-top:14px">
      <table>
        <thead><tr><th>k</th><th>Inertia</th><th>Silhouette</th><th>DBI</th><th>Selection Score</th></tr></thead>
        <tbody>{eval_rows}</tbody>
      </table>
    </section>

    <section class="section-title">
      <div>
        <h2>Top Terms per Cluster</h2>
        <p>Kata/frasa dominan dari centroid K-Means untuk membantu penamaan cluster.</p>
      </div>
    </section>
    <section class="grid-3">{top_terms_grid}</section>

    <section class="section-title">
      <div>
        <h2>Komentar Representatif</h2>
        <p>Contoh komentar yang paling dekat dengan centroid tiap cluster.</p>
      </div>
    </section>
    <section class="grid-2">{''.join(rep_blocks)}</section>

    <footer>
      Dataset clustered: <code>{html.escape(str(clustered_path.relative_to(ROOT)))}</code><br>
      Metadata ringkas: <code>{html.escape(json.dumps(payload, ensure_ascii=False))}</code>
    </footer>
  </main>
</body>
</html>
"""
    report_path.write_text(html_doc, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build AI Opinion Cluster Explorer outputs.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--clustered-output", type=Path, default=DEFAULT_CLUSTERED)
    parser.add_argument("--report-output", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--k-range", default="3-10")
    parser.add_argument("--final-k", type=int, default=6)
    parser.add_argument("--max-features", type=int, default=8000)
    parser.add_argument("--svd-components", type=int, default=100)
    parser.add_argument("--top-terms", type=int, default=20)
    args = parser.parse_args()

    ensure_dirs()
    k_values = parse_k_range(args.k_range)

    print(f"load_dataset={args.input}")
    df = load_dataset(args.input)
    print(f"rows={len(df)}")

    print("vectorizing=tfidf")
    vectorizer, matrix = vectorize_text(df["text_clean"], args.max_features)
    print(f"tfidf_shape={matrix.shape[0]}x{matrix.shape[1]}")

    print("reducing=truncated_svd")
    svd, reduced = reduce_for_metrics(matrix, args.svd_components)

    print(f"evaluating_k={k_values}")
    evaluation = evaluate_k_values(matrix, reduced, k_values)
    auto_k = int(evaluation.sort_values("selection_score", ascending=False).iloc[0]["k"])
    best_k = args.final_k if args.final_k else auto_k
    if best_k not in k_values:
        raise ValueError(f"--final-k must be one of evaluated k values: {k_values}")
    evaluation["selected_for_final_model"] = evaluation["k"].eq(best_k)
    evaluation["auto_recommended"] = evaluation["k"].eq(auto_k)
    evaluation.to_csv(TABLES_DIR / "evaluation_kmeans.csv", index=False)
    print(f"auto_recommended_k={auto_k}")
    print(f"final_k={best_k}")

    print("fitting_final_model=kmeans")
    model, labels = fit_final_model(matrix, best_k)
    df["cluster"] = labels.astype(int)

    top_terms = extract_top_terms(model, vectorizer, args.top_terms)
    cluster_names = infer_cluster_names(top_terms)
    df["cluster_name"] = df["cluster"].map(cluster_names)

    reps = representative_comments(df, matrix, model, labels, cluster_names, per_cluster=5)
    summary = build_cluster_summary(df, top_terms, cluster_names)

    print("saving_outputs")
    args.clustered_output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.clustered_output, index=False)
    top_terms.to_csv(TABLES_DIR / "top_terms_per_cluster.csv", index=False)
    reps.to_csv(TABLES_DIR / "representative_comments.csv", index=False)
    summary.to_csv(TABLES_DIR / "cluster_summary.csv", index=False)

    scatter_points = svd.transform(matrix)[:, :2]
    save_evaluation_charts(evaluation)
    save_cluster_charts(df, summary, top_terms, scatter_points)
    write_dashboard(args.report_output, df, evaluation, summary, top_terms, reps, best_k, args.clustered_output)

    print(f"clustered_output={args.clustered_output}")
    print(f"dashboard={args.report_output}")
    print(f"tables_dir={TABLES_DIR}")
    print(f"charts_dir={CHARTS_DIR}")


if __name__ == "__main__":
    main()
