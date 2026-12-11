import time
import requests
import math
from transformers import AutoTokenizer

from app.database.neo4j_db import driver

MODEL_NAME = "qwen3.5:4b-q4_K_M"
TOKENIZER_NAME = "Qwen/Qwen3.5-4B"

OLLAMA_URL = "http://localhost:11434/api/generate"

CONTEXT_SIZE = 16384
MAX_OUTPUT_TOKENS = 1536
CONTEXT_RESERVE = 512

MAX_INPUT_TOKENS = (
    CONTEXT_SIZE
    - MAX_OUTPUT_TOKENS
    - CONTEXT_RESERVE
)

CHUNKS_PER_GROUP = 30
OVERLAP = 200

tokenizer = AutoTokenizer.from_pretrained(TOKENIZER_NAME)

def count_input_tokens(title: str, text: str) -> int:

    prompt = FACTUAL_RULES + "\n" + build_prompt(title, text)

    return len(
        tokenizer.encode(
            prompt,
            add_special_tokens=False,
            truncation=False
        )
    )
    
def get_book(book_id: str):

    records, _, _ = driver.execute_query(
        """
        MATCH (b:Book {bookId: $book_id})
              -[:HAS_CHUNK]->(c:Chunk)

        RETURN b.title AS title,
               c.text AS text,
               c.index AS chunkIndex

        ORDER BY c.index
        """,
        book_id=book_id,
        routing_="r"
    )

    if not records:
        raise ValueError("Book not found")

    return {
        "title": records[0]["title"],
        "chunks": [record["text"] for record in records]
    }

def merge_chunks(chunks: list[str]) -> str:

    if not chunks:
        return ""

    result = chunks[0]

    for chunk in chunks[1:]:

        if result[-OVERLAP:] == chunk[:OVERLAP]:
            result += chunk[OVERLAP:]
        else:
            result += "\n" + chunk

    return result

def create_segments(
    chunks: list[str],
    title: str
) -> list[str]:

    if not chunks:
        return []

    total = len(chunks)

    group_count = math.ceil(total / CHUNKS_PER_GROUP)

    base_size, remainder = divmod(total, group_count)

    segments = []

    def add_group(group: list[str]):

        text = merge_chunks(group)
        token_count = count_input_tokens(title, text)

        if token_count <= MAX_INPUT_TOKENS:
            segments.append(text)
            return

        if len(group) == 1:
            raise ValueError(
                f"Single chunk exceeds token limit: "
                f"{token_count}"
            )

        middle = len(group) // 2

        add_group(group[:middle])
        add_group(group[middle:])

    start = 0

    for i in range(group_count):

        size = base_size + (1 if i < remainder else 0)

        group = chunks[start:start + size]

        add_group(group)

        start += size

    return segments

def calculate_summary_length(text: str) -> tuple[int, int]:

    word_count = len(text.split())

    min_words = min(150, int(word_count * 0.03))
    max_words = min(250, int(word_count * 0.05))

    return max(1, min_words), max(1, max_words)

def build_prompt(title: str, text: str) -> str:

    min_words, max_words = calculate_summary_length(text)

    return f"""
Summarize "{title}" for plot-based semantic search.

Preserve essential plot events, conflicts, turning points,
character goals, relationships, actions and consequences.
Include distinctive events useful for identifying the story.
Briefly incorporate major themes and moral dilemmas.

Exclude routine actions, minor details, irrelevant
descriptions, repetition and generic statements.

Write a concise, information-dense English summary.
Target: {min_words}-{max_words} words, or fewer if sufficient.
Make each paragraph independently understandable.
Return only the summary.

EXCERPT:
{text}
"""

FACTUAL_RULES = """
Summarize faithfully using only the supplied text.
Never invent or merge characters, events, relationships,
motivations or explanations.
Correctly attribute actions and distinguish narrators.
Omit uncertain details rather than guessing.
Write in the third person.
Prefer accuracy over completeness.
"""

def summarize(title: str, text: str) -> str:
    time.sleep(1)
    start = time.perf_counter()

    input_tokens = count_input_tokens(title, text)

    if input_tokens > MAX_INPUT_TOKENS:
        raise ValueError(
            f"Input too long: "
            f"{input_tokens}/{MAX_INPUT_TOKENS} tokens"
        )


    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "system": FACTUAL_RULES,
            "prompt": build_prompt(title, text),
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {
                "num_ctx": CONTEXT_SIZE,
                "num_predict": MAX_OUTPUT_TOKENS,
                "temperature": 0.2,
                "top_p": 0.8,
                "top_k": 20,
                "repeat_penalty": 1.0,
                "seed": 42
            }
        },
        timeout=1800
    )

    response.raise_for_status()

    data = response.json()

    summary = data["response"].strip()

    elapsed = time.perf_counter() - start

    output_tokens = data.get("eval_count", 0)

    prompt_time = data.get("prompt_eval_duration", 0) / 1e9
    generation_time = data.get("eval_duration", 0) / 1e9
    load_time = data.get("load_duration", 0) / 1e9

    prompt_speed = (
        input_tokens / prompt_time
        if prompt_time > 0 else 0
    )

    generation_speed = (
        output_tokens / generation_time
        if generation_time > 0 else 0
    )

    print(
        f"\nInput tokens: {input_tokens}\n"
        f"Output tokens: {output_tokens}\n"
        f"Load time: {load_time:.2f}s\n"
        f"Prompt time: {prompt_time:.2f}s\n"
        f"Generation time: {generation_time:.2f}s\n"
        f"Prompt speed: {prompt_speed:.2f} tokens/s\n"
        f"Generation speed: {generation_speed:.2f} tokens/s\n"
        f"Total time: {elapsed:.2f}s\n"
        f"Words: {len(summary.split())}"
    )

    if not summary:
        raise RuntimeError("Model returned an empty summary")

    if data.get("done_reason") == "length":
        raise RuntimeError("Summary output was truncated")
    return summary

