from typing import Any, List

from fastapi import APIRouter, Query
from app.services import search as service

router = APIRouter(prefix="/search", tags=["search"])


@router.get("/semantic")
def search_books_semantic(
    q: str = Query(min_length=2),
) -> list[dict[str, Any]]:
    return service.search_books_by_summary(q)


@router.get("/")
def search_books(
    search: str = "",
    orderBy: str = "title",
    descending: bool = False,
    minRating: float = 0,
    useAndLogic: bool = False,
    included: List[str] = Query(default=[]),
    excluded: List[str] = Query(default=[]),
) -> list[dict[str, Any]]:
    return service.search_books(
        search=search,
        order_by=orderBy,
        descending=descending,
        min_rating=minRating,
        use_and_logic=useAndLogic,
        included=included,
        excluded=excluded,
    )
