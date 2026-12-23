
import json
import re
import uuid
from datetime import datetime, timezone

from app.db.knowledge_database import get_database_connection
from app.services.annotation_provider import annotation_provider
from app.services.llm_service import generate_concepts
from app.services.embedding_service import embedding_service


EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


class ConceptExtractor:
    """
    Extract concepts from a user's saved annotations,
    store them and persist their semantic embeddings.
    """

    def _normalize_name(self, name: str) -> str:
        """Normalize concept names for duplicate detection."""

        normalized = name.casefold().strip()
        normalized = re.sub(r"\s+", " ", normalized)

        return normalized

    @staticmethod
    def _normalize_text(text: str) -> str:
        """Normalize whitespace for evidence validation."""

        return re.sub(r"\s+", " ", text.casefold()).strip()

    def _validate_concept(
        self,
        concept: dict,
        annotation_text: str
    ) -> bool:
        """Validate extracted evidence against the original annotation."""

        name = concept.get("name", "").strip()
        description = concept.get("description", "").strip()
        evidence = concept.get("evidence", "").strip()

        if not name or not description or not evidence:
            return False

        normalized_evidence = self._normalize_text(evidence)
        normalized_annotation = self._normalize_text(
            annotation_text
        )

        return normalized_evidence in normalized_annotation

    def _get_or_create_concept(
        self,
        user_id: str,
        concept: dict
    ) -> dict:
        """
        Reuse an existing concept with the same normalized name.
        Otherwise create a new concept.

        Returns the canonical database record.
        """

        name = concept["name"].strip()
        normalized_name = self._normalize_name(name)
        description = concept["description"].strip()

        now = datetime.now(timezone.utc).isoformat()

        with get_database_connection() as db:

            existing = db.execute(
                """
                SELECT id, name, description
                FROM concepts
                WHERE user_id = ?
                  AND normalized_name = ?
                """,
                (user_id, normalized_name)
            ).fetchone()

            if existing:
                concept_id = existing["id"]

                # Fill an empty description without overwriting
                # an existing description.
                db.execute(
                    """
                    UPDATE concepts
                    SET description = ?,
                        updated_at = ?
                    WHERE id = ?
                      AND (
                          description IS NULL
                          OR description = ''
                      )
                    """,
                    (description, now, concept_id)
                )

                db.commit()

                updated = db.execute(
                    """
                    SELECT id, name, description
                    FROM concepts
                    WHERE id = ?
                    """,
                    (concept_id,)
                ).fetchone()

                return dict(updated)

            concept_id = str(uuid.uuid4())

            db.execute(
                """
                INSERT INTO concepts (
                    id,
                    user_id,
                    name,
                    normalized_name,
                    description,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    concept_id,
                    user_id,
                    name,
                    normalized_name,
                    description,
                    now,
                    now
                )
            )

            db.commit()

            return {
                "id": concept_id,
                "name": name,
                "description": description
            }

    def _link_annotation_to_concept(
        self,
        annotation_id: str,
        concept_id: str
    ):
        """Connect an annotation to its extracted concept."""

        now = datetime.now(timezone.utc).isoformat()

        with get_database_connection() as db:

            db.execute(
                """
                INSERT INTO annotation_concepts (
                    annotation_id,
                    concept_id,
                    confidence,
                    extraction_method,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)

                ON CONFLICT(annotation_id, concept_id)
                DO UPDATE SET
                    extraction_method = excluded.extraction_method
                """,
                (
                    annotation_id,
                    concept_id,
                    0.0,
                    "ollama_gemma",
                    now
                )
            )

            db.commit()

    def _persist_missing_embeddings(
        self,
        concepts: list[dict]
    ) -> int:
        """
        Generate and persist embeddings for concepts
        that do not already have an embedding from
        the configured model.
        """

        if not concepts:
            return 0

        # Remove duplicate concept IDs from this batch.
        unique_concepts = {
            concept["id"]: concept
            for concept in concepts
        }

        concept_ids = list(unique_concepts.keys())

        placeholders = ",".join(
            "?" for _ in concept_ids
        )

        with get_database_connection() as db:

            existing_rows = db.execute(
                f"""
                SELECT concept_id, model_name
                FROM concept_embeddings
                WHERE concept_id IN ({placeholders})
                """,
                concept_ids
            ).fetchall()

        existing_models = {
            row["concept_id"]: row["model_name"]
            for row in existing_rows
        }

        concepts_to_embed = [
            concept
            for concept in unique_concepts.values()
            if existing_models.get(concept["id"])
            != EMBEDDING_MODEL_NAME
        ]

        if not concepts_to_embed:
            return 0

        embedding_texts = [
            (
                concept["name"]
                + ". "
                + (concept["description"] or "")
            )
            for concept in concepts_to_embed
        ]

        embeddings = embedding_service.generate_embeddings(
            embedding_texts
        )

        if len(embeddings) != len(concepts_to_embed):
            raise RuntimeError(
                "Embedding count does not match concept count."
            )

        now = datetime.now(timezone.utc).isoformat()

        with get_database_connection() as db:

            for concept, embedding in zip(
                concepts_to_embed,
                embeddings
            ):

                db.execute(
                    """
                    INSERT INTO concept_embeddings (
                        concept_id,
                        embedding,
                        model_name,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?)

                    ON CONFLICT(concept_id)
                    DO UPDATE SET
                        embedding = excluded.embedding,
                        model_name = excluded.model_name,
                        updated_at = excluded.updated_at
                    """,
                    (
                        concept["id"],
                        json.dumps(embedding),
                        EMBEDDING_MODEL_NAME,
                        now
                    )
                )

            db.commit()

        return len(concepts_to_embed)

    def extract_annotation(
        self,
        annotation: dict
    ) -> dict:
        """Extract concepts from one annotation and save them."""

        annotation_id = annotation["id"]
        user_id = annotation["user_id"]
        annotation_text = annotation["content"]

        if not annotation_text.strip():
            return {
                "annotation_id": annotation_id,
                "concepts_extracted": 0,
                "embeddings_created": 0,
                "concepts": []
            }

        extraction_result = generate_concepts(
            annotation_text
        )

        extracted_concepts = extraction_result["concepts"]

        saved_concepts = []

        for concept in extracted_concepts:

            if not self._validate_concept(
                concept,
                annotation_text
            ):
                continue

            canonical_concept = self._get_or_create_concept(
                user_id,
                concept
            )

            concept_id = canonical_concept["id"]

            self._link_annotation_to_concept(
                annotation_id,
                concept_id
            )

            saved_concepts.append({
                "id": concept_id,
                "name": canonical_concept["name"],
                "description": canonical_concept["description"],
                "evidence": concept["evidence"].strip()
            })

        embeddings_created = self._persist_missing_embeddings(
            saved_concepts
        )

        return {
            "annotation_id": annotation_id,
            "book_id": annotation["book_id"],
            "page_number": annotation["page_number"],
            "concepts_extracted": len(saved_concepts),
            "embeddings_created": embeddings_created,
            "concepts": saved_concepts
        }

    def extract_user_concepts(
        self,
        user_id: str,
        book_id: str | None = None
    ) -> dict:
        """
        Extract concepts from all personally owned annotations.

        Public annotations belonging to other users are excluded.
        """

        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id is required.")

        user_id = user_id.strip()

        annotations = annotation_provider.get_annotations(
            user_id=user_id,
            book_id=book_id,
            include_public=False
        )

        results = []

        for annotation in annotations:

            result = self.extract_annotation(annotation)

            results.append(result)

        total_concepts = sum(
            result["concepts_extracted"]
            for result in results
        )

        total_embeddings = sum(
            result["embeddings_created"]
            for result in results
        )

        return {
            "user_id": user_id,
            "annotations_processed": len(annotations),
            "total_concepts_extracted": total_concepts,
            "new_embeddings_created": total_embeddings,
            "results": results
        }


concept_extractor = ConceptExtractor()
