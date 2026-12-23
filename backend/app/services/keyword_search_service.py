
import re
from rank_bm25 import BM25Okapi

from app.services.vector_service import collection


def tokenize(text: str) -> list[str]:
    return re.findall(r"\b[a-zA-Z0-9_+#.-]+\b", text.lower())


def build_normal_chunk_filter(book_id: str | None = None) -> dict:
    """
    Filter by book ID only.

    Legacy chunks without chunk_type are treated as normal.
    Chunk-type filtering is performed in Python.
    """
    if book_id:
        return {"book_id": book_id}

    return {}


def keyword_search(
    query: str,
    book_id: str | None = None,
    top_k: int = 10
) -> list[dict]:

    search_args = {
        "include": ["documents", "metadatas"]
    }

    if book_id:
        search_args["where"] = {"book_id": book_id}

    results = collection.get(**search_args)

    documents = results.get("documents") or []
    metadatas = results.get("metadatas") or []
    ids = results.get("ids") or []

    normal_chunks = []

    for document, metadata, vector_id in zip(
        documents, metadatas, ids
    ):
        chunk_type = metadata.get("chunk_type", "normal")

        if chunk_type != "normal":
            continue

        normal_chunks.append((document, metadata, vector_id))

    if not normal_chunks:
        return []

    tokenized_documents = [
        tokenize(document)
        for document, _, _ in normal_chunks
    ]

    bm25 = BM25Okapi(tokenized_documents)
    query_tokens = tokenize(query)

    if not query_tokens:
        return []

    scores = bm25.get_scores(query_tokens)

    ranked_indices = sorted(
        range(len(scores)),
        key=lambda index: scores[index],
        reverse=True
    )

    matches = []

    for index in ranked_indices:
        if scores[index] <= 0:
            continue

        document, metadata, vector_id = normal_chunks[index]

        matches.append({
            "vector_id": vector_id,
            "book_id": metadata["book_id"],
            "filename": metadata["filename"],
            "chunk_id": metadata["chunk_id"],
            "page_number": int(metadata["page_number"]),
            "chunk_type": "normal",
            "text": document,
            "keyword_score": round(float(scores[index]), 4)
        })

        if len(matches) >= top_k:
            break

    return matches
