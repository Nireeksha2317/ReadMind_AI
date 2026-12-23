from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.search_service import search_book


router = APIRouter(prefix="/search", tags=["Semantic Search"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    book_id: str | None = None
    top_k: int = Field(default=5, ge=1, le=10)


@router.post("/")
def semantic_search(request: SearchRequest):

    try:
        results = search_book(
            query=request.query,
            book_id=request.book_id,
            top_k=request.top_k
        )

        if not results:
            return {
                "message": "No relevant passages found.",
                "results": []
            }

        return {
            "message": "Semantic search completed successfully.",
            "query": request.query,
            "total_results": len(results),
            "results": results
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Search failed: {str(error)}"
        )