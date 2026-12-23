import json

from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.services.chunk_service import create_chunks


router = APIRouter(prefix="/books", tags=["Chunks"])

BASE_DIR = Path(__file__).resolve().parents[3]

EXTRACTED_DIR = BASE_DIR / "storage" / "extracted"
CHUNKS_DIR = BASE_DIR / "storage" / "chunks"

CHUNKS_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/{book_id}/chunk")
def chunk_book(book_id: str):

    json_path = EXTRACTED_DIR / f"{book_id}.json"

    if not json_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Book extraction data not found."
        )

    try:
        data = json.loads(
            json_path.read_text(encoding="utf-8")
        )

        chunks = create_chunks(data["pages"])

        output = {
            "book_id": book_id,
            "filename": data["filename"],
            "total_pages": data["page_count"],
            "total_chunks": len(chunks),
            "chunks": chunks
        }

        output_path = CHUNKS_DIR / f"{book_id}.json"

        output_path.write_text(
            json.dumps(output, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        return {
            "message": "Book chunking completed successfully.",
            "book_id": book_id,
            "total_pages": data["page_count"],
            "total_chunks": len(chunks),
            "saved_file": str(output_path),
            "preview": chunks[:3]
        }

    except (KeyError, ValueError, json.JSONDecodeError) as error:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to create chunks: {str(error)}"
        )