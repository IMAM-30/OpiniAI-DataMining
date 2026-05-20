from __future__ import annotations

import argparse
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = ROOT / "outputs" / "reports" / "ai_opinion_cluster_explorer.html"
DEFAULT_DOCS = ROOT / "docs"
CHARTS_DIR = ROOT / "outputs" / "charts"
TABLES_DIR = ROOT / "outputs" / "tables"
CLUSTERED_DATA = ROOT / "data" / "clean" / "final_comments_25k_with_clusters.csv"

TABLE_FILES = [
    "evaluation_kmeans.csv",
    "cluster_summary.csv",
    "top_terms_per_cluster.csv",
    "representative_comments.csv",
]


class AssetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.assets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "img":
            return
        src = dict(attrs).get("src")
        if src:
            self.assets.append(src)


def reset_generated_dirs(docs_dir: Path) -> None:
    docs_dir.mkdir(parents=True, exist_ok=True)
    for path in [docs_dir / "assets", docs_dir / "index.html", docs_dir / ".nojekyll"]:
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


def copy_assets(docs_dir: Path) -> None:
    charts_target = docs_dir / "assets" / "charts"
    tables_target = docs_dir / "assets" / "tables"
    data_target = docs_dir / "assets" / "data"
    charts_target.mkdir(parents=True, exist_ok=True)
    tables_target.mkdir(parents=True, exist_ok=True)
    data_target.mkdir(parents=True, exist_ok=True)

    for chart in sorted(CHARTS_DIR.glob("*.png")):
        shutil.copy2(chart, charts_target / chart.name)

    for table_name in TABLE_FILES:
        source = TABLES_DIR / table_name
        if source.exists():
            shutil.copy2(source, tables_target / table_name)

    if CLUSTERED_DATA.exists():
        shutil.copy2(CLUSTERED_DATA, data_target / CLUSTERED_DATA.name)


def build_download_section() -> str:
    return """
    <section class="section-title">
      <div>
        <h2>File untuk GitHub Pages</h2>
        <p>Semua file ini ikut disalin ke folder <code>docs/</code>, jadi tetap bisa diakses saat halaman dipublish.</p>
      </div>
    </section>
    <section class="panel">
      <table>
        <thead><tr><th>File</th><th>Keterangan</th></tr></thead>
        <tbody>
          <tr><td><a href="assets/data/final_comments_25k_with_clusters.csv">final_comments_25k_with_clusters.csv</a></td><td>Dataset 25.000 komentar dengan label cluster.</td></tr>
          <tr><td><a href="assets/tables/cluster_summary.csv">cluster_summary.csv</a></td><td>Ringkasan jumlah data, sumber, dan top terms per cluster.</td></tr>
          <tr><td><a href="assets/tables/evaluation_kmeans.csv">evaluation_kmeans.csv</a></td><td>Evaluasi k=3 sampai k=10 dengan inertia, silhouette, dan Davies-Bouldin.</td></tr>
          <tr><td><a href="assets/tables/top_terms_per_cluster.csv">top_terms_per_cluster.csv</a></td><td>Kata/frasa dominan dari centroid setiap cluster.</td></tr>
          <tr><td><a href="assets/tables/representative_comments.csv">representative_comments.csv</a></td><td>Komentar yang paling dekat dengan centroid cluster.</td></tr>
        </tbody>
      </table>
    </section>
"""


def rewrite_report_for_pages(report_path: Path, docs_dir: Path) -> Path:
    html = report_path.read_text(encoding="utf-8")
    html = html.replace("../charts/", "assets/charts/")
    html = html.replace(
        "Dashboard HTML lokal",
        "Dashboard HTML statis",
    )

    download_section = build_download_section()
    if "File untuk GitHub Pages" not in html:
        html = html.replace("\n    <footer>", f"{download_section}\n    <footer>")

    html = re.sub(
        r"Dataset clustered:\s*<code>.*?</code>",
        'Dataset clustered: <code><a href="assets/data/final_comments_25k_with_clusters.csv">assets/data/final_comments_25k_with_clusters.csv</a></code>',
        html,
        flags=re.DOTALL,
    )

    output = docs_dir / "index.html"
    output.write_text(html, encoding="utf-8")
    return output


def write_pages_notes(docs_dir: Path) -> None:
    (docs_dir / ".nojekyll").write_text("", encoding="utf-8")
    (docs_dir / "README.md").write_text(
        """# AI Opinion Cluster Explorer

Folder ini adalah paket static site untuk GitHub Pages.

GitHub Pages setting:

1. Buka repository GitHub.
2. Masuk ke Settings > Pages.
3. Source: Deploy from a branch.
4. Branch: main.
5. Folder: /docs.
6. Save.

Halaman utama ada di `index.html`.
""",
        encoding="utf-8",
    )


def validate_pages_site(docs_dir: Path) -> list[str]:
    index = docs_dir / "index.html"
    parser = AssetParser()
    parser.feed(index.read_text(encoding="utf-8"))

    missing = []
    for src in parser.assets:
        target = docs_dir / src
        if not target.exists():
            missing.append(src)

    for required in [
        docs_dir / "assets" / "data" / CLUSTERED_DATA.name,
        docs_dir / "assets" / "tables" / "cluster_summary.csv",
        docs_dir / "assets" / "tables" / "evaluation_kmeans.csv",
    ]:
        if not required.exists():
            missing.append(str(required.relative_to(docs_dir)))
    return missing


def main() -> None:
    parser = argparse.ArgumentParser(description="Export dashboard files into docs/ for GitHub Pages.")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--docs-dir", type=Path, default=DEFAULT_DOCS)
    args = parser.parse_args()

    if not args.report.exists():
        raise FileNotFoundError(f"Report not found: {args.report}")

    reset_generated_dirs(args.docs_dir)
    copy_assets(args.docs_dir)
    index = rewrite_report_for_pages(args.report, args.docs_dir)
    write_pages_notes(args.docs_dir)
    missing = validate_pages_site(args.docs_dir)
    if missing:
        raise RuntimeError(f"Missing GitHub Pages assets: {missing}")

    print(f"pages_dir={args.docs_dir}")
    print(f"index={index}")
    print("status=ready_for_github_pages")


if __name__ == "__main__":
    main()
