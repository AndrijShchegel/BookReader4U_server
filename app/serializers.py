from datetime import datetime
import json
from typing import Any


DEFAULT_PREFERENCES = {"fontSize": 1.0, "lineHeight": 1.0, "theme": "light"}

def serialize(value):
    if isinstance(value, datetime):
        return int(value.timestamp() * 1000)
    if isinstance(value, dict):
        return {k: serialize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [serialize(v) for v in value]
    return value

def mirror_url(url):
    if isinstance(url, str):
        return url.replace(
            "https://www.gutenberg.org",
            "https://gutenberg.pglaf.org"
        )
    return url

def book_output(doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
    stars = data.get("starRatings")
    if stars is None:
        stars = data.get("starRatingsJson", "{}")
        if isinstance(stars, str):
            stars = json.loads(stars)

    if not isinstance(stars, dict):
        stars = {}

    stars = {
        str(k): int(v)
        for k, v in stars.items()
        if isinstance(v, (int, float))
        and not isinstance(v, bool)
    }

    return serialize({
        "bookId": doc_id,
        "image": mirror_url(data.get("image") or ""),
        "title": data.get("title") or "",
        "author": data.get("author") or [],
        "description": data.get("description") or "",
        "genres": data.get("genres") or [],
        "rating": float(data.get("rating") or 0),
        "starRatings": stars,
        "reviewCount": data.get("reviewCount") or 0,
        "language": data.get("language") or "en",
        "source": data.get("source") or "",
        "fileUrl": mirror_url(data.get("fileUrl") or ""),
    })

def user_output(uid: str, data: dict[str, Any]) -> dict[str, Any]:
    return serialize({
        "id": uid,
        "name": data.get("name"),
        "profileImage": data.get("profileImage") or "",
        "registeredAt": data.get("registeredAt"),
        "savedBookIds": [s for s in (data.get("savedBookIds") or []) if isinstance(s, str)],
        "readingIds": [r for r in (data.get("readingIds") or []) if isinstance(r, str)],
        "preferences": DEFAULT_PREFERENCES | data.get("preferences"),
    })

def review_output(data: dict[str, Any]) -> dict[str, Any]:
    return serialize({
        "reviewerName": data.get("reviewerName"),
        "reviewerAvatar": data.get("reviewerAvatar") or "",
        "timestamp": data.get("timestamp"),
        "reviewScore": data.get("reviewScore"),
        "reviewText": data.get("reviewText") or "",
    })

def shelf_output(doc_id: str, data: dict[str, Any]) -> dict[str, Any]:
    ids = [b for b in (data.get("bookIds") or []) if isinstance(b, str)]
    return {"shelfId": doc_id, "shelfName": data.get("name") or "", "bookIds": ids}

def book_with_progress_output(book_id: str, data: dict, locator: str = "") -> dict[str, Any]:
    return serialize({
        "bookId": book_id,
        "image": mirror_url(data.get("image") or ""),
        "title": data.get("title") or "",
        "author": data.get("author") or [],
        "fileUrl": mirror_url(data.get("fileUrl") or ""),
        "source": data.get("source") or "",
        "locator": locator,
    })

def reading_progress_output(data: dict[str, Any]) -> str:
    return serialize(data.get("locator") or "")
