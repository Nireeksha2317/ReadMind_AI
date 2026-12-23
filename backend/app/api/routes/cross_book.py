
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.readmind_agents.cross_book.retriever import (
    cross_book_retriever,
)

from app.readmind_agents.cross_book.comparison_engine import (
    cross_book_comparison_engine,
)


router = APIRouter(
    prefix="/cross-book",
    tags=["Cross-Book Intelligence"],
)


class CrossBookSearchRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=20, ge=1, le=100)
    include_bookmarks: bool = False


class CrossBookCompareRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    top_k: int = Field(default=20, ge=1, le=100)
    include_bookmarks: bool = False


@router.post("/search")
def search_across_books(request: CrossBookSearchRequest):
    """
    Search a user's saved highlights and notes
    across multiple books.
    """

    try:
        result = cross_book_retriever.search(
            user_id=request.user_id,
            query=request.query,
            top_k=request.top_k,
            include_bookmarks=request.include_bookmarks,
        )

        return {
            "success": True,
            "data": result,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        print(f"Cross-book search error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Cross-book search failed.",
        )


@router.post("/compare")
def compare_across_books(request: CrossBookCompareRequest):
    """
    Retrieve saved annotations and generate
    an AI-powered consolidated analysis.
    """

    try:
        # Step 1: Retrieve relevant annotations.
        search_result = cross_book_retriever.search(
            user_id=request.user_id,
            query=request.query,
            top_k=request.top_k,
            include_bookmarks=request.include_bookmarks,
        )

        # Step 2: Flatten annotations from all books.
        annotations = [
            annotation
            for book in search_result["books"]
            for annotation in book["annotations"]
        ]

        if not annotations:
            raise HTTPException(
                status_code=404,
                detail="No relevant saved annotations found.",
            )

        # Step 3: Generate consolidated analysis using Gemini.
        comparison = cross_book_comparison_engine.compare_annotations(
            query=request.query,
            annotations=annotations,
        )

        return {
            "success": True,
            "data": {
                "retrieval": {
                    "total_matches": search_result["total_matches"],
                    "total_books": search_result["total_books"],
                },
                "analysis": comparison,
            },
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except RuntimeError as error:
        print(f"Cross-book comparison error: {error}")

        raise HTTPException(
            status_code=502,
            detail="AI comparison failed or returned invalid results.",
        )

    except Exception as error:
        print(f"Unexpected cross-book comparison error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Cross-book comparison failed.",
        )
