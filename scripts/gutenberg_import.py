
from firebase_admin import firestore

from app.database.firebase_db import db
from scripts.gutenberg_catalog import get_top_books
from scripts.search_tokens import build_search_tokens

BATCH_SIZE = 200

def book_key(book: dict) -> tuple:
    title = " ".join(
        (book.get("title") or "").casefold().split()
    )

    authors = tuple(sorted(
        " ".join(a.casefold().split())
        for a in (book.get("author") or [])
    ))

    return title, authors


def import_books(limit=2000):
    collection = db.collection("books")

    books = get_top_books(limit)

    existing_books = {
        book_key(doc.to_dict())
        for doc in collection
            .select(["title", "author"])
            .stream()
    }

    # Спочатку фільтруємо книги
    new_books = []
    skipped = 0

    for book in books:
        key = book_key(book)

        if (
            key in existing_books
            or not book.get("description")
            or not book.get("fileUrl")
        ):
            skipped += 1
            continue

        new_books.append(book)
        existing_books.add(key)

    print(
        f"Ready to import: {len(new_books)}, "
        f"skipped: {skipped}"
    )

    imported = 0

    # Генеруємо embeddings і записуємо частинами
    for start in range(0, len(new_books), BATCH_SIZE):
        chunk = new_books[start:start + BATCH_SIZE]

        batch = db.batch()

        for book in chunk:
            doc_ref = collection.document()
            book.pop("downloads", None)
            book_data = {
                **book,
                "searchTokens": build_search_tokens(book_data),
                "createAt": firestore.SERVER_TIMESTAMP,
            }

            batch.set(doc_ref, book_data)

        batch.commit()

        imported += len(chunk)

        print(
            f"Imported {imported}/{len(new_books)} books"
        )

    print(
        f"Import finished: imported={imported}, "
        f"skipped={skipped}"
    )


if __name__ == "__main__":
    import_books(2000)
