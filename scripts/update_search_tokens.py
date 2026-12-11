from scripts.search_tokens import build_search_tokens

from app.database.firebase_db import db

def update_search_tokens():
    books = db.collection("books")
    batch = db.batch()
    count = 0

    for doc in books.stream():
        data = doc.to_dict()

        tokens = build_search_tokens(data)

        batch.update(doc.reference, {
            "searchTokens": tokens
        })

        count += 1

        if count % 400 == 0:
            batch.commit()
            batch = db.batch()
            print(f"Updated {count} books")

    if count % 400 != 0:
        batch.commit()

    print(f"Finished. Updated {count} books")


if __name__ == "__main__":
    update_search_tokens()