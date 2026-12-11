from datetime import datetime, timezone
from typing import Any
from fastapi import HTTPException
from google.cloud.firestore_v1 import DocumentReference, Transaction

from google.cloud import firestore

from app.database.firebase_db import db
from app.firestore_refs import user_review_ref, book_review_ref, book_ref, user_ref
from app.schemas import ReviewInput


def _recalc(star_ratings: dict) -> tuple[int, float]:
    count = sum(star_ratings.values())
    total = sum(int(s) * c for s, c in star_ratings.items())
    return count, (total / count if count else 0.0)

@firestore.transactional
def _create_tx(tx: Transaction, user_review_ref: DocumentReference, book_review_ref: DocumentReference, user_ref: DocumentReference, book_ref: DocumentReference, body: ReviewInput):
    book_snap = book_ref.get(transaction=tx)
    user_snap = user_ref.get(transaction=tx)
    user_review_snap = user_review_ref.get(transaction=tx)

    if not user_snap.exists:
        raise HTTPException(status_code=404, detail="User not found")
    if not book_snap.exists:
        raise HTTPException(status_code=404, detail="Book not found")
    if user_review_snap.exists:
        raise HTTPException(status_code=404, detail="Review already exists")

    user = user_snap.to_dict() or {}
    stars = dict((book_snap.to_dict() or {}).get("starRatings") or {})
    key = str(body.reviewScore)
    stars[key] = int(stars.get(key, 0)) + 1
    count, avg = _recalc(stars)
    review = {
        "reviewTo": book_snap.id,
        "reviewFrom": user_snap.id,
        "reviewerName": user.get("name", ""),
        "reviewerAvatar": user.get("profileImage", ""),
        "reviewScore": body.reviewScore,
        "reviewText": body.reviewText,
        "timestamp": datetime.now(timezone.utc),
    }
    tx.set(user_review_ref, review)
    tx.set(book_review_ref, review)
    tx.update(book_ref, {"starRatings": stars, "reviewCount": count, "rating": avg,})
    return review

def create_review(user_id: str, book_id: str, body: ReviewInput) -> dict[str, Any]:
    return _create_tx(
            db.transaction(),
            user_review_ref(user_id, book_id),
            book_review_ref(book_id, user_id),
            user_ref(user_id),
            book_ref(book_id),
            body,
        )

@firestore.transactional
def _update_tx(tx: Transaction, user_review_ref: DocumentReference, book_review_ref: DocumentReference, book_ref: DocumentReference, body: ReviewInput) -> dict[str, Any]:
    user_review_snap = user_review_ref.get(transaction=tx)
    book_snap = book_ref.get(transaction=tx)

    if not user_review_snap.exists:
        raise HTTPException(status_code=404, detail="Review not found")
    if not book_snap.exists:
        raise HTTPException(status_code=404, detail="Book not found")
    
    old_review = user_review_snap.to_dict()
    old, new = str(int(old_review["reviewScore"])), str(body.reviewScore)
    stars = dict((book_snap.to_dict() or {}).get("starRatings") or {})
    if old != new:
        stars[old] = max(0, int(stars.get(old, 0)) - 1)
        stars[new] = int(stars.get(new, 0)) + 1
    count, avg = _recalc(stars)

    changes = {
        "reviewScore": body.reviewScore,
        "reviewText": body.reviewText,
        "timestamp": datetime.now(timezone.utc),
    }
    tx.update(user_review_ref, changes)
    tx.update(book_review_ref, changes)
    tx.update(book_ref, {"starRatings": stars, "reviewCount": count, "rating": avg})
    return old_review | changes

def update_review(user_id: str, book_id: str, body: ReviewInput) -> dict[str, Any]:
    return _update_tx(
            db.transaction(),
            user_review_ref(user_id, book_id),
            book_review_ref(book_id, user_id),
            book_ref(book_id),
            body,
        )

@firestore.transactional
def _delete_reveiw_tx(tx: Transaction, user_review_ref: DocumentReference, book_review_ref: DocumentReference, book_ref: DocumentReference):
    review_snap = user_review_ref.get(transaction=tx)
    book_snap = book_ref.get(transaction=tx)

    if not review_snap.exists:
        raise HTTPException(status_code=404, detail="Review not found")
    if not book_snap.exists:
        raise HTTPException(status_code=404, detail="Book not found")

    review = review_snap.to_dict()
    stars = dict((book_snap.to_dict() or {}).get("starRatings") or {})

    key = str(int(review["reviewScore"]))
    stars[key] = max(0, int(stars.get(key, 0)) - 1)
    count, avg = _recalc(stars)

    tx.delete(user_review_ref)
    tx.delete(book_review_ref)
    tx.update(book_ref, {
        "starRatings": stars,
        "reviewCount": count,
        "rating": avg,
    })

def delete_review(user_id: str, book_id: str):
    _delete_reveiw_tx(
            db.transaction(),
            user_review_ref(user_id, book_id),
            book_review_ref(book_id, user_id),
            book_ref(book_id),
        )
