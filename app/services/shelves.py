from typing import Any
from fastapi import HTTPException

from google.cloud import firestore

from app.firestore_refs import book_ref, reading_col, reading_ref, shelves_col, shelf_ref
from app.database.firebase_db import db
from app.serializers import book_with_progress_output, shelf_output

_BOOK_FIELDS = ["image", "title", "author", "fileUrl", "source"]
_CHUNK = 100

def _chunks(items: list, size: int):
    for i in range(0, len(items), size):
        yield items[i:i + size]

def get_books_with_progress(user_id: str, book_ids: list[str]) -> list[dict[str, Any]]:
    ids = list(dict.fromkeys(book_ids))
    if not ids:
        return []

    books: dict[str, dict] = {}
    locators: dict[str, str] = {}

    for part in _chunks(ids, _CHUNK):
        for s in db.get_all([book_ref(i) for i in part], field_paths=_BOOK_FIELDS):
            if s.exists:
                books[s.id] = s.to_dict() or {}
        for s in db.get_all([reading_ref(user_id, i) for i in part], field_paths=["locator"]):
            if s.exists:
                locators[s.id] = (s.to_dict() or {}).get("locator", "")

    return [book_with_progress_output(i, books[i], locators.get(i, "")) for i in ids if i in books]

def _book_images(book_ids: set[str]) -> dict[str, str]:
    if not book_ids:
        return {}
    refs = [book_ref(i) for i in book_ids]
    snaps = db.get_all(refs, field_paths=["image"])
    return {s.id: (s.to_dict() or {}).get("image") or "" for s in snaps if s.exists}

def list_shelves(user_id: str) -> dict[str, Any]:
    shelves = [shelf_output(d.id, d.to_dict() or {}) for d in shelves_col(user_id).stream()]

    first_ids = {s["bookIds"][0] for s in shelves if s["bookIds"]}
    images = _book_images(first_ids)
    for s in shelves:
            first_id = s["bookIds"][0] if s["bookIds"] else None
            s["firstBookImage"] = images.get(first_id, "")
    return shelves

def _get_shelf_book_ids(user_id: str, shelf_id: str) -> list[str]:
    snap = shelf_ref(user_id, shelf_id).get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Shelf not found")
    return shelf_output(snap.id, snap.to_dict() or {})["bookIds"]


def shelf_books(user_id: str, shelf_id: str) -> list[dict[str, Any]]:
    return get_books_with_progress(user_id, _get_shelf_book_ids(user_id, shelf_id))


def available_books(user_id: str, shelf_id: str) -> list[dict[str, Any]]:
    in_shelf = set(_get_shelf_book_ids(user_id, shelf_id))
    reading_ids = [
        d.id
        for d in reading_col(user_id)
        .order_by("timestamp", direction=firestore.Query.DESCENDING)
        .limit(100)
        .select([])          # без полів, лише ID
        .stream()
    ]
    return get_books_with_progress(user_id, [b for b in reading_ids if b not in in_shelf])
