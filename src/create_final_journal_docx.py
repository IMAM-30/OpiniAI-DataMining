from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = ROOT / "Format Penulisan Tugas ANN MA23.docx"
DEFAULT_OUTPUT = ROOT / "outputs" / "reports" / "jurnal_analisis_clustering_opini_ai_kmeans.docx"

DATASET = ROOT / "data" / "clean" / "final_comments_25k_with_clusters.csv"
EVALUATION = ROOT / "outputs" / "tables" / "evaluation_kmeans.csv"
CLUSTER_SUMMARY = ROOT / "outputs" / "tables" / "cluster_summary.csv"

CHARTS = {
    "scatter": ROOT / "outputs" / "charts" / "scatter_svd_cluster.png",
    "distribution": ROOT / "outputs" / "charts" / "cluster_distribution.png",
    "elbow": ROOT / "outputs" / "charts" / "elbow_plot.png",
    "silhouette": ROOT / "outputs" / "charts" / "silhouette_by_k.png",
    "dbi": ROOT / "outputs" / "charts" / "davies_bouldin_by_k.png",
}


TITLE = "Analisis Clustering Opini Masyarakat terhadap Artificial Intelligence di Media Sosial Menggunakan K-Means"
AUTHORS = [
    ("Muhammad Ismail Haji", "ismail@gmail.com", "Penulis 1"),
    ("Muhammad Mu\u2019adz Ibda", "muaz@gmail.com", "Penulis 2"),
    ("Imam Hudzaifah", "imamhudzaifah30@gmail.com", "Penulis 3"),
]
AFFILIATION = (
    "Program Studi Ilmu Komputer, Jurusan Teknologi Produksi dan Industri, "
    "Institut Teknologi Bacharuddin Jusuf Habibie, Indonesia"
)
ACTIVE_DOC: Document | None = None


def clear_document_body(doc: Document) -> None:
    body = doc._body._element
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_text(cell, text: str, bold: bool = False, size: int = 9, color: str | None = None) -> None:
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def set_table_borders(table) -> None:
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "B7C3D0")


def style_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2)
    section.bottom_margin = Cm(2)
    clear_headers_and_footers(doc)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.0

    for style_name in ["Heading 1", "Heading 2", "Heading 3"]:
        style = doc.styles[style_name]
        style.font.name = "Times New Roman"
        style.font.bold = True
        style.font.size = Pt(10)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.space_before = Pt(10)
        style.paragraph_format.space_after = Pt(4)


def clear_story_part(part) -> None:
    element = part._element
    for child in list(element):
        element.remove(child)


def clear_headers_and_footers(doc: Document) -> None:
    for section in doc.sections:
        for part in [
            section.header,
            section.first_page_header,
            section.even_page_header,
            section.footer,
            section.first_page_footer,
            section.even_page_footer,
        ]:
            clear_story_part(part)

        header = section.header
        paragraph = header.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run("Jurnal Tugas Data Mining - Ilmu Komputer ITH")
        run.font.name = "Times New Roman"
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(80, 80, 80)