def generate_book_summary(book_id: str):

    start = time.perf_counter()

    book = get_book(book_id)

    title = book["title"]
    chunks = book["chunks"]

    print(f"\nBook: {title}")
    print(f"Book ID: {book_id}")
    print(f"Original chunks: {len(chunks)}")

    if not chunks:
        raise ValueError("Book has no text chunks")

    # Short books do not require summarization
    if len(chunks) <= 3:

        text = merge_chunks(chunks)

        save_summary_chunk(
            book_id=book_id,
            index=0,
            text=text,
        )

        mark_book_completed(book_id)

        print("Short book: original text saved")

        return

    segments = create_segments(chunks, title)

    existing = get_existing_summaries(book_id)

    print(f"Total segments: {len(segments)}")
    print(f"Existing summaries: {len(existing)}")

    for i, segment in enumerate(segments):

        if i in existing:

            print(
                f"Segment {i + 1}/{len(segments)} "
                f"already exists, skipping"
            )

            continue

        print(
            f"\nProcessing segment "
            f"{i + 1}/{len(segments)}"
        )

        summary = summarize(title, segment)

        save_summary_chunk(
            book_id=book_id,
            index=i,
            text=summary
        )

        print("Summary saved to Neo4j")

    mark_book_completed(book_id)

    elapsed = time.perf_counter() - start

    print(f"\nBook completed: {title}")
    print(f"Total time: {elapsed:.2f}s")

def get_books() -> list[dict]:

    records, _, _ = driver.execute_query(
        """
        MATCH (b:Book)-[:HAS_CHUNK]->(c:Chunk)

        WHERE coalesce(b.summaryImported, false) = false

        RETURN b.bookId AS bookId,
               b.title AS title,
               count(c) AS chunkCount

        ORDER BY chunkCount ASC, bookId ASC
        """,
        routing_="r"
    )

    return [record.data() for record in records]

def get_existing_summaries(book_id: str) -> set[int]:

    records, _, _ = driver.execute_query(
        """
        MATCH (b:Book {bookId: $book_id})
              -[:HAS_SUMMARY]->(s:SummaryChunk)

        RETURN s.index AS index
        """,
        book_id=book_id,
        routing_="r"
    )

    return {record["index"] for record in records}

def save_summary_chunk(
    book_id: str,
    index: int,
    text: str,
):

    driver.execute_query(
        """
        MATCH (b:Book {bookId: $book_id})

        MERGE (s:SummaryChunk {
            bookId: $book_id,
            index: $index
        })

        SET s.text = $text

        MERGE (b)-[:HAS_SUMMARY]->(s)
        """,
        book_id=book_id,
        index=index,
        text=text,
    )

def mark_book_completed(
    book_id: str,
):

    driver.execute_query(
        """
        MATCH (b:Book {bookId: $book_id})

        SET b.summaryImported = true
        """,
        book_id=book_id
    )

def process_books(limit: int | None = None):

    books = get_books()

    if limit is not None:
        books = books[:limit]

    total = len(books)
    start = time.perf_counter()

    print(f"Books to process: {total}")

    for i, book in enumerate(books):

        print("\n" + "=" * 80)
        print(f"BOOK {i + 1}/{total}: {book['title']}")
        print("=" * 80)

        try:
            generate_book_summary(book["bookId"])

        except requests.exceptions.ConnectionError as error:
            print(f"Ollama connection failed: {error}")
            break

        except Exception as error:
            print(f"ERROR: {error}")
            continue

        elapsed = time.perf_counter() - start

        print(f"Progress: {i + 1}/{total}")
        print(f"Elapsed: {elapsed / 60:.2f} min")

    elapsed = time.perf_counter() - start

    print("\n" + "=" * 80)
    print(f"Total time: {elapsed / 3600:.2f} hours")

if __name__ == "__main__":

    try:

        process_books(limit=20)

    except KeyboardInterrupt:

        print("\nProcessing interrupted by user")

    finally:

        driver.close()
