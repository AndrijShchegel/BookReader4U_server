from typing import Any

from google.cloud.firestore import ArrayUnion, ArrayRemove

from app.database.firebase_db import db
from app.serializers import book_with_progress_output
from app.firestore_refs import book_ref, reading_ref, user_ref

_BOOK_FIELDS = ["image", "title", "author", "fileUrl", "source"]

def add_saved(user_id: str, book_id: str) -> None:
    user_ref(user_id).set({"savedBooks": ArrayUnion([book_id])}, merge=True)

def remove_saved(user_id: str, book_id: str) -> None:
    user_ref(user_id).set({"savedBooks": ArrayRemove([book_id])}, merge=True)

def _saved_ids(user_id: str) -> list[str]:
    snap = user_ref(user_id).get(["savedBooks"])
    return (snap.to_dict() or {}).get("savedBooks", []) if snap.exists else []

def is_book_saved(user_id: str, book_id: str) -> bool:
    return book_id in _saved_ids(user_id)

def saved_count(user_id: str) -> int:
    return len(_saved_ids(user_id))

def get_saved_books(user_id: str) -> list[dict[str, Any]]:
    ids = list(reversed(_saved_ids(user_id)))
    if not ids:
        return []

    book_snaps = db.get_all([book_ref(i) for i in ids], field_paths=_BOOK_FIELDS)
    books = {s.id: s.to_dict() for s in book_snaps if s.exists}

    reading_snaps = db.get_all(
        [reading_ref(user_id, i) for i in ids], field_paths=["locator"]
    )
    locators = {
        s.id: (s.to_dict() or {}).get("locator", "")
        for s in reading_snaps if s.exists
    }

    return [
        book_with_progress_output(i, books[i], locators.get(i, ""))
        for i in ids if i in books
    ]

    
