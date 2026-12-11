from typing import Any

from fastapi import APIRouter, Depends, Query
from google.cloud import firestore

from app.schemas import ReviewInput
from app.auth import get_user_id
from app.firestore_refs import book_reviews_col, user_review_ref
from app.serializers import review_output
from app.services import reviews as service

router = APIRouter(tags=["reviews"])


@router.get("/user/reviews/{book_id}")
def fetch_user_review(book_id: str, user_id: str = Depends(get_user_id)) -> dict[str, Any] | None:
    snap = user_review_ref(user_id, book_id).get()
    if not snap.exists:
        return None
    return review_output(snap.to_dict())

@router.get("/books/{book_id}/reviews")
def book_reviews(book_id: str, limit: int = Query(200, ge=1, le=200),):
    docs = (
        book_reviews_col(book_id)
        .order_by("timestamp", direction=firestore.Query.DESCENDING)
        .limit(limit)
        .stream()
    )
    return [review_output(doc.to_dict()) for doc in docs]

@router.post("/user/reviews/{book_id}", status_code=201)
def create_review(book_id: str, body: ReviewInput, user_id: str = Depends(get_user_id)) -> dict[str, Any]:
    return review_output(service.create_review(user_id, book_id, body))

@router.put("/user/reviews/{book_id}")
def update_review(book_id: str, body: ReviewInput, user_id: str = Depends(get_user_id)) -> dict[str, Any]:
    return review_output(service.update_review(user_id, book_id, body))

@router.delete("/user/reviews/{book_id}", status_code=204)
def delete_review(book_id: str, user_id: str = Depends(get_user_id)):
    service.delete_review(user_id, book_id)
