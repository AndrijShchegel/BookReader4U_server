# main.py
import socket

from fastapi import FastAPI
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.routers import other, savedBooks, reading, reviews, shelves, search
from app.services.embed import init_model


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Initializing embedding model...")

    init_model()

    print("Embedding model is ready")

    yield


app = FastAPI(title="BookReader4U API", lifespan=lifespan)

app.include_router(savedBooks.router)
app.include_router(other.router)
app.include_router(reviews.router)
app.include_router(reading.router)
app.include_router(shelves.router)
app.include_router(search.router)

@app.get("/server-info")
def server_info():
    return {
        "server": socket.gethostname()
    }