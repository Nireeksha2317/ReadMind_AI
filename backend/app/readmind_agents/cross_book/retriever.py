
import json
import math
import re

from app.db.knowledge_database import get_database_connection
from app.services.embedding_service import embedding_service


class CrossBookRetriever:
    """
    Retrieves a user's saved highlights and notes across multiple books.

    Retrieval methods:
    1. Keyword matching against annotation content.
    2. Topic matching against annotation_topics.
    3. Concept matching against concepts.
    4. Semantic matching using stored concept embeddings.
    """

    def _normalize(self, text: str) -> str:
        return re.sub(r"\s+", " ", text.casefold()).strip()

    def _cosine_similarity(self, first, second) -> float:
        if not first or not second or len(first) != len(second):
            return 0.0

        dot_product = sum(a * b for a, b in zip(first, second))
        norm_a = math.sqrt(sum(a * a for a in first))
        norm_b = math.sqrt(sum(b * b for b in second))

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot_product / (norm_a * norm_b)

    def search(
        self,
        user_id: str,
        query: str,
        top_k: int = 20,
        include_bookmarks: bool = False,
    ) -> dict:

        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id is required.")

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query is required.")

        if not isinstance(top_k, int) or not 1 <= top_k <= 100:
            raise ValueError("top_k must be between 1 and 100.")

        user_id = user_id.strip()
        query = query.strip()
        normalized_query = self._normalize(query)

        allowed_types = ["highlight", "note"]
        if include_bookmarks:
            allowed_types.append("bookmark")

        placeholders = ",".join("?" for _ in allowed_types)

        with get_database_connection() as db:

            annotations = db.execute(
                f"""
                SELECT
                    a.id AS annotation_id,
                    a.user_id,
                    a.book_id,
                    a.annotation_type,
                    a.content,
                    a.page_number,
                    a.visibility,
                    a.created_at
                FROM annotations a
                WHERE a.user_id = ?
                  AND a.annotation_type IN ({placeholders})
                """,
                (user_id, *allowed_types),
            ).fetchall()

            topics = db.execute(
                """
                SELECT
                   at.annotation_id,
                   at.category,
                   at.confidence
                FROM annotation_topics at
                INNER JOIN annotations a
                    ON a.id = at.annotation_id
                WHERE a.user_id = ?
                """,
                (user_id,),
            ).fetchall()

            concepts = db.execute(
                """
                SELECT
                    ac.annotation_id,
                    c.id AS concept_id,
                    c.name,
                    c.description,
                    ce.embedding,
                    ce.model_name
                FROM annotation_concepts ac
                JOIN concepts c
                    ON c.id = ac.concept_id
                LEFT JOIN concept_embeddings ce
                    ON ce.concept_id = c.id
                WHERE c.user_id = ?
                """,
                (user_id,),
            ).fetchall()

        topic_map = {}
        for topic in topics:
            topic_map.setdefault(topic["annotation_id"], []).append(
                {
                    "category": topic["category"],
                    "confidence": topic["confidence"],
                }
            )

        concept_map = {}
        for concept in concepts:
            concept_map.setdefault(
                concept["annotation_id"], []
            ).append(concept)

        # Generate the query embedding once.
        query_embedding = embedding_service.generate_embeddings(
            [query]
        )[0]

        results = []

        for annotation in annotations:
            annotation_id = annotation["annotation_id"]
            content = annotation["content"] or ""
            normalized_content = self._normalize(content)

            score = 0.0
            matched_by = []

            # 1. Keyword matching
            if normalized_query in normalized_content:
                score = max(score, 1.0)
                matched_by.append("keyword")

            else:
                query_words = set(
                    re.findall(r"\b\w+\b", normalized_query)
                )
                content_words = set(
                    re.findall(r"\b\w+\b", normalized_content)
                )

                overlap = query_words.intersection(content_words)

                if query_words:
                    keyword_score = len(overlap) / len(query_words)

                    if keyword_score >= 0.5:
                        score = max(score, keyword_score * 0.85)
                        matched_by.append("keyword")

            # 2. Topic matching
            annotation_topics = topic_map.get(annotation_id, [])

            for topic in annotation_topics:
                category = self._normalize(topic["category"])

                if (
                    normalized_query in category
                    or category in normalized_query
                ):
                    score = max(score, 0.90)
                    matched_by.append("topic")

            # 3 and 4. Concept and semantic matching
            annotation_concepts = concept_map.get(
                annotation_id, []
            )

            matched_concepts = []
            best_semantic_score = 0.0

            for concept in annotation_concepts:
                concept_name = concept["name"] or ""
                concept_description = concept["description"] or ""

                concept_text = self._normalize(
                    concept_name + " " + concept_description
                )

                if normalized_query in concept_text:
                    score = max(score, 0.95)
                    matched_by.append("concept")
                    matched_concepts.append(concept_name)

                if concept["embedding"]:
                    try:
                        stored_embedding = json.loads(
                            concept["embedding"]
                        )

                        semantic_score = self._cosine_similarity(
                            query_embedding,
                            stored_embedding,
                        )

                        best_semantic_score = max(
                            best_semantic_score,
                            semantic_score,
                        )

                    except (ValueError, TypeError, json.JSONDecodeError):
                        continue

            if best_semantic_score >= 0.50:
                score = max(score, best_semantic_score)
                matched_by.append("semantic")

            if score >= 0.75:
                match_type = "direct"
            elif score >= 0.50:
                match_type = "related"
            else:
                continue

            results.append(
                {
                    "annotation_id": annotation_id,
                    "book_id": annotation["book_id"],
                    "annotation_type": annotation["annotation_type"],
                    "content": content,
                    "page_number": annotation["page_number"],
                    "visibility": annotation["visibility"],
                    "created_at": annotation["created_at"],
                    "topics": annotation_topics,
                    "concepts": list(set(matched_concepts)),
                    "relevance_score": round(score, 4),
                    "match_type": match_type,
                    "matched_by": list(set(matched_by)),
                }
            )

        results.sort(
            key=lambda item: item["relevance_score"],
            reverse=True,
        )

        results = results[:top_k]

        # Group results by book.
        grouped_books = {}

        for result in results:
            book_id = result["book_id"]

            grouped_books.setdefault(
                book_id,
                {
                    "book_id": book_id,
                    "annotation_count": 0,
                    "annotations": [],
                },
            )

            grouped_books[book_id]["annotations"].append(result)
            grouped_books[book_id]["annotation_count"] += 1

        return {
            "query": query,
            "total_matches": len(results),
            "total_books": len(grouped_books),
            "books": list(grouped_books.values()),
        }


cross_book_retriever = CrossBookRetriever()
