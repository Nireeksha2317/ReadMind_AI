
import json
from pathlib import Path
from collections import defaultdict

from app.db.knowledge_database import get_database_connection


BASE_DIR = Path(__file__).resolve().parents[3]
EXTRACTED_DIR = BASE_DIR / "storage" / "extracted"


def get_book_title(book_id: str) -> str:
    """Retrieve the original filename for a book."""

    if not book_id:
        return "Unknown book"

    metadata_path = EXTRACTED_DIR / f"{book_id}.json"

    try:
        data = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )
        return data.get("filename") or "Untitled book"

    except (OSError, json.JSONDecodeError):
        return "Unknown book"


class KnowledgeGraph:

    def build_user_graph(
        self,
        user_id: str,
        book_id: str | None = None
    ) -> dict:
        """
        Build the user's Personal Knowledge Graph.

        Includes:
        1. Annotation nodes
        2. Topic nodes
        3. Concept nodes
        4. Annotation-topic relationships
        5. Annotation-concept relationships
        6. Semantic concept relationships
        7. Cross-book connection information
        """

        if not user_id:
            raise ValueError("user_id is required")

        with get_database_connection() as db:

            # --------------------------------------------------
            # 1. FETCH ANNOTATIONS AND TOPICS
            # --------------------------------------------------

            query = """
                SELECT
                    a.id AS annotation_id,
                    a.book_id,
                    a.annotation_type,
                    a.content,
                    a.page_number,
                    t.category,
                    t.confidence
                FROM annotations a
                LEFT JOIN annotation_topics t
                    ON a.id = t.annotation_id
                WHERE a.user_id = ?
            """

            params = [user_id]

            if book_id:
                query += " AND a.book_id = ?"
                params.append(book_id)

            query += " ORDER BY a.created_at"

            annotation_rows = db.execute(
                query, params
            ).fetchall()

            # --------------------------------------------------
            # 2. FETCH CONCEPT SOURCE REFERENCES
            # --------------------------------------------------

            source_rows = db.execute(
                """
                SELECT
                    ac.concept_id,
                    ac.confidence AS mapping_confidence,
                    a.id AS annotation_id,
                    a.book_id,
                    a.page_number,
                    a.annotation_type,
                    a.content
                FROM annotation_concepts ac
                INNER JOIN annotations a
                    ON ac.annotation_id = a.id
                INNER JOIN concepts c
                    ON ac.concept_id = c.id
                WHERE a.user_id = ?
                  AND c.user_id = ?
                ORDER BY a.created_at
                """,
                (user_id, user_id)
            ).fetchall()

            # --------------------------------------------------
            # 3. FETCH SAVED SEMANTIC RELATIONSHIPS
            # --------------------------------------------------

            relationship_rows = db.execute(
                """
                SELECT
                    cr.id,
                    cr.source_concept_id,
                    cr.target_concept_id,
                    cr.relationship_type,
                    cr.explanation,
                    cr.confidence,
                    cr.detection_method
                FROM concept_relationships cr
                WHERE cr.user_id = ?
                ORDER BY cr.created_at
                """,
                (user_id,)
            ).fetchall()

        # ======================================================
        # 4. PROCESS ANNOTATIONS
        # ======================================================

        annotations = {}
        topic_annotations = defaultdict(list)

        for row in annotation_rows:

            annotation_id = row["annotation_id"]

            if annotation_id not in annotations:

                annotations[annotation_id] = {
                    "id": annotation_id,
                    "book_id": row["book_id"],
                    "book_title": get_book_title(row["book_id"]),
                    "type": row["annotation_type"],
                    "content": row["content"],
                    "page_number": row["page_number"],
                    "topics": []
                }

            if row["category"]:

                if row["category"] not in annotations[
                    annotation_id
                ]["topics"]:

                    annotations[annotation_id]["topics"].append(
                        row["category"]
                    )

                topic_annotations[row["category"]].append(
                    annotation_id
                )

        # ======================================================
        # 5. PROCESS CONCEPT SOURCE REFERENCES
        # ======================================================

        all_concept_sources = defaultdict(list)
        visible_concept_sources = defaultdict(list)

        for row in source_rows:

            source = {
                "annotation_id": row["annotation_id"],
                "book_id": row["book_id"],
                "book_title": get_book_title(row["book_id"]),
                "page_number": row["page_number"],
                "annotation_type": row["annotation_type"],
                "evidence": row["content"],
                "mapping_confidence": row["mapping_confidence"]
            }

            all_concept_sources[row["concept_id"]].append(source)

            # Apply optional book filter to visible graph sources.
            if not book_id or row["book_id"] == book_id:

                visible_concept_sources[
                    row["concept_id"]
                ].append(source)

        # Only include concepts connected to visible annotations.
        visible_concept_ids = set(visible_concept_sources.keys())

        # ======================================================
        # 6. BUILD GRAPH NODES AND EDGES
        # ======================================================

        nodes = []
        edges = []

        connected_pairs = set()

        # ------------------------------------------------------
        # A. ANNOTATION NODES
        # ------------------------------------------------------

        for annotation in annotations.values():

            nodes.append({
                "id": annotation["id"],
                "type": "annotation",
                "annotation_type": annotation["type"],
                "content": annotation["content"],
                "book_id": annotation["book_id"],
                "book_title": annotation["book_title"],
                "page_number": annotation["page_number"],
                "topics": annotation["topics"]
            })

        # ------------------------------------------------------
        # B. TOPIC NODES AND RELATIONSHIPS
        # ------------------------------------------------------

        for topic, annotation_ids in topic_annotations.items():

            topic_id = f"topic:{topic}"

            unique_ids = sorted(set(annotation_ids))

            nodes.append({
                "id": topic_id,
                "type": "topic",
                "label": topic,
                "annotation_count": len(unique_ids)
            })

            for annotation_id in unique_ids:

                edges.append({
                    "source": annotation_id,
                    "target": topic_id,
                    "relationship": "belongs_to_topic"
                })

            # Connect annotations sharing the same topic.
            for index, first_id in enumerate(unique_ids):

                for second_id in unique_ids[index + 1:]:

                    pair = (first_id, second_id)

                    if pair not in connected_pairs:

                        connected_pairs.add(pair)

                        first = annotations[first_id]
                        second = annotations[second_id]

                        edges.append({
                            "source": first_id,
                            "target": second_id,
                            "relationship": "shares_topic",
                            "shared_topic": topic,
                            "cross_book": (
                                first["book_id"] != second["book_id"]
                            )
                        })

        # ------------------------------------------------------
        # C. CONCEPT NODES AND ANNOTATION-CONCEPT EDGES
        # ------------------------------------------------------

        concepts = {}

        if visible_concept_ids:

            placeholders = ",".join(
                "?" for _ in visible_concept_ids
            )

            with get_database_connection() as db:

                concept_rows = db.execute(
                    f"""
                    SELECT
                        id,
                        name,
                        description
                    FROM concepts
                    WHERE user_id = ?
                      AND id IN ({placeholders})
                    """,
                    [user_id, *visible_concept_ids]
                ).fetchall()

            for row in concept_rows:

                concept_id = row["id"]

                visible_sources = visible_concept_sources[
                    concept_id
                ]

                all_sources = all_concept_sources[concept_id]

                visible_book_ids = sorted({
                    source["book_id"]
                    for source in visible_sources
                })

                all_book_ids = sorted({
                    source["book_id"]
                    for source in all_sources
                })

                concepts[concept_id] = {
                    "id": concept_id,
                    "name": row["name"],
                    "description": row["description"],
                    "sources": visible_sources,
                    "book_ids": visible_book_ids,
                    "all_book_ids": all_book_ids
                }

                nodes.append({
                    "id": concept_id,
                    "type": "concept",
                    "label": row["name"],
                    "name": row["name"],
                    "description": row["description"],
                    "annotation_count": len(visible_sources),
                    "book_ids": visible_book_ids,
                    "source_references": visible_sources,
                    "cross_book": len(all_book_ids) > 1
                })

                # Connect each annotation to its extracted concept.
                for source in visible_sources:

                    if source["annotation_id"] not in annotations:
                        continue

                    edges.append({
                        "source": source["annotation_id"],
                        "target": concept_id,
                        "relationship": "has_concept",
                        "cross_book": False
                    })

        # ------------------------------------------------------
        # D. SEMANTIC CONCEPT RELATIONSHIPS
        # ------------------------------------------------------

        semantic_relationship_count = 0
        semantic_cross_book_count = 0

        for row in relationship_rows:

            source_id = row["source_concept_id"]
            target_id = row["target_concept_id"]

            # Both concepts must be visible in the current graph.
            if (
                source_id not in concepts
                or target_id not in concepts
            ):
                continue

            source_concept = concepts[source_id]
            target_concept = concepts[target_id]

            source_books = set(
                source_concept["all_book_ids"]
            )

            target_books = set(
                target_concept["all_book_ids"]
            )

            is_cross_book = any(
                book_a != book_b
                for book_a in source_books
                for book_b in target_books
            )

            edges.append({
                "source": source_id,
                "target": target_id,
                "relationship": row["relationship_type"],
                "relationship_id": row["id"],
                "explanation": row["explanation"],
                "confidence": row["confidence"],
                "detection_method": row["detection_method"],
                "cross_book": is_cross_book
            })

            semantic_relationship_count += 1

            if is_cross_book:
                semantic_cross_book_count += 1

        # ======================================================
        # 7. CALCULATE GRAPH STATISTICS
        # ======================================================

        topic_cross_book_connections = sum(
            1
            for edge in edges
            if (
                edge.get("relationship") == "shares_topic"
                and edge.get("cross_book") is True
            )
        )

        cross_book_connections = (
            topic_cross_book_connections
            + semantic_cross_book_count
        )

        return {
            "user_id": user_id,

            "total_annotations": len(annotations),

            "total_topics": len(topic_annotations),

            "total_concepts": len(concepts),

            "total_semantic_relationships": (
                semantic_relationship_count
            ),

            "total_connections": len(edges),

            "cross_book_connections": cross_book_connections,

            "topic_cross_book_connections": (
                topic_cross_book_connections
            ),

            "semantic_cross_book_connections": (
                semantic_cross_book_count
            ),

            "nodes": nodes,

            "edges": edges
        }


knowledge_graph = KnowledgeGraph()
