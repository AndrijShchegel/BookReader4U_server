import re
import time
import requests

from ftfy import fix_text
from app.database.neo4j_db import driver

MIRROR = "https://gutenberg.pglaf.org"
CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200


def extract_gutenberg_id(file_url: str) -> str | None:
    match = re.search(r"/cache/epub/(\d+)/", file_url)
    return match.group(1) if match else None


def download_book_text(gutenberg_id: str) -> str | None:
    url = f"{MIRROR}/cache/epub/{gutenberg_id}/pg{gutenberg_id}.txt"

    try:
        response = requests.get(url, timeout=45)
        response.raise_for_status()

        return fix_text(response.content.decode("utf-8-sig"))

    except (requests.RequestException, UnicodeError) as e:
        print(f"Download failed for {gutenberg_id}: {e}")
        return None


def clean_book_text(text: str) -> str:
    start = re.search(
        r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK[^\n]*",
        text,
        re.IGNORECASE,
    )

    if start:
        text = text[start.end():]

    end = re.search(
        r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK",
        text,
        re.IGNORECASE,
    )

    if end:
        text = text[:end.start()]

    return re.sub(r"\s+", " ", text).strip()


def split_into_chunks(text: str) -> list[str]:
    chunks = []
    start = 0

    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))

        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start:
                end = boundary

        chunks.append(text[start:end].strip())

        if end == len(text):
            break

        start = max(start + 1, end - CHUNK_OVERLAP)

    return [chunk for chunk in chunks if chunk]


def save_chunks(tx, book_id: str, gutenberg_id: str, chunks: list[str]):
    tx.run("""
        MATCH (b:Book {bookId: $book_id})
        OPTIONAL MATCH (b)-[:HAS_CHUNK]->(c:Chunk)
        DETACH DELETE c
    """, book_id=book_id).consume()

    for offset in range(0, len(chunks), 100):
        rows = [
            {
                "chunkId": f"{book_id}_{i}",
                "index": i,
                "text": chunks[i],
            }
            for i in range(offset, min(offset + 100, len(chunks)))
        ]

        tx.run("""
            MATCH (b:Book {bookId: $book_id})
            UNWIND $rows AS row

            CREATE (c:Chunk {
                chunkId: row.chunkId,
                index: row.index,
                text: row.text
            })

            CREATE (b)-[:HAS_CHUNK]->(c)
        """, book_id=book_id, rows=rows).consume()

    tx.run("""
        MATCH (b:Book {bookId: $book_id})
        SET b.textImported = true
    """,
        book_id=book_id).consume()


def main():
    try:
        with driver.session() as session:
            books = session.run("""
                MATCH (b:Book)
                WHERE b.fileUrl IS NOT NULL
                  AND coalesce(b.textImported, false) = false

                RETURN b.bookId AS bookId,
                       b.fileUrl AS fileUrl
            """).data()

            print(f"Books to process: {len(books)}")

            for book in books:
                book_id = book["bookId"]
                gutenberg_id = extract_gutenberg_id(book["fileUrl"])

                if not gutenberg_id:
                    print(f"Invalid URL: {book['fileUrl']}")
                    continue

                text = download_book_text(gutenberg_id)
                if not text:
                    continue

                text = clean_book_text(text)
                if not text:
                    continue

                chunks = split_into_chunks(text)

                session.execute_write(
                    save_chunks,
                    book_id,
                    gutenberg_id,
                    chunks,
                )

                print(
                    f"Imported {book_id} "
                    f"(Gutenberg {gutenberg_id}): "
                    f"{len(chunks)} chunks"
                )

                time.sleep(0.5)

    finally:
        driver.close()


if __name__ == "__main__":
    main()

