
import json
from pathlib import Path

from app.services.chunk_service import create_chunks
from app.services.embedding_service import embedding_service
from app.services.vector_service import store_chunks


BASE_DIR = Path(__file__).resolve().parents[2]

EXTRACTED_DIR = BASE_DIR / "storage" / "extracted"
CHUNKS_DIR = BASE_DIR / "storage" / "chunks"

CHUNKS_DIR.mkdir(parents=True, exist_ok=True)


def process_book(book_id: str) -> dict:
    """
    Generate chunks, embeddings and ChromaDB vectors
    for an already-extracted book.
    """

    if not book_id or Path(book_id).name != book_id:
        raise ValueError("Invalid book ID.")

    extracted_path = EXTRACTED_DIR / f"{book_id}.json"

    if not extracted_path.is_file():
        raise FileNotFoundError(
            f"Extracted book data not found: {book_id}"
        )

    data = json.loads(
        extracted_path.read_text(encoding="utf-8")
    )

    pages = data.get("pages", [])

    if not pages:
        raise ValueError("No extracted pages available.")

    # Step 1: Generate chunks
    chunks = create_chunks(pages)

    if not chunks:
        raise ValueError("No chunks generated.")

    # Step 2: Save generated chunks
    chunks_data = {
        "book_id": book_id,
        "filename": data["filename"],
        "total_pages": data["page_count"],
        "total_chunks": len(chunks),
        "chunks": chunks
    }

    chunks_path = CHUNKS_DIR / f"{book_id}.json"

    chunks_path.write_text(
        json.dumps(
            chunks_data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    # Step 3: Generate embeddings
    texts = [chunk["text"] for chunk in chunks]

    embeddings = embedding_service.generate_embeddings(texts)

    if len(embeddings) != len(chunks):
        raise ValueError(
            "Embedding count does not match chunk count."
        )

    # Step 4: Store vectors in ChromaDB
    store_chunks(
        book_id=book_id,
        filename=data["filename"],
        chunks=chunks,
        embeddings=embeddings
    )

    return {
        "book_id": book_id,
        "filename": data["filename"],
        "total_pages": len(pages),
        "total_chunks": len(chunks),
        "indexed_chunks": len(chunks),
        "status": "indexed"
    }
