import os
from functools import lru_cache
from typing import Any

from sentence_transformers import SentenceTransformer
import torch

torch.set_num_threads(
    int(os.getenv("TORCH_NUM_THREADS", "2"))
)

torch.set_num_interop_threads(1)

MODEL_NAME = os.getenv("EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")

@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    model = SentenceTransformer(MODEL_NAME, device="cpu")
    model.max_seq_length = 512
    return model

def embed_query(query: str) -> list[float]:
    instruction = "Represent this sentence for searching relevant passages: "

    vector = _model().encode(
        instruction + query,
        normalize_embeddings=True
    )
    return vector.tolist()

def init_model() -> None:
    model = _model()

    model.encode(
        "Model initialization",
        normalize_embeddings=True
    )
