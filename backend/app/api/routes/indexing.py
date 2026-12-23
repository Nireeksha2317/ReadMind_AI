import json

from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.services.embedding_service import embedding_service
from app.services.vector_service import store_chunks


router = APIRouter(prefix="/books", tags=["Indexing"])

BASE_DIR = Path(__file__).resolve().parents[3]

CHUNKS_DIR = BASE_DIR / "storage" / "chunks"


@router.post("/{book_id}/index")
def index_book(book_id: str):

    chunks_path = CHUNKS_DIR / f"{book_id}.json"

    if not chunks_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Chunk data not found."
        )

    try:
        data = json.loads(
            chunks_path.read_text(encoding="utf-8")
        )

        chunks = data["chunks"]

        if not chunks:
            raise ValueError("No chunks available for indexing.")

        texts = [
            chunk["text"]
            for chunk in chunks
        ]

        embeddings = embedding_service.generate_embeddings(texts)

        total_vectors = store_chunks(
            book_id=book_id,
            filename=data["filename"],
            chunks=chunks,
            embeddings=embeddings
        )

        return {
            "message": "Book indexed successfully.",
            "book_id": book_id,
            "filename": data["filename"],
            "total_chunks": len(chunks),
            "total_vectors_in_database": total_vectors,
            "embedding_model": "all-MiniLM-L6-v2"
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Indexing failed: {str(error)}"
        )