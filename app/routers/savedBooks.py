from typing import Any
from fastapi import APIRouter, Depends
from google.cloud.firestore_v1 import SERVER_TIMESTAMP
from google.cloud.firestore import Query

from ..auth import get_user_id
from ..firestore_refs import saved_books_col, saved_book_ref
from app.services import savedBooks as service

router = APIRouter(prefix="/user/savedBooks", tags=["saved books"])

@router.get("/")
def get_saved_books(user_id: str = Depends(get_user_id)) -> list[dict[str, Any]]:
    return service.get_saved_books(user_id)

@router.get("/count")
def saved_count(user_id: str = Depends(get_user_id)) -> int:
    return service.saved_count(user_id)

@router.get("/{book_id}")
def is_book_saved(book_id: str, user_id: str = Depends(get_user_id)) -> bool:
    return service.is_book_saved(user_id, book_id)

@router.put("/{book_id}")
def add_saved(book_id: str, user_id: str = Depends(get_user_id)):
    service.add_saved(user_id, book_id)

@router.delete("/{book_id}", status_code=204)
def remove_saved(book_id: str, user_id: str = Depends(get_user_id)):
    service.remove_saved(user_id, book_id)
