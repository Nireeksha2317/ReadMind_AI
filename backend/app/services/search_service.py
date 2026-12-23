
from app.services.embedding_service import embedding_service
from app.services.vector_service import collection
from app.services.keyword_search_service import keyword_search


RRF_K = 60


def search_book(
    query: str,
    book_id: str | None = None,
    top_k: int = 5
) -> list[dict]:

    total_count = collection.count()

    if total_count == 0:
        return []

    query_embedding = embedding_service.generate_embeddings(
        [query]
    )[0]

    candidate_count = min(top_k * 3, total_count)

    search_args = {
        "query_embeddings": [query_embedding],
        "n_results": candidate_count,
        "include": [
            "documents",
            "metadatas",
            "distances"
        ]
    }

    if book_id:
        search_args["where"] = {"book_id": book_id}

    results = collection.query(**search_args)

    semantic_results = []

    documents = results["documents"][0] or []
    metadatas = results["metadatas"][0] or []
    distances = results["distances"][0] or []
    ids = results["ids"][0] or []

    for document, metadata, distance, vector_id in zip(
        documents,
        metadatas,
        distances,
        ids
    ):

        chunk_type = metadata.get("chunk_type", "normal")

        if chunk_type != "normal":
            continue

        semantic_results.append({
            "vector_id": vector_id,
            "book_id": metadata["book_id"],
            "filename": metadata["filename"],
            "chunk_id": metadata["chunk_id"],
            "page_number": int(metadata["page_number"]),
            "chunk_type": chunk_type,
            "text": document,
            "distance": round(float(distance), 4),
            "similarity_score": round(1 - float(distance), 4)
        })

    keyword_results = keyword_search(
        query=query,
        book_id=book_id,
        top_k=candidate_count
    )

    fused_results = {}

    for ranking in (semantic_results, keyword_results):

        for rank, item in enumerate(ranking, start=1):

            vector_id = item["vector_id"]

            if vector_id not in fused_results:
                fused_results[vector_id] = {
                    **item,
                    "rrf_score": 0.0
                }

            fused_results[vector_id]["rrf_score"] += (
                1.0 / (RRF_K + rank)
            )

            if "distance" in item:
                fused_results[vector_id].update(item)

    ranked_results = sorted(
        fused_results.values(),
        key=lambda item: item["rrf_score"],
        reverse=True
    )

    return ranked_results[:top_k]
