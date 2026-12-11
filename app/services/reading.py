from typing import Any

from fastapi import HTTPException
from google.cloud.firestore_v1 import SERVER_TIMESTAMP
from google.cloud.firestore import Query

from app.serializers import book_with_progress_output, reading_progress_output
from app.firestore_refs import book_ref, reading_ref, reading_col
_BOOK_FIELDS = ["image", "title", "author", "fileUrl", "source"]

def _get_reading_books(book_id: str, locator: str) -> list[dict[str, Any]]:
    reading_snap = book_ref(book_id).get(_BOOK_FIELDS)
    if not reading_snap.exists:
        raise HTTPException(status_code=404, detail="Reading book not found")
    return book_with_progress_output(book_id, reading_snap.to_dict(), locator)


def get_reading_books(user_id: str) -> list[dict[str, Any]]:
    return [
        _get_reading_books(snap.id, snap.to_dict().get("locator"))
        for snap in reading_col(user_id).order_by("timestamp", direction=Query.DESCENDING).limit(20).stream()
    ]


def get_reading_progress(user_id: str, book_id) -> str:
    reading_snap = reading_ref(user_id, book_id).get()
    if not reading_snap.exists:
        raise HTTPException(status_code=404, detail="Reading book not found")
    return reading_progress_output(reading_snap.to_dict())


def save_progress(uid: str, book_id: str, locator: str):
    reading_ref(uid, book_id).set(
        {"locator": locator, "timestamp": SERVER_TIMESTAMP},
        merge=True,
    )

def remove_reading(uid: str, book_id: str):
    reading_ref(uid, book_id).delete()