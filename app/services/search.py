import time
import re
from typing import Any, List
import unicodedata
from google.cloud.firestore_v1 import FieldFilter
from google.cloud import firestore
from neo4j import RoutingControl

from app.database.neo4j_db import driver, NEO4J_DATABASE
from app.serializers import book_output
from app.services.embed import embed_query
from app.database.firebase_db import db


ALLOWED_ORDER = {"title", "rating", "createAt", "reviewCount"}


def search_books_by_chunks(search: str) -> list[dict[str, Any]]:
    start_total = time.perf_counter()
    query_vector = list(embed_query(search))

    records, _, _ = driver.execute_query("""
        MATCH (chunk:Chunk)
        SEARCH chunk IN (
            VECTOR INDEX chunk_embeddings
            FOR $query_vector
            LIMIT 200
        ) SCORE AS score

        MATCH (book:Book)-[:HAS_CHUNK]->(chunk)

        WITH book, max(score) AS similarity

        RETURN book, similarity
        ORDER BY similarity DESC
        LIMIT 10
    """,
        query_vector=query_vector,
        database_=NEO4J_DATABASE,
        routing_=RoutingControl.READ,
    )

    result = []

    for record in records:
        book = dict(record["book"])

        result.append({
            **book_output(book["bookId"], book),
            "similarity": record["similarity"],
        })
    total_ms = (time.perf_counter() - start_total) * 1000

    print(f"Total: {total_ms:.2f} ms")
    return result

def search_books_by_summary(search: str) -> list[dict[str, Any]]:
    start_total = time.perf_counter()
    query_vector = list(embed_query(search))

    records, _, _ = driver.execute_query(
        """
            MATCH (summary:Summary)
            SEARCH summary IN (
                VECTOR INDEX summary_embeddings
                FOR $query_vector
                LIMIT 100
            ) SCORE AS score

            MATCH (book:Book)-[:HAS_SUMMARY]->(summary)

            WITH book, max(score) AS similarity

            RETURN book, similarity
            ORDER BY similarity DESC
            LIMIT 10
        """,
        query_vector=query_vector,
        database_=NEO4J_DATABASE,
        routing_=RoutingControl.READ,
    )

    result = []

    for record in records:
        book = dict(record["book"])

        result.append({
            **book_output(book["bookId"], book),
            "similarity": record["similarity"],
        })
    total_ms = (time.perf_counter() - start_total) * 1000

    print(f"Total: {total_ms:.2f} ms")
    return result


def search_books_semantic(search: str) -> list[dict[str, Any]]:
    start_total = time.perf_counter()
    start = time.perf_counter()
    query_vector = list(embed_query(search))
    embedding_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    records, _, _ = driver.execute_query("""
        MATCH (book:Book)
        SEARCH book IN (
            VECTOR INDEX book_embeddings
            FOR $query_vector
            LIMIT 10
        ) SCORE AS similarity

        RETURN book, similarity
        ORDER BY similarity DESC
    """,
        query_vector=query_vector,
        database_=NEO4J_DATABASE,
        routing_=RoutingControl.READ,
    )
    search_ms = (time.perf_counter() - start) * 1000

    start = time.perf_counter()


    result = [
        {
            **book_output(record["book"]["bookId"], dict(record["book"])),
            "similarity": record["similarity"],
        }
        for record in records
    ]

    output_ms = (time.perf_counter() - start) * 1000
    total_ms = (time.perf_counter() - start_total) * 1000

    print(
        f"Embedding: {embedding_ms:.2f} ms\n"
        f"Neo4j search: {search_ms:.2f} ms\n"
        f"Output: {output_ms:.2f} ms\n"
        f"Total: {total_ms:.2f} ms"
    )

    return result

def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return text.casefold()

def search_books(
    search: str = "",
    order_by: str = "title",
    descending: bool = False,
    min_rating: float = 0,
    use_and_logic: bool = False,
    included: List[str] | None = None,
    excluded: List[str] | None = None,
) -> list[dict[str, Any]]:
    included = included or []
    excluded = excluded or []

    tokens = list(dict.fromkeys(
        re.findall(r"\w+", normalize_text(search))
    ))

    if not tokens:
        return []

    query = db.collection("books")

    if tokens:
        query = query.where(
            filter=FieldFilter(
                "searchTokens",
                "array_contains_any",
                tokens[:30]
            )
        )

    if min_rating >= 1:
        query = query.where(
            filter=FieldFilter("rating", ">=", min_rating)
        )
    if order_by not in ALLOWED_ORDER:
        raise ValueError(f"Invalid order_by: {order_by}")

    query = query.order_by(
        order_by,
        direction=(
            firestore.Query.DESCENDING
            if descending
            else firestore.Query.ASCENDING
        ),
    )

    # 4. Отримання документів та фільтрація жанрів
    result = []

    for doc in query.limit(100).stream():
        book = doc.to_dict()
        genres = set(book.get("genres") or [])

        # Включені жанри
        if included:
            if use_and_logic:
                if not all(g in genres for g in included):
                    continue
            else:
                if not any(g in genres for g in included):
                    continue

        # Виключені жанри
        if excluded and any(g in genres for g in excluded):
            continue

        result.append(book_output(doc.id, book))

    return result