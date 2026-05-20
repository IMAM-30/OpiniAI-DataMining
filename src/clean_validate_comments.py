from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW = ROOT / "data" / "raw" / "youtube_comments_raw.csv"
DEFAULT_CLEAN = ROOT / "data" / "clean" / "comments_clean.csv"


URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)(?!\d)")
MENTION_RE = re.compile(r"(?<!\w)@\w+")
HASHTAG_RE = re.compile(r"#(\w+)")
SPACE_RE = re.compile(r"\s+")
REPEATED_RE = re.compile(r"(.)\1{3,}")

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
    "bangettt": "banget",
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
    "sama2": "sama sama",
    "dr": "dari",
    "dl": "dulu",
    "dlm": "dalam",
    "bs": "bisa",
    "bsa": "bisa",
    "org": "orang",
    "sdh": "sudah",
    "udh": "sudah",
    "udah": "sudah",
    "blm": "belum",
    "skrg": "sekarang",
    "skrng": "sekarang",
    "jd": "jadi",
    "jdi": "jadi",
    "kyk": "seperti",
    "kayak": "seperti",
}


def normalize_slang(text: str) -> str:
    tokens = []
    for token in text.split():
        tokens.append(SLANG.get(token, token))
    return " ".join(tokens)


def clean_text(value: object) -> str:
    text = html.unescape(str(value or ""))
    text = text.lower()
    text = URL_RE.sub(" ", text)
    text = EMAIL_RE.sub(" ", text)
    text = PHONE_RE.sub(" ", text)
    text = MENTION_RE.sub(" ", text)
    text = HASHTAG_RE.sub(r"\1", text)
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
    if len(set(words)) <= 1:
        return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean and validate collected YouTube comments.")
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--output", type=Path, default=DEFAULT_CLEAN)
    parser.add_argument("--min-words", type=int, default=3)
    args = parser.parse_args()

    df = pd.read_csv(args.raw)
    before = len(df)
    df = df.dropna(subset=["text_original"]).copy()
    df["text_clean"] = df["text_original"].map(clean_text)
    df = df[df["text_clean"].map(lambda text: valid_comment(text, args.min_words))]
    df = df.drop_duplicates(subset=["comment_id"])
    df = df.drop_duplicates(subset=["text_clean"])
    df = df.reset_index(drop=True)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)

    print(f"raw_rows={before}")
    print(f"clean_rows={len(df)}")
    print(f"removed_rows={before - len(df)}")
    print(f"output={args.output}")


if __name__ == "__main__":
    main()

