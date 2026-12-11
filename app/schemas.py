from typing import List
from pydantic import BaseModel, Field


class ReviewInput(BaseModel):
    reviewScore: int = Field(ge=1, le=5)
    reviewText: str = Field("", max_length=5000)

class ShelfName(BaseModel):
    name: str = Field(min_length=1, max_length=100)

class ShelfBooks(BaseModel):
    bookIds: List[str] = Field(min_length=1, max_length=100)

class ReadingProgress(BaseModel):
    locator: str = Field(max_length=10_000)