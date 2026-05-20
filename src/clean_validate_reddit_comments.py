from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW = ROOT / "data" / "raw" / "reddit_comments_raw.csv"
DEFAULT_CLEAN = ROOT / "data" / "clean" / "reddit_comments_clean.csv"

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b")
MENTION_RE = re.compile(r"(?<!\w)[ru]/[A-Za-z0-9_-]+|(?<!\w)@\w+")
HASHTAG_RE = re.compile(r"#(\w+)")
QUOTE_RE = re.compile(r"(^|\n)\s*&gt;.*?(?=\n|$)")
MARKDOWN_RE = re.compile(r"[*_`~>\[\]()]")
SPACE_RE = re.compile(r"\s+")
REPEATED_RE = re.compile(r"(.)\1{3,}")

AI_RE = re.compile(
    r"\b(ai|a\.i|artificial intelligence|chatgpt|gpt|openai|llm|"
    r"generative ai|machine learning|automation|automated|robot|robots|"
    r"kecerdasan buatan)\b",
    re.IGNORECASE,
)
WORK_RE = re.compile(
    r"\b(job|jobs|work|worker|workers|career|careers|employment|unemployment|"
    r"labor|labour|workforce|workplace|layoff|layoffs|replace|replaced|"
    r"replacing|occupation|occupations|profession|professions|task|tasks|"
    r"pekerjaan|kerja|karir|pengangguran|tenaga kerja)\b",
    re.IGNORECASE,
)

SLANG = {
    "gk": "tidak",
    "ga": "tidak",
    "gak": "tidak",
    "nggak": "tidak",
    "ngga": "tidak",
    "tdk": "tidak",
    "yg": "yang",
    "dgn": "dengan",
    "utk": "untuk",
    "aja": "saja",
    "bgt": "banget",
    "gw": "saya",
    "gue": "saya",
    "gua": "saya",
    "lo": "kamu",
    "lu": "kamu",
    "krn": "karena",
    "karna": "karena",
    "tp": "tapi",
    "tpi": "tapi",
    "sm": "sama",
    "dr": "dari",
    "bs": "bisa",
    "bsa": "bisa",
    "org": "orang",
    "sdh": "sudah",
    "udh": "sudah",
    "udah": "sudah",
    "blm": "belum",
    "skrg": "sekarang",
    "jd": "jadi",
    "jdi": "jadi",
    "kyk": "seperti",
    "kayak": "seperti",
}


def normalize_slang(text: str) -> str:
    return " ".join(SLANG.get(token, token) for token in text.split())


def clean_text(value: object) -> str:
    text = html.unescape(str(value or ""))
    text = QUOTE_RE.sub(" ", text)
    text = text.lower()
    text = URL_RE.sub(" ", text)
    text = EMAIL_RE.sub(" ", text)
    text = MENTION_RE.sub(" ", text)
    text = HASHTAG_RE.sub(r"\1", text)
    text = MARKDOWN_RE.sub(" ", text)
    text = REPEATED_RE.sub(r"\1\1", text)
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = SPACE_RE.sub(" ", text).strip()
    text = normalize_slang(text)
    return SPACE_RE.sub(" ", text).strip()


def valid_comment(text: str, min_words: int) -> bool:
    if not text:
        return False
    words = [word for word in text.split() if not word.isnumeric()]
    if len(words) < min_words:
        return False
    if len(set(words)) <= 2:
        return False
    return True


def relevant_comment(original: object, cleaned: str) -> bool:
    text = f"{original or ''} {cleaned}"
    return bool(AI_RE.search(text) and WORK_RE.search(text))


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean and validate collected Reddit comments.")
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--output", type=Path, default=DEFAULT_CLEAN)
    parser.add_argument("--min-words", type=int, default=5)
    parser.add_argument("--target-clean", type=int, default=10_000)
    args = parser.parse_args()

    df = pd.read_csv(args.raw)
    before = len(df)
    df = df.dropna(subset=["text_original"]).copy()
    df["text_clean"] = df["text_original"].map(clean_text)
    df = df[df["text_clean"].map(lambda text: valid_comment(text, args.min_words))]
    df = df[df.apply(lambda row: relevant_comment(row.get("text_original"), row["text_clean"]), axis=1)]
    df = df.drop_duplicates(subset=["comment_id"])
    df = df.drop_duplicates(subset=["text_clean"])
    df = df.sort_values(["score", "created_utc"], ascending=[False, False]).reset_index(drop=True)
    valid_before_target_cap = len(df)

    if args.target_clean and len(df) > args.target_clean:
        df = df.head(args.target_clean).copy()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)

    print(f"raw_rows={before}")
    print(f"valid_rows_before_target_cap={valid_before_target_cap}")
    print(f"clean_rows={len(df)}")
    print(f"removed_rows={before - len(df)}")
    print(f"target_clean={args.target_clean}")
    print(f"output={args.output}")


if __name__ == "__main__":
    main()
