
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.readmind_agents.personal_knowledge.agent import (
    personal_knowledge_agent
)
from app.db.knowledge_database import get_database_connection
from app.readmind_agents.personal_knowledge.knowledge_graph import get_book_title

router = APIRouter(
    prefix="/knowledge",
    tags=["Personal Knowledge Agent"]
)


# Request schema for categorization.
class CategorizeRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    book_id: str | None = None


# Request schema for personal knowledge questions.
class KnowledgeQuestionRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    book_id: str | None = None


# Request schema for creating reading annotations.
class CreateAnnotationRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    book_id: str = Field(..., min_length=1)

    annotation_type: Literal[
        "highlight",
        "note",
        "bookmark"
    ]

    content: str = Field(
        ...,
        min_length=1,
        max_length=4000
    )

    page_number: int = Field(..., ge=1)

    visibility: Literal[
        "private",
        "public"
    ] = "private"

    highlight_color: str | None = None


def execute_agent(
    user_id: str,
    action: str,
    book_id: str | None = None,
    question: str | None = None
):
    """Execute the Personal Knowledge Agent safely."""

    try:
        return personal_knowledge_agent.process_request(
            user_id=user_id,
            action=action,
            book_id=book_id,
            question=question
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Personal Knowledge Agent encountered an error."
        )


# 1. Automatically categorize saved annotations.
@router.post("/categorize")
def categorize_annotations(request: CategorizeRequest):

    return execute_agent(
        user_id=request.user_id,
        action="categorize",
        book_id=request.book_id
    )


# 2. Retrieve the user's knowledge graph.
@router.get("/graph")
def get_knowledge_graph(
    user_id: str = Query(..., min_length=1),
    book_id: str | None = None
):

    return execute_agent(
        user_id=user_id,
        action="knowledge_graph",
        book_id=book_id
    )


# 3. Generate a personal knowledge summary.
@router.get("/summary")
def get_knowledge_summary(
    user_id: str = Query(..., min_length=1),
    book_id: str | None = None
):

    return execute_agent(
        user_id=user_id,
        action="summarize",
        book_id=book_id
    )


# 4. Identify forgotten or rarely revisited knowledge.
@router.get("/memory")
def get_memory_analysis(
    user_id: str = Query(..., min_length=1),
    book_id: str | None = None
):

    return execute_agent(
        user_id=user_id,
        action="memory",
        book_id=book_id
    )


# 5. Ask questions using saved personal knowledge.
@router.post("/ask")
def ask_personal_knowledge(request: KnowledgeQuestionRequest):

    return execute_agent(
        user_id=request.user_id,
        action="ask",
        book_id=request.book_id,
        question=request.question
    )


# 6. Retrieve the complete personal knowledge overview.
@router.get("/overview")
def get_knowledge_overview(
    user_id: str = Query(..., min_length=1),
    book_id: str | None = None
):

    return execute_agent(
        user_id=user_id,
        action="overview",
        book_id=book_id
    )


# 7. Create a new reading annotation.
@router.post("/annotations", status_code=201)
def create_personal_annotation(
    request: CreateAnnotationRequest
):
    """Save a highlight, note, or bookmark."""

    try:
        # Lazy import avoids unnecessary module-level dependencies.
        from app.services.annotation_provider import annotation_provider

        annotation = annotation_provider.add_annotation(
            user_id=request.user_id,
            book_id=request.book_id,
            annotation_type=request.annotation_type,
            content=request.content,
            page_number=request.page_number,
            visibility=request.visibility,
            highlight_color=request.highlight_color
        )

        return {
            "agent": "Personal Knowledge Intelligence Agent",
            "action": "create_annotation",
            "result": annotation,
            "status": "success"
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to save the annotation."
        )


# 8. Retrieve personally owned annotations with their topics.
@router.get("/annotations")
def get_personal_annotations(
    user_id: str = Query(..., min_length=1),
    book_id: str | None = None,
    
):
    """Retrieve the user's annotations and associated topics."""

    if not user_id.strip():
        raise HTTPException(
            status_code=400,
            detail="user_id is required."
        )

    query = """
        SELECT
            a.id,
            a.user_id,
            a.book_id,
            a.annotation_type,
            a.content,
            a.page_number,
            a.visibility,
            a.highlight_color,
            a.created_at,
            a.updated_at,
            a.last_viewed_at,
            a.revisit_count,
            t.category,
            t.confidence,
            t.method,
            t.created_at AS topic_created_at
        FROM annotations a
        LEFT JOIN annotation_topics t
            ON a.id = t.annotation_id
        WHERE a.user_id = ?
    """

    parameters = [user_id.strip()]

    if book_id:
        query += " AND a.book_id = ?"
        parameters.append(book_id)

    query += " ORDER BY a.created_at DESC, t.category"

    with get_database_connection() as db:
        rows = db.execute(
            query,
            parameters
        ).fetchall()

    annotations = {}

    for row in rows:
        annotation_id = row["id"]

        if annotation_id not in annotations:
            annotations[annotation_id] = {
                "id": row["id"],
                "user_id": row["user_id"],
                "book_id": row["book_id"],
                "book_title": get_book_title(row["book_id"]),
                "annotation_type": row["annotation_type"],
                "content": row["content"],
                "page_number": row["page_number"],
                "visibility": row["visibility"],
                "highlight_color": row["highlight_color"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "last_viewed_at": row["last_viewed_at"],
                "revisit_count": row["revisit_count"],
                "topics": []
            }

        if row["category"] is not None:
            annotations[annotation_id]["topics"].append({
                "category": row["category"],
                "confidence": row["confidence"],
                "method": row["method"],
                "created_at": row["topic_created_at"]
            })

    result = list(annotations.values())

    return {
        "agent": "Personal Knowledge Intelligence Agent",
        "action": "get_annotations",
        "total_annotations": len(result),
        "result": result,
        "status": "success"
    }
# 9. Record when a user revisits a saved annotation.
class RecordRevisitRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    annotation_id: str = Field(..., min_length=1)


@router.post("/annotations/revisit")
def record_annotation_revisit(request: RecordRevisitRequest):
    """Update the revisit count and last viewed timestamp."""

    try:
        from app.services.annotation_provider import annotation_provider

        updated = annotation_provider.record_revisit(
            annotation_id=request.annotation_id,
            user_id=request.user_id
        )

        if not updated:
            raise HTTPException(
                status_code=404,
                detail="Annotation not found or does not belong to this user."
            )

        return {
            "action": "record_revisit",
            "status": "success",
            "annotation_id": request.annotation_id
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to record annotation revisit."
        )