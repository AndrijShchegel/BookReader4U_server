from datetime import datetime, timezone
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from google.cloud.firestore_v1 import ArrayUnion, ArrayRemove
from google.api_core.exceptions import NotFound

from app.schemas import ShelfBooks, ShelfName
from app.auth import get_user_id
from app.firestore_refs import shelves_col, shelf_ref
from app.services import shelves as service

router = APIRouter(prefix="/user/shelves", tags=["shelves"])

@router.get("/")
def list_shelves(user_id: str) -> dict[str, Any]:
    return service.list_shelves(user_id)

@router.get("/count")
def shelfs_count(user_id: str = Depends(get_user_id)) -> int:
    result = shelves_col(user_id).count().get()
    return int(result[0][0].value)

@router.post("/", status_code=201)
def create_shelf(body: ShelfName, user_id: str = Depends(get_user_id)):
    try:
        shelves_col(user_id).add({"name": body.name, "bookIds": [], "timestamp": datetime.now(timezone.utc)})
    except NotFound:
        raise HTTPException(status_code=404, detail="Shelf already exists")

@router.patch("/{shelf_id}", status_code=204)
def rename_shelf(shelf_id: str, body: ShelfName, user_id: str = Depends(get_user_id)):
    try:
        shelf_ref(user_id, shelf_id).update({"name": body.name})
    except NotFound:
        raise HTTPException(status_code=404, detail="Shelf not found")

@router.delete("/{shelf_id}", status_code=204)
def delete_shelf(shelf_id: str, user_id: str = Depends(get_user_id)):
    try:
        shelf_ref(user_id, shelf_id).delete()
    except NotFound:
        raise HTTPException(status_code=404, detail="Shelf not found")

@router.put("/{shelf_id}/books", status_code=201)
def add_books(shelf_id: str, body: ShelfBooks, user_id: str = Depends(get_user_id)):
    if not body.bookIds:
        return
    try:
        shelf_ref(user_id, shelf_id).update({"bookIds": ArrayUnion(body.bookIds)})
    except NotFound:
        raise HTTPException(status_code=404, detail="Shelf not found")

@router.delete("/{shelf_id}/books/{book_id}")
def remove_book(shelf_id: str, book_id: str, user_id: str = Depends(get_user_id)):
    try:
        shelf_ref(user_id, shelf_id).update({"bookIds": ArrayRemove([book_id])})
    except NotFound:
        raise HTTPException(status_code=404, detail="Shelf not found")

@router.get("/{shelf_id}/books")
def get_shelf_books(shelf_id: str, user_id: str = Depends(get_user_id)):
    return service.shelf_books(user_id, shelf_id)


@router.get("/{shelf_id}/available-books")
def get_available_books(shelf_id: str, user_id: str = Depends(get_user_id)):
    return service.available_books(user_id, shelf_id)