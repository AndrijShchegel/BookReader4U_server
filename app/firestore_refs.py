from google.cloud.firestore_v1 import (
    CollectionReference,
    DocumentReference,
)

from app.database.firebase_db import db

class Col:
    USERS = "users"
    BOOKS = "books"
    REVIEWS = "reviews"
    SAVED_BOOKS = "savedBooks"
    SHELVES = "shelves"
    READING = "reading"

# --- top-level ---

def user_ref(user_id: str) -> DocumentReference:
    return db.collection(Col.USERS).document(user_id)

def books_col() -> CollectionReference:
    return db.collection(Col.BOOKS)

def book_ref(book_id: str) -> DocumentReference:
    return books_col().document(book_id)

# --- subcollections of users/{user_id} ---

def user_reviews_col(user_id: str) -> CollectionReference:
    return user_ref(user_id).collection(Col.REVIEWS)

def user_review_ref(user_id: str, book_id: str) -> DocumentReference:
    return user_reviews_col(user_id).document(book_id)

def saved_books_col(user_id: str) -> CollectionReference:
    return user_ref(user_id).collection(Col.SAVED_BOOKS)

def saved_book_ref(user_id: str, book_id: str) -> DocumentReference:
    return saved_books_col(user_id).document(book_id)

def shelves_col(user_id: str) -> CollectionReference:
    return user_ref(user_id).collection(Col.SHELVES)

def shelf_ref(user_id: str, shelf_id: str) -> DocumentReference:
    return shelves_col(user_id).document(shelf_id)

def reading_col(user_id: str) -> CollectionReference:
    return user_ref(user_id).collection(Col.READING)

def reading_ref(user_id: str, book_id: str) -> DocumentReference:
    return reading_col(user_id).document(book_id)

# --- subcollections of books/{book_id} ---

def book_reviews_col(book_id: str) -> CollectionReference:
    return book_ref(book_id).collection(Col.REVIEWS)

def book_review_ref(book_id: str, user_id: str) -> DocumentReference:
    return book_reviews_col(book_id).document(user_id)