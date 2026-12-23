
import chromadb
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

VECTOR_DB_DIR = BASE_DIR / "storage" / "chroma_db"
VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)

client = chromadb.PersistentClient(
    path=str(VECTOR_DB_DIR)
)

collection = client.get_or_create_collection(
    name="readmind_books",
    metadata={"hnsw:space": "cosine"}
)


def store_chunks(book_id, filename, chunks, embeddings):

    batch_size = 64

    for start in range(0, len(chunks), batch_size):

        batch_chunks = chunks[start:start + batch_size]
        batch_embeddings = embeddings[start:start + batch_size]

        ids = [
            f"{book_id}_{chunk['chunk_id']}"
            for chunk in batch_chunks
        ]

        documents = [
            chunk["text"]
            for chunk in batch_chunks
        ]

        metadatas = [
            {
                "book_id": book_id,
                "filename": filename,
                "chunk_id": chunk["chunk_id"],
                "page_number": chunk["page_number"],
                "chunk_type": chunk.get("chunk_type", "normal")
            }
            for chunk in batch_chunks
        ]

        collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=batch_embeddings
        )

    return collection.count()


def delete_book_vectors(book_id: str):
    """Delete all ChromaDB vectors associated with a book."""

    if not book_id:
        raise ValueError("Book ID is required.")

    collection.delete(
        where={"book_id": book_id}
    )

    return {"status": "deleted", "book_id": book_id}
