
import json
import math

from app.database.neo4j_db import driver, NEO4J_DATABASE
from app.database.firebase_db import db


def number(value, default=0):
    if isinstance(value, bool):
        return default

    if isinstance(value, (int, float)) and math.isfinite(value):
        return value

    return default


def book_to_neo4j(doc_id: str, data: dict) -> dict:
    stars = data.get("starRatings")

    if not isinstance(stars, dict):
        stars = {}

    stars = {
        str(k): int(v)
        for k, v in stars.items()
        if isinstance(v, (int, float))
        and not isinstance(v, bool)
        and math.isfinite(v)
    }

    embedding = data.get("embedding")

    if embedding is not None:
        embedding = getattr(embedding, "value", embedding)
        if isinstance(embedding, dict):
            embedding = embedding.get("value")

    if embedding is not None:
        embedding = [float(x) for x in embedding]

        if (
            len(embedding) != 768
            or not all(math.isfinite(x) for x in embedding)
        ):
            embedding = None

    return {
        "bookId": doc_id,
        "image": data.get("image") or "",
        "title": data.get("title") or "",
        "author": [
            a for a in (data.get("author") or [])
            if isinstance(a, str)
        ],
        "description": data.get("description") or "",
        "genres": [
            g for g in (data.get("genres") or [])
            if isinstance(g, str)
        ],
        "rating": float(number(data.get("rating"))),
        "starRatingsJson": json.dumps(stars),
        "reviewCount": int(number(data.get("reviewCount"))),
        "language": data.get("language") or "en",
        "source": data.get("source") or "",
        "fileUrl": data.get("fileUrl") or "",
        "embedding": embedding,
    }


def migrate_books():
    batch = []
    total = 0

    def save_batch(books):
        driver.execute_query("""
            UNWIND $books AS book

            MERGE (b:Book {bookId: book.bookId})

            SET b += book
        """,
            books=books,
            database_=NEO4J_DATABASE,
        )

    for doc in db.collection("books").stream():
        data = doc.to_dict() or {}

        batch.append(book_to_neo4j(doc.id, data))

        if len(batch) >= 100:
            save_batch(batch)
            total += len(batch)
            batch.clear()

    if batch:
        save_batch(batch)
        total += len(batch)

    print(f"Migrated {total} books")


if __name__ == "__main__":
    migrate_books()
