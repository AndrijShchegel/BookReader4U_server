
import json
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse


from scripts.genres import map_genres

DCT = "http://purl.org/dc/terms/"
PG = "http://www.gutenberg.org/2009/pgterms/"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"

MIRROR = "https://gutenberg.pglaf.org"
ARCHIVE = "rdf-files.tar.bz2"


def tag(namespace, name):
    return f"{{{namespace}}}{name}"


def flip_name(name):
    parts = [p.strip() for p in name.split(",", 1)]
    if len(parts) == 2 and parts[1]:
        return f"{parts[1]} {parts[0]}"
    return name

def parse_description(ebook):
    description = ebook.findtext(tag(PG, "marc520")) or ""

    description = description.replace(
        "(This is an automatically generated summary.)", ""
    )

    return " ".join(description.split()).strip()

def mirror_url(url: str) -> str:
    parsed = urlparse(url)

    if parsed.hostname in {"www.gutenberg.org", "gutenberg.org"}:
        return MIRROR + parsed.path

    return url


def parse_files(ebook, book_id: str):
    epubs = []
    covers = []

    for file in ebook.findall(
        f"./{tag(DCT, 'hasFormat')}/{tag(PG, 'file')}"
    ):
        url = file.get(tag(RDF, "about"))

        if not url:
            continue

        mime_types = [
            el.text.strip()
            for el in file.findall(
                f"./{tag(DCT, 'format')}/"
                f"{tag(RDF, 'Description')}/"
                f"{tag(RDF, 'value')}"
            )
            if el.text
        ]

        if "application/epub+zip" in mime_types:
            epubs.append(url)

        elif "image/jpeg" in mime_types and ".cover." in url:
            covers.append(url)

    # EPUB3 із зображеннями → EPUB із зображеннями → інший EPUB
    epub = None

    if any(".epub3.images" in u for u in epubs):
        epub = f"{MIRROR}/cache/epub/{book_id}/pg{book_id}-images-3.epub"
    elif any(".epub.images" in u for u in epubs):
        epub = f"{MIRROR}/cache/epub/{book_id}/pg{book_id}-images.epub"
    elif any(".epub.noimages" in u for u in epubs):
        epub = f"{MIRROR}/cache/epub/{book_id}/pg{book_id}.epub"

    # Середня обкладинка → маленька
    cover = (
        next((u for u in covers if ".cover.medium.jpg" in u), None)
        or next((u for u in covers if ".cover.small.jpg" in u), None)
    )

    return {
    "fileUrl": epub,
    "image": mirror_url(cover) if cover else None,
    }

def parse_rdf(content):
    root = ET.fromstring(content)
    ebook = root.find(f".//{tag(PG, 'ebook')}")

    if ebook is None:
        return None

    about = ebook.get(tag(RDF, "about"), "")
    book_id = about.rsplit("/", 1)[-1]

    if not book_id.isdigit():
        return None

    title = ebook.findtext(tag(DCT, "title")) or ""
    downloads = int(ebook.findtext(tag(PG, "downloads")) or 0)

    languages = [
        el.text.strip()
        for el in ebook.findall(
            f"./{tag(DCT, 'language')}/"
            f"{tag(RDF, 'Description')}/"
            f"{tag(RDF, 'value')}"
        )
        if el.text
    ]

    if "en" not in languages:
        return None
    
    files = parse_files(ebook, book_id)

    authors = [
        flip_name(el.text.strip())
        for el in ebook.findall(
            f"./{tag(DCT, 'creator')}/"
            f"{tag(PG, 'agent')}/"
            f"{tag(PG, 'name')}"
        )
        if el.text
    ]

    subjects = []

    for subject in ebook.findall(tag(DCT, "subject")):
        value = subject.findtext(
            f"./{tag(RDF, 'Description')}/{tag(RDF, 'value')}"
        )
        if value:
            subjects.append(value)

    return {
        "sourceId": book_id,
        "title": title.strip(),
        "author": authors,
        "description": parse_description(ebook),
        "genres": map_genres(subjects),
        "language": "en",
        "downloads": downloads,
        "image": files["image"],
        "fileUrl": files["fileUrl"],
        "source": "Gutenberg",
        "rating": 0,
        "reviewCount": 0,
        "starRatings": {str(i): 0 for i in range(1, 6)},
    }


def get_top_books(limit=2000):
    books = []

    with tarfile.open(ARCHIVE, "r:bz2") as tar:
        for member in tar:
            if not member.isfile():
                continue

            if not member.name.endswith(".rdf"):
                continue

            file = tar.extractfile(member)
            if file is None:
                continue

            try:
                book = parse_rdf(file.read())
                if book:
                    books.append(book)
            except (ET.ParseError, ValueError):
                continue

    books.sort(
        key=lambda book: book["downloads"],
        reverse=True
    )

    return books[:limit]


if __name__ == "__main__":
    books = get_top_books(2000)

    Path("top_books.json").write_text(
        json.dumps(books, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"Знайдено книг: {len(books)}")

    for book in books[:10]:
        print(book["downloads"], book["title"])
