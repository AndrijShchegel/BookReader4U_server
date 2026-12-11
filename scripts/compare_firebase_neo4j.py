import csv
import time
from statistics import mean, median
from typing import Any

from neo4j import RoutingControl
from google.cloud.firestore_v1.vector import Vector
from google.cloud.firestore_v1.base_vector_query import DistanceMeasure

from app.database.neo4j_db import NEO4J_DATABASE, driver
from app.database.firebase_db import db
from app.services.embed import embed_query

def benchmark_search(search: str) -> dict[str, Any]:
    start = time.perf_counter()
    query_vector = list(embed_query(search))
    embedding_ms = (time.perf_counter() - start) * 1000

    # Neo4j
    start = time.perf_counter()

    neo4j_records, _, _ = driver.execute_query(
        """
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

    neo4j_ms = (time.perf_counter() - start) * 1000

    # Firebase
    start = time.perf_counter()

    firebase_records = list(
        db.collection("books").find_nearest(
            vector_field="embedding",
            query_vector=Vector(query_vector),
            distance_measure=DistanceMeasure.DOT_PRODUCT,
            limit=10,
            distance_result_field="similarity",
        ).stream()
    )

    firebase_ms = (time.perf_counter() - start) * 1000

    return {
        "query": search,
        "embedding_ms": embedding_ms,
        "neo4j_ms": neo4j_ms,
        "firebase_ms": firebase_ms,
        "speedup": firebase_ms / neo4j_ms,
        "neo4j_count": len(neo4j_records),
        "firebase_count": len(firebase_records),
    }


QUERIES = [
    "Science fiction",
    "Frankenstein",
    "Books by Charles Dickens",
    "Adventure novels about pirates",
    "A story about artificial intelligence",
    "A dangerous voyage across the ocean",
    "Books about love and social inequality",
    "A detective investigating a mysterious murder",
    "A story about survival on a deserted island",
    "A novel exploring morality and human nature",
]

REPEATS = 10


def run_benchmark():
    results = []

    # Warm-up
    benchmark_search(QUERIES[0])

    for query in QUERIES:
        for i in range(REPEATS):
            result = benchmark_search(query)
            result["iteration"] = i + 1
            results.append(result)

            print(
                f"Query: {query}\n"
                f"Neo4j: {result['neo4j_ms']:.2f} ms\n"
                f"Firebase: {result['firebase_ms']:.2f} ms\n"
                f"Speedup: {result['speedup']:.2f}x\n"
            )

    with open(
        "benchmark_results.csv",
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(results[0].keys())
        )
        writer.writeheader()
        writer.writerows(results)

    neo4j_times = [r["neo4j_ms"] for r in results]
    firebase_times = [r["firebase_ms"] for r in results]

    print("\n--- Benchmark summary ---")

    print(f"Total requests: {len(results)}")
    print(f"Neo4j average: {mean(neo4j_times):.2f} ms")
    print(f"Firebase average: {mean(firebase_times):.2f} ms")

    print(f"Neo4j median: {median(neo4j_times):.2f} ms")
    print(f"Firebase median: {median(firebase_times):.2f} ms")

    print(f"Neo4j max: {max(neo4j_times):.2f} ms")
    print(f"Firebase max: {max(firebase_times):.2f} ms")

    print(
        f"Overall speedup: "
        f"{mean(firebase_times) / mean(neo4j_times):.2f}x"
    )

if __name__ == "__main__":
    run_benchmark()
