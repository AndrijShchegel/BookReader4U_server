import re
import unicodedata
from typing import Any


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return text.casefold()


def build_search_tokens(book: dict[str, Any]) -> list[str]:
    title = book.get("title") or ""
    authors = book.get("author") or []

    if isinstance(authors, str):
        authors = [authors]

    text = " ".join([
        title,
        *[a for a in authors if isinstance(a, str)]
    ])

    text = normalize_text(text)

    return sorted(set(re.findall(r"\w+", text)))