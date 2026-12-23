
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.readmind_agents.ask_ai.agent import ask_book


router = APIRouter(prefix="/chat", tags=["Ask Your Book"])


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    book_id: str
    top_k: int = Field(default=5, ge=1, le=10)

    selected_text: str | None = Field(
        default=None,
        max_length=4000
    )

    selected_page: int | None = Field(
        default=None,
        ge=1
    )

    action: Literal[
        "ask",
        "explain",
        "simplify",
        "summarize",
        "examples"
    ] = "ask"


@router.post("/ask")
def ask_your_book(request: ChatRequest):
    try:
        if request.selected_page and not request.selected_text:
            raise HTTPException(
                status_code=400,
                detail="Selected text is required when a selected page is provided."
            )

        result = ask_book(
            question=request.question,
            book_id=request.book_id,
            top_k=request.top_k,
            selected_text=request.selected_text,
            selected_page=request.selected_page,
            action=request.action
        )
        print("\n========== CHAT API RESULT ==========")
        print("Result type:", type(result))
        print("Result:", result)
        print("=====================================\n")

        return {
            "message": "Answer generated successfully.",
            **result
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"AI response generation failed: {str(error)}"
        )
