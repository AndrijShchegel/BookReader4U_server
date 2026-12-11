
import time
from functools import lru_cache

from sentence_transformers import SentenceTransformer
from neo4j import RoutingControl

from app.database.neo4j_db import driver, NEO4J_DATABASE


MODEL_NAME = "BAAI/bge-base-en-v1.5"
BATCH_SIZE = 32


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    model = SentenceTransformer(MODEL_NAME, device="cuda")
    model.max_seq_length = 512
    return model


def embed_chunks():
    model = get_model()
    processed = 0
    last_id = ""

    while True:
        # Отримуємо фрагменти без embedding.
        records, _, _ = driver.execute_query("""
            MATCH (c:Chunk)
            WHERE c.embedding IS NULL
              AND c.chunkId > $last_id
              AND c.text IS NOT NULL

            RETURN c.chunkId AS chunkId,
                   c.text AS text

            ORDER BY c.chunkId
            LIMIT $limit
        """,
            last_id=last_id,
            limit=BATCH_SIZE,
            database_=NEO4J_DATABASE,
            routing_=RoutingControl.READ,
        )

        if not records:
            break

        texts = [record["text"] for record in records]

        embeddings = model.encode(
            texts,
            batch_size=BATCH_SIZE,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

        rows = [
            {
                "chunkId": record["chunkId"],
                "embedding": embedding.tolist(),
            }
            for record, embedding in zip(records, embeddings)
        ]

        driver.execute_query("""
            UNWIND $rows AS row

            MATCH (c:Chunk {chunkId: row.chunkId})
            SET c.embedding = row.embedding
        """,
            rows=rows,
            database_=NEO4J_DATABASE,
        )

        last_id = records[-1]["chunkId"]
        processed += len(rows)

        print(f"Embedded {processed} chunks", flush=True)

    print(f"Completed: {processed} chunks")


if __name__ == "__main__":
    start = time.perf_counter()

    try:
        embed_chunks()
    finally:
        driver.close()

    print(f"Time: {time.perf_counter() - start:.2f}s")
