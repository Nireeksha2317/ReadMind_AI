
import json
import uuid

from datetime import datetime, timezone
from collections import defaultdict

from app.db.knowledge_database import get_database_connection
from app.services.llm_service import classify_concept_relationship


class ConceptMatcher:
    """
    Finds semantically similar concepts across books,
    classifies their relationships using an LLM,
    and saves verified relationships.
    """

    # ======================================================
    # 1. COSINE SIMILARITY
    # ======================================================

    def _cosine_similarity(self, vector_a, vector_b):

        if len(vector_a) != len(vector_b):
            return 0.0

        dot_product = sum(
            a * b for a, b in zip(vector_a, vector_b)
        )

        norm_a = sum(a * a for a in vector_a) ** 0.5
        norm_b = sum(b * b for b in vector_b) ** 0.5

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot_product / (norm_a * norm_b)

    # ======================================================
    # 2. FIND SEMANTICALLY RELATED CONCEPTS
    # ======================================================

    def find_related_concepts(
        self,
        user_id: str,
        threshold: float = 0.55,
        cross_book_only: bool = True,
        top_k: int = 50
    ) -> dict:

        if not user_id:
            raise ValueError("user_id is required")

        if not 0 <= threshold <= 1:
            raise ValueError("threshold must be between 0 and 1")

        if top_k < 1:
            raise ValueError("top_k must be at least 1")

        with get_database_connection() as db:

            rows = db.execute(
                """
                SELECT
                    c.id AS concept_id,
                    c.name,
                    c.description,
                    ce.embedding,
                    ce.model_name
                FROM concepts c
                INNER JOIN concept_embeddings ce
                    ON c.id = ce.concept_id
                WHERE c.user_id = ?
                ORDER BY c.name
                """,
                (user_id,)
            ).fetchall()

            source_rows = db.execute(
                """
                SELECT
                    ac.concept_id,
                    a.book_id,
                    a.page_number,
                    a.id AS annotation_id,
                    a.content
                FROM annotation_concepts ac
                INNER JOIN annotations a
                    ON ac.annotation_id = a.id
                WHERE a.user_id = ?
                ORDER BY a.book_id, a.page_number
                """,
                (user_id,)
            ).fetchall()

        concepts = {}

        for row in rows:

            try:
                embedding = json.loads(row["embedding"])

                if (
                    not isinstance(embedding, list)
                    or not embedding
                    or any(
                        isinstance(value, bool)
                        or not isinstance(value, (int, float))
                        for value in embedding
                    )
                ):
                    continue

                concepts[row["concept_id"]] = {
                    "id": row["concept_id"],
                    "name": row["name"],
                    "description": row["description"],
                    "embedding": embedding,
                    "model_name": row["model_name"]
                }

            except (json.JSONDecodeError, TypeError):
                continue

        # Collect book and page references for each concept.
        concept_sources = defaultdict(list)

        for row in source_rows:

            concept_sources[row["concept_id"]].append({
                "book_id": row["book_id"],
                "page_number": row["page_number"],
                "annotation_id": row["annotation_id"],
                "evidence": row["content"]
            })

        concept_ids = list(concepts.keys())
        candidates = []

        # Compare every unique concept pair.
        for index, first_id in enumerate(concept_ids):

            for second_id in concept_ids[index + 1:]:

                first = concepts[first_id]
                second = concepts[second_id]

                first_sources = concept_sources[first_id]
                second_sources = concept_sources[second_id]

                if not first_sources or not second_sources:
                    continue

                # Embeddings from different models cannot
                # reliably be compared.
                if first["model_name"] != second["model_name"]:
                    continue

                first_books = {
                    source["book_id"] for source in first_sources
                }

                second_books = {
                    source["book_id"] for source in second_sources
                }

                is_cross_book = any(
                    book_a != book_b
                    for book_a in first_books
                    for book_b in second_books
                )

                if cross_book_only and not is_cross_book:
                    continue

                similarity = self._cosine_similarity(
                    first["embedding"],
                    second["embedding"]
                )

                if similarity < threshold:
                    continue

                candidates.append({
                    "concept_a": {
                        "id": first["id"],
                        "name": first["name"],
                        "description": first["description"],
                        "sources": first_sources
                    },
                    "concept_b": {
                        "id": second["id"],
                        "name": second["name"],
                        "description": second["description"],
                        "sources": second_sources
                    },
                    "similarity_score": round(similarity, 4),
                    "cross_book": is_cross_book,
                    "model_name": first["model_name"]
                })

        candidates.sort(
            key=lambda item: item["similarity_score"],
            reverse=True
        )

        return {
            "user_id": user_id,
            "total_concepts_compared": len(concepts),
            "candidate_relationships": len(candidates),
            "threshold": threshold,
            "cross_book_only": cross_book_only,
            "results": candidates[:top_k]
        }

    # ======================================================
    # 3. SAVE VERIFIED RELATIONSHIP
    # ======================================================

    def _save_relationship(
        self,
        user_id: str,
        concept_a_id: str,
        concept_b_id: str,
        relationship_type: str,
        explanation: str,
        confidence: float
    ) -> str:
        """
        Save a verified relationship.

        Existing relationships are updated instead of duplicated.
        """

        relationship_id = str(uuid.uuid4())

        now = datetime.now(timezone.utc).isoformat()

        with get_database_connection() as db:

            db.execute(
                """
                INSERT INTO concept_relationships (
                    id,
                    user_id,
                    source_concept_id,
                    target_concept_id,
                    relationship_type,
                    explanation,
                    confidence,
                    detection_method,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT (
                    user_id,
                    source_concept_id,
                    target_concept_id,
                    relationship_type
                )
                DO UPDATE SET
                    explanation = excluded.explanation,
                    confidence = excluded.confidence,
                    detection_method = excluded.detection_method,
                    updated_at = excluded.updated_at
                """,
                (
                    relationship_id,
                    user_id,
                    concept_a_id,
                    concept_b_id,
                    relationship_type,
                    explanation,
                    confidence,
                    "embedding+llm",
                    now,
                    now
                )
            )

        return relationship_id

    # ======================================================
    # 4. CLASSIFY AND SAVE RELATIONSHIPS
    # ======================================================

    def discover_and_save_relationships(
        self,
        user_id: str,
        similarity_threshold: float = 0.55,
        min_confidence: float = 0.70,
        cross_book_only: bool = True,
        top_k: int = 50
    ) -> dict:
        """
        Complete cross-book relationship discovery pipeline.

        Steps:
        1. Find candidate concepts using embeddings.
        2. Classify candidates using Gemma.
        3. Validate original annotation evidence.
        4. Save verified relationships.
        """

        if not user_id:
            raise ValueError("user_id is required")

        if not 0 <= min_confidence <= 1:
            raise ValueError("min_confidence must be between 0 and 1")

        # Step 1: Find candidate relationships.
        matching_result = self.find_related_concepts(
            user_id=user_id,
            threshold=similarity_threshold,
            cross_book_only=cross_book_only,
            top_k=top_k
        )

        saved_relationships = []
        rejected_relationships = []
        failed_relationships = []

        # Step 2: Ask Gemma to classify each candidate.
        for candidate in matching_result["results"]:

            concept_a = candidate["concept_a"]
            concept_b = candidate["concept_b"]

            try:

                classification = classify_concept_relationship(
                    concept_a,
                    concept_b
                )

                candidate_result = {
                    "concept_a": concept_a["name"],
                    "concept_b": concept_b["name"],
                    "similarity_score": candidate["similarity_score"],
                    "classification": classification
                }

                # Step 3: Save only validated relationships
                # with sufficient confidence.
                if (
                    classification["related"]
                    and classification["confidence"] >= min_confidence
                ):

                    relationship_id = self._save_relationship(
                        user_id=user_id,
                        concept_a_id=concept_a["id"],
                        concept_b_id=concept_b["id"],
                        relationship_type=classification["relationship_type"],
                        explanation=classification["explanation"],
                        confidence=classification["confidence"]
                    )

                    candidate_result["relationship_id"] = relationship_id
                    candidate_result["status"] = "saved"

                    saved_relationships.append(candidate_result)

                else:

                    candidate_result["status"] = "rejected"
                    rejected_relationships.append(candidate_result)

            except Exception as error:

                failed_relationships.append({
                    "concept_a": concept_a["name"],
                    "concept_b": concept_b["name"],
                    "similarity_score": candidate["similarity_score"],
                    "error": str(error)
                })

        return {
            "user_id": user_id,
            "total_concepts_compared": matching_result[
                "total_concepts_compared"
            ],
            "total_candidates": matching_result[
                "candidate_relationships"
            ],
            "total_classified": (
                len(saved_relationships)
                + len(rejected_relationships)
                + len(failed_relationships)
            ),
            "relationships_saved": len(saved_relationships),
            "relationships_rejected": len(rejected_relationships),
            "classification_failures": len(failed_relationships),
            "similarity_threshold": similarity_threshold,
            "minimum_confidence": min_confidence,
            "saved_relationships": saved_relationships,
            "rejected_relationships": rejected_relationships,
            "failed_relationships": failed_relationships
        }


concept_matcher = ConceptMatcher()