def add_title_block(doc: Document) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(TITLE)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(16)

    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    author_text = ", ".join(f"{name}{idx + 1}" for idx, (name, _, _) in enumerate(AUTHORS))
    run = paragraph.add_run(author_text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(10)

    for idx, (name, email, _) in enumerate(AUTHORS, start=1):
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(f"{idx}{AFFILIATION} ({email})")
        run.font.name = "Times New Roman"
        run.font.size = Pt(8)


def add_abstract_table(doc: Document) -> None:
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    set_table_borders(table)
    table.columns[0].width = Inches(2.0)
    table.columns[1].width = Inches(4.6)

    left = table.cell(0, 0)
    set_cell_shading(left, "EEF4FF")
    set_cell_text(
        left,
        "Article Info\n\nArticle history:\nReceived May 20, 2026\nRevised May 20, 2026\nAccepted May 20, 2026\n\n"
        "Keywords:\nArtificial Intelligence\nClustering\nK-Means\nTF-IDF\nSocial Media Opinion",
        bold=False,
        size=8,
    )

    right = table.cell(0, 1)
    set_cell_shading(right, "FFFFFF")
    abstract = (
        "This study analyzes public opinion toward Artificial Intelligence (AI) on social media using an "
        "unsupervised learning approach. A total of 25,000 cleaned public comments were used, consisting of "
        "15,000 YouTube comments and 10,000 Reddit comments related to AI, ChatGPT, job replacement, unemployment, "
        "and AI tools. Text data were cleaned, normalized, deduplicated, and transformed into numerical features "
        "using Term Frequency-Inverse Document Frequency (TF-IDF). K-Means clustering was then applied with several "
        "candidate values of k, evaluated using inertia, Silhouette Score, and Davies-Bouldin Index. The final model "
        "used six clusters to provide interpretable opinion groups. The resulting clusters indicate several dominant "
        "themes, including human-AI future concerns, economic and unemployment issues, job replacement, ChatGPT and "
        "AI platforms, and creative-work impacts. The study demonstrates that clustering can summarize large-scale "
        "public opinion without using classification labels or predictive targets."
    )
    set_cell_text(right, "ABSTRACT\n\n" + abstract, bold=False, size=9)
    doc.add_paragraph()


def add_heading(doc: Document, text: str, level: int = 1) -> None:
    paragraph = doc.add_paragraph(style=f"Heading {level}")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
    run.text = text.upper() if level == 1 else text


def add_body_paragraph(text: str) -> None:
    if ACTIVE_DOC is None:
        raise RuntimeError("ACTIVE_DOC is not initialized")
    doc = ACTIVE_DOC
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.first_line_indent = Cm(0.5)
    run = paragraph.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(10)


def add_bullets(doc: Document, items: list[str]) -> None:
    for item in items:
        paragraph = doc.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.left_indent = Cm(0.5)
        run = paragraph.add_run(item)
        run.font.name = "Times New Roman"
        run.font.size = Pt(10)


def add_caption(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    run.italic = True


def add_picture_if_exists(doc: Document, path: Path, caption: str, width: float = 5.5) -> None:
    if not path.exists():
        return
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    run.add_picture(str(path), width=Inches(width))
    add_caption(doc, caption)


def add_dataframe_table(doc: Document, df: pd.DataFrame, columns: list[str], headers: list[str], widths: list[float]) -> None:
    table = doc.add_table(rows=1, cols=len(columns))
    table.style = "Table Grid"
    set_table_borders(table)
    for idx, header in enumerate(headers):
        cell = table.cell(0, idx)
        set_cell_shading(cell, "DCEBFA")
        set_cell_text(cell, header, bold=True, size=8)
        cell.width = Inches(widths[idx])

    for _, row in df.iterrows():
        cells = table.add_row().cells
        for idx, column in enumerate(columns):
            value = row[column]
            if column in {"k", "cluster", "total_comments", "youtube_comments", "reddit_comments", "Jumlah"}:
                value = int(value)
            elif isinstance(value, float):
                value = f"{value:.4f}" if abs(value) < 10 else f"{value:.2f}"
            set_cell_text(cells[idx], str(value), size=8)
            cells[idx].width = Inches(widths[idx])
    doc.add_paragraph()


def add_article_content(doc: Document) -> None:
    global ACTIVE_DOC
    ACTIVE_DOC = doc
    df = pd.read_csv(DATASET)
    evaluation = pd.read_csv(EVALUATION)
    summary = pd.read_csv(CLUSTER_SUMMARY)
    platform_counts = df["source_platform"].value_counts().to_dict()
    final_k = int(evaluation[evaluation["selected_for_final_model"] == True]["k"].iloc[0])
    selected = evaluation[evaluation["k"] == final_k].iloc[0]

    add_heading(doc, "INTRODUCTION")
    add_body_paragraph(
        "Artificial Intelligence (AI) menjadi topik yang semakin banyak dibahas di media sosial karena pengaruhnya "
        "terhadap pendidikan, pekerjaan, produktivitas, kreativitas, dan ekonomi digital. Diskusi publik mengenai AI "
        "tidak selalu memiliki label yang jelas, sehingga pendekatan unsupervised learning lebih sesuai digunakan untuk "
        "menemukan kelompok opini berdasarkan kemiripan isi teks."
    )
    add_body_paragraph(
        "Penelitian ini berfokus pada clustering opini masyarakat terhadap AI menggunakan algoritma K-Means. Penelitian "
        "tidak melakukan klasifikasi sentimen, tidak menggunakan prediksi, tidak memakai label target, dan tidak "
        "menggunakan metrik supervised learning seperti accuracy, precision, recall, F1-score, atau confusion matrix. "
        "Tujuan utama penelitian adalah mengelompokkan komentar publik menjadi beberapa tema opini yang dapat "
        "diinterpretasikan melalui top terms dan komentar representatif."
    )
    add_body_paragraph(
        "Rumusan masalah dalam penelitian ini adalah bagaimana mengumpulkan dan menyiapkan dataset opini publik "
        "minimal 25.000 komentar valid, bagaimana mengubah komentar menjadi fitur numerik menggunakan TF-IDF, bagaimana "
        "menerapkan K-Means untuk clustering, serta bagaimana mengevaluasi dan menginterpretasikan cluster yang "
        "terbentuk."
    )

    add_heading(doc, "METHOD")
    add_heading(doc, "Research Design", level=2)
    add_body_paragraph(
        "Penelitian ini menggunakan rancangan pipeline data mining berbasis teks. Alur penelitian meliputi pengumpulan "
        "data komentar publik, cleaning dan validasi data, transformasi teks menggunakan TF-IDF, pengujian beberapa "
        "nilai k pada K-Means, evaluasi cluster, serta interpretasi hasil berdasarkan top terms dan komentar "
        "representatif."
    )

    add_heading(doc, "Dataset and Data Acquisition", level=2)
    add_body_paragraph(
        f"Dataset final terdiri dari {len(df):,} komentar bersih. Komposisi data adalah "
        f"{platform_counts.get('youtube', 0):,} komentar YouTube dan {platform_counts.get('reddit', 0):,} komentar Reddit. "
        "Topik pencarian mencakup AI, ChatGPT, artificial intelligence, AI replacing jobs, AI unemployment, "
        "kecerdasan buatan, dan AI menggantikan pekerjaan. Data pribadi pengguna tidak dijadikan objek analisis."
    )
    doc.add_page_break()
    add_caption(doc, "Table 1. Dataset composition after cleaning and validation.")
    dataset_table = pd.DataFrame(
        [
            {"Sumber": "YouTube", "Jumlah": platform_counts.get("youtube", 0), "Keterangan": "Komentar publik dari video bertema AI dan ChatGPT"},
            {"Sumber": "Reddit", "Jumlah": platform_counts.get("reddit", 0), "Keterangan": "Komentar publik dari diskusi AI dan pekerjaan"},
            {"Sumber": "Total", "Jumlah": len(df), "Keterangan": "Dataset bersih setelah deduplikasi dan validasi teks"},
        ]
    )
    add_dataframe_table(
        doc,
        dataset_table,
        ["Sumber", "Jumlah", "Keterangan"],
        ["Sumber Data", "Jumlah", "Keterangan"],
        [1.2, 1.0, 4.0],
    )

    add_heading(doc, "Text Preprocessing and Feature Extraction", level=2)
    add_body_paragraph(
        "Tahap preprocessing meliputi penghapusan komentar kosong, deduplikasi berdasarkan teks bersih, penghapusan URL, "
        "email, mention, simbol berlebih, normalisasi huruf kecil, serta penyaringan komentar terlalu pendek. Setelah "
        "preprocessing, teks diubah menjadi matriks fitur numerik menggunakan TfidfVectorizer dengan unigram dan bigram, "
        "max_features sebesar 8.000, min_df sebesar 5, max_df sebesar 0,90, dan sublinear_tf=True."
    )

    add_heading(doc, "K-Means and Cluster Evaluation", level=2)
    add_body_paragraph(
        "K-Means dijalankan untuk beberapa kandidat jumlah cluster, yaitu k=3 sampai k=10. Evaluasi dilakukan dengan "
        "inertia untuk metode elbow, Silhouette Score untuk mengukur separasi cluster, dan Davies-Bouldin Index untuk "
        "mengukur kekompakan serta keterpisahan cluster. Nilai k final dipilih dengan mempertimbangkan metrik dan "
        "kemudahan interpretasi tema opini."
    )

    add_heading(doc, "RESULTS AND DISCUSSION")
    add_heading(doc, "Evaluation of Cluster Numbers", level=2)
    eval_cols = [
        "k",
        "inertia",
        "silhouette_score",
        "davies_bouldin_index",
        "selection_score",
    ]
    add_dataframe_table(
        doc,
        evaluation[eval_cols],
        eval_cols,
        ["k", "Inertia", "Silhouette", "DBI", "Selection"],
        [0.45, 1.35, 1.2, 1.2, 1.0],
    )
    add_caption(doc, "Table 2. K-Means evaluation for candidate cluster numbers.")
    add_body_paragraph(
        f"Berdasarkan hasil evaluasi, model final menggunakan k={final_k}. Pada k={final_k}, inertia sebesar "
        f"{selected['inertia']:.2f}, Silhouette Score sebesar {selected['silhouette_score']:.4f}, dan Davies-Bouldin "
        f"Index sebesar {selected['davies_bouldin_index']:.4f}. Nilai silhouette pada data teks sosial media cenderung "
        "rendah karena komentar memiliki kosakata informal dan tema yang saling beririsan, sehingga interpretasi top "
        "terms dan contoh komentar tetap diperlukan."
    )
    add_picture_if_exists(doc, CHARTS["elbow"], "Figure 1. Elbow plot based on K-Means inertia.", width=5.7)
    add_picture_if_exists(doc, CHARTS["silhouette"], "Figure 2. Silhouette Score for candidate k values.", width=5.7)

    add_heading(doc, "Cluster Distribution and Opinion Map", level=2)
    add_picture_if_exists(doc, CHARTS["distribution"], "Figure 3. Distribution of comments across final clusters.", width=5.7)
    add_picture_if_exists(doc, CHARTS["scatter"], "Figure 4. Two-dimensional opinion map using TruncatedSVD projection.", width=5.7)

    add_heading(doc, "Cluster Interpretation", level=2)
    cluster_table = summary[
        [
            "cluster",
            "cluster_name",
            "total_comments",
            "share_percent",
            "top_terms",
        ]
    ].copy()
    cluster_table["share_percent"] = cluster_table["share_percent"].map(lambda value: f"{value:.2f}%")
    cluster_table["top_terms"] = cluster_table["top_terms"].map(
        lambda value: ", ".join(str(value).split(", ")[:5])
    )
    doc.add_page_break()
    add_caption(doc, "Table 3. Final cluster interpretation based on top terms.")
    add_dataframe_table(
        doc,
        cluster_table,
        [
            "cluster",
            "cluster_name",
            "total_comments",
            "share_percent",
            "top_terms",
        ],
        ["Cluster", "Nama Cluster", "Total", "Persen", "Top Terms"],
        [0.55, 2.0, 0.8, 0.75, 2.6],
    )
    add_body_paragraph(
        "Cluster terbesar memuat diskusi berbahasa Indonesia dan umum mengenai manusia, ChatGPT, robot, pembelajaran, "
        "dan teknologi. Cluster lain menunjukkan kekhawatiran pekerjaan, ekonomi dan pengangguran, penggantian pekerjaan "
        "oleh AI, platform ChatGPT/GPT, serta dampak AI pada pekerjaan kreatif. Penamaan cluster dilakukan setelah model "
        "berjalan berdasarkan top terms dan contoh komentar, sehingga tidak menjadi label target pada proses training."
    )
    add_body_paragraph(
        "Secara umum, hasil clustering menunjukkan bahwa opini publik mengenai AI tidak hanya berisi dukungan atau "
        "penolakan sederhana. Komentar membentuk kelompok pembahasan yang lebih tematik, misalnya dampak terhadap masa "
        "depan manusia, risiko pengangguran, otomatisasi pekerjaan, serta pemanfaatan platform AI seperti ChatGPT."
    )

    add_heading(doc, "System Output", level=2)
    add_body_paragraph(
        "Output sistem terdiri dari dataset dengan kolom cluster dan cluster_name, tabel evaluasi K-Means, tabel top "
        "terms per cluster, komentar representatif, visualisasi distribusi cluster, peta opini dua dimensi, dan dashboard "
        "static berbasis GitHub Pages. Dashboard bersifat visualisasi hasil analisis; proses input dan modeling dilakukan "
        "secara offline melalui script Python."
    )

    add_heading(doc, "CONCLUSION")
    add_body_paragraph(
        "Penelitian ini berhasil menerapkan clustering opini masyarakat terhadap AI menggunakan TF-IDF dan K-Means pada "
        "25.000 komentar publik dari YouTube dan Reddit. Sistem menghasilkan enam cluster opini yang dapat "
        "diinterpretasikan menjadi beberapa tema utama, yaitu masa depan manusia dan AI, ekonomi dan pengangguran, AI "
        "menggantikan pekerjaan, ChatGPT dan platform AI, serta AI dan pekerjaan kreatif. Dengan demikian, pendekatan "
        "clustering dapat digunakan untuk merangkum opini publik berskala besar tanpa melakukan klasifikasi atau prediksi."
    )
    add_body_paragraph(
        "Keterbatasan penelitian ini adalah data hanya berasal dari komentar publik pada platform tertentu, hasil cluster "
        "dipengaruhi oleh kata kunci crawling dan proses preprocessing, serta penamaan cluster tetap memerlukan "
        "interpretasi peneliti. Pengembangan berikutnya dapat menambahkan analisis periode waktu, perbandingan platform, "
        "atau visualisasi interaktif yang lebih mendalam."
    )

    add_heading(doc, "ACKNOWLEDGMENTS")
    add_body_paragraph(
        "Penulis mengucapkan terima kasih kepada Program Studi Ilmu Komputer, Institut Teknologi Bacharuddin Jusuf "
        "Habibie, serta dosen pengampu mata kuliah Data Mining atas arahan dan ketentuan tugas yang diberikan."
    )

    add_heading(doc, "FUNDING INFORMATION")
    add_body_paragraph("Penelitian ini tidak menerima pendanaan eksternal dan disusun untuk keperluan tugas mata kuliah Data Mining.")

    doc.add_page_break()
    add_heading(doc, "AUTHOR CONTRIBUTIONS STATEMENT")
    contrib = pd.DataFrame(
        [
            {
                "Author": "Muhammad Ismail Haji",
                "Role": "Conceptualization, investigation, formal analysis, original draft, review and editing.",
            },
            {
                "Author": "Muhammad Mu\u2019adz Ibda",
                "Role": "Methodology, validation, resources, data curation, review and editing.",
            },
            {
                "Author": "Imam Hudzaifah",
                "Role": "Software, methodology, validation, data curation, visualization, project administration, original draft, review and editing.",
            },
        ]
    )
    add_dataframe_table(
        doc,
        contrib,
        ["Author", "Role"],
        ["Name of Author", "Contribution"],
        [1.8, 4.5],
    )
    add_body_paragraph(
        "Kontribusi penulis disusun berdasarkan prinsip CRediT taxonomy dan disederhanakan agar sesuai dengan pembagian "
        "tugas kelompok pada penelitian data mining ini."
    )

    add_heading(doc, "CONFLICT OF INTEREST STATEMENT")
    add_body_paragraph("The authors declare that there is no conflict of interest related to this study.")

    add_heading(doc, "INFORMED CONSENT")
    add_body_paragraph(
        "Penelitian ini menggunakan komentar publik dari media sosial dan tidak menganalisis identitas pribadi pengguna. "
        "Nama akun, email, dan informasi pribadi pengguna tidak digunakan sebagai objek analisis."
    )

    add_heading(doc, "ETHICAL APPROVAL")
    add_body_paragraph(
        "Penelitian ini tidak melibatkan eksperimen terhadap manusia atau hewan. Data yang digunakan berupa komentar "
        "publik dan dianalisis dalam bentuk teks untuk tujuan akademik."
    )

    add_heading(doc, "DATA AVAILABILITY")
    add_body_paragraph(
        "Dataset hasil clustering dan dashboard pendukung tersedia pada repository GitHub Pages project "
        "OpiniAI-DataMining. Data mentah dan data hasil preprocessing disimpan dalam format CSV untuk keperluan audit "
        "dan reproduksi eksperimen."
    )

    add_heading(doc, "REFERENCES")
    references = [
        'J. MacQueen, "Some methods for classification and analysis of multivariate observations," in Proc. Fifth Berkeley Symposium on Mathematical Statistics and Probability, 1967, pp. 281-297.',
        'G. Salton and C. Buckley, "Term-weighting approaches in automatic text retrieval," Information Processing and Management, vol. 24, no. 5, pp. 513-523, 1988.',
        'P. J. Rousseeuw, "Silhouettes: A graphical aid to the interpretation and validation of cluster analysis," Journal of Computational and Applied Mathematics, vol. 20, pp. 53-65, 1987.',
        'D. L. Davies and D. W. Bouldin, "A cluster separation measure," IEEE Transactions on Pattern Analysis and Machine Intelligence, vol. PAMI-1, no. 2, pp. 224-227, 1979.',
        'A. K. Jain, "Data clustering: 50 years beyond K-means," Pattern Recognition Letters, vol. 31, no. 8, pp. 651-666, 2010.',
        'F. Pedregosa et al., "Scikit-learn: Machine learning in Python," Journal of Machine Learning Research, vol. 12, pp. 2825-2830, 2011.',
        'C. D. Manning, P. Raghavan, and H. Schutze, Introduction to Information Retrieval. Cambridge, U.K.: Cambridge University Press, 2008.',
        'S. Deerwester, S. T. Dumais, G. W. Furnas, T. K. Landauer, and R. Harshman, "Indexing by latent semantic analysis," Journal of the American Society for Information Science, vol. 41, no. 6, pp. 391-407, 1990.',
        'scikit-learn developers, "TfidfVectorizer," scikit-learn documentation. Available: https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html.',
        'scikit-learn developers, "KMeans," scikit-learn documentation. Available: https://scikit-learn.org/stable/modules/generated/sklearn.cluster.KMeans.html.',
        'scikit-learn developers, "silhouette_score," scikit-learn documentation. Available: https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html.',
        'scikit-learn developers, "davies_bouldin_score," scikit-learn documentation. Available: https://scikit-learn.org/stable/modules/generated/sklearn.metrics.davies_bouldin_score.html.',
        'Google for Developers, "YouTube Data API: commentThreads.list." Available: https://developers.google.com/youtube/v3/docs/commentThreads/list.',
        'Google for Developers, "YouTube Data API quota costs." Available: https://developers.google.com/youtube/v3/determine_quota_cost.',
        'Pandas development team, "pandas documentation." Available: https://pandas.pydata.org/docs/.',
        'Matplotlib development team, "Matplotlib documentation." Available: https://matplotlib.org/stable/index.html.',
    ]
    for idx, ref in enumerate(references, start=1):
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.left_indent = Cm(0.6)
        paragraph.paragraph_format.first_line_indent = Cm(-0.6)
        run = paragraph.add_run(f"[{idx}] {ref}")
        run.font.name = "Times New Roman"
        run.font.size = Pt(9)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build the final Data Mining journal DOCX from a selected writing-format template."
    )
    parser.add_argument(
        "--template",
        type=Path,
        default=DEFAULT_TEMPLATE,
        help="Template DOCX to preserve as the visual/base format.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Destination DOCX for the filled journal.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    template = args.template if args.template.is_absolute() else ROOT / args.template
    output = args.output if args.output.is_absolute() else ROOT / args.output

    if not template.exists():
        raise FileNotFoundError(f"Template not found: {template}")
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(template, output)

    doc = Document(output)
    clear_document_body(doc)
    style_document(doc)
    add_title_block(doc)
    add_abstract_table(doc)
    add_article_content(doc)
    doc.save(output)
    print(f"template={template}")
    print(f"output={output}")


if __name__ == "__main__":
    main()
