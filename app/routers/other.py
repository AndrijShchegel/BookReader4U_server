from datetime import timedelta
from typing import Optional
from urllib.parse import unquote, urlparse

from fastapi import APIRouter, Depends, HTTPException
from google.cloud import firestore, storage
from google.cloud.firestore_v1 import FieldFilter
from app.firestore_refs import user_ref
from app.auth import get_user_id
from app.serializers import book_output, serialize, user_output
from app.database.firebase_db import db

router = APIRouter(tags=["other"])

@router.get("/documents/{collection}/{doc_id}")
def fetch_document(collection: str, doc_id: str):
    snap = db.collection(collection).document(doc_id).get()
    if not snap.exists:
        raise HTTPException(status_code=404, detail="Not found")
    if collection == "books":
        return book_output(snap.id, snap.to_dict())
    else: return serialize({"id": snap.id, **snap.to_dict()})


@router.get("/books")
def list_books(
    genre: Optional[str] = None,
    sort: Optional[str] = None,
    limit: int = 20,
):
    query = db.collection("books")
    if genre:
        query = query.where(filter=FieldFilter("genres", "array_contains", genre))
    if sort == "latest":
        query = query.order_by("createAt", direction=firestore.Query.DESCENDING)
    docs = query.limit(min(limit, 50)).stream()
    return [book_output(d.id, d.to_dict()) for d in docs]

@router.get("/user")
def fetch_user(user_id: str = Depends(get_user_id)):
    return user_output(user_id, user_ref(user_id).get().to_dict())

@router.post("/user/{user_id}", status_code=201)
def create_user(data: dict, user_id: str):
    user_ref(user_id).create(data)

@router.put("/user", status_code=204)
def update_user(data: dict, user_id: str = Depends(get_user_id)):
    user_ref(user_id).update(data)
    
def parse_storage_url(url: str) -> tuple[str, str]:
    p = urlparse(url)
    if p.scheme == "gs":
        return p.netloc, p.path.lstrip("/")
    parts = p.path.split("/")
    if "b" in parts and "o" in parts:
        bucket = parts[parts.index("b") + 1]
        path = unquote("/".join(parts[parts.index("o") + 1:]))
        return bucket, path
    raise HTTPException(status_code=400, detail="Unsupported url")


@router.get("/files/download-url")
def download_url(url: str):
    
    found = (
        db.collection("books")
        .where(filter=FieldFilter("fileUrl", "==", url))
        .limit(1)
        .get()
    )
    if not found:
        raise HTTPException(status_code=403, detail="File not allowed")

    bucket_name, path = parse_storage_url(url)
    blob = storage.bucket(bucket_name).blob(path)
    signed = blob.generate_signed_url(
        version="v4", expiration=timedelta(minutes=10), method="GET"
    )
    return {"url": signed}