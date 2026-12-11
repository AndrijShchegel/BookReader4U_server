from typing import Any

from fastapi import APIRouter, Depends

from app.schemas import ReadingProgress
from app.auth import get_user_id
from app.services import reading as service

router = APIRouter(prefix="/user/reading", tags=["reading"])

@router.get("/")
def get_reading_books(user_id: str = Depends(get_user_id)) -> list[dict[str, Any]]:
    return service.get_reading_books(user_id)

@router.get("/{book_id}")
def get_reading_progress(book_id: str, user_id: str = Depends(get_user_id)) -> str:
    return service.get_reading_progress(user_id, book_id)

@router.put("/{book_id}", status_code=204)
def put_progress(book_id: str, body: ReadingProgress, user_id: str = Depends(get_user_id)):
    service.save_progress(user_id, book_id, body.locator)

@router.delete("/{book_id}", status_code=204)
def delete_reading(book_id: str, user_id: str = Depends(get_user_id)):
    service.remove_reading(user_id, book_id)