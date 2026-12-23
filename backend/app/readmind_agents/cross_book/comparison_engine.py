
import json
import re

from app.services.llm_service import generate_json_response


class CrossBookComparisonEngine:
    """
    Compares a user's saved annotations across multiple books.

    Identifies:
    - Common themes
    - Differences in explanations
    - Key learning insights
    - Consolidated summaries

    Validates every citation against the original annotations.
    """

    def _normalize(self, text: str) -> str:
        return re.sub(r"\s+", " ", text.casefold()).strip()

    def compare_annotations(
        self,
        query: str,
        annotations: list[dict],
    ) -> dict:

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if not isinstance(annotations, list) or not annotations:
            raise ValueError("No annotations provided for comparison.")

        # Prepare trusted source material.
        sources = []

        for annotation in annotations:
            required_fields = (
                "annotation_id",
                "book_id",
                "page_number",
                "annotation_type",
                "content",
            )

            for field in required_fields:
                if field not in annotation:
                    raise ValueError(
                        f"Annotation is missing required field: {field}"
                    )

            if not isinstance(annotation["content"], str):
                raise ValueError("Annotation content must be a string.")

            sources.append({
                "annotation_id": annotation["annotation_id"],
                "book_id": annotation["book_id"],
                "page_number": annotation["page_number"],
                "annotation_type": annotation["annotation_type"],
                "content": annotation["content"],
                "match_type": annotation.get("match_type", "direct"),
                "relevance_score": annotation.get("relevance_score", 1.0),
                "matched_by": annotation.get("matched_by", []),
            })

        # Prevent duplicate annotation IDs from making references ambiguous.
        source_ids = [item["annotation_id"] for item in sources]

        if len(source_ids) != len(set(source_ids)):
            raise ValueError("Duplicate annotation IDs were provided.")

        book_ids = {
            item["book_id"]
            for item in sources
        }

        book_count = len(book_ids)

        system_prompt = """
You are the Cross-Book Intelligence Engine for ReadMind AI.

Analyze the user's saved highlights and notes from multiple books.

EVIDENCE PRIORITY:

1. DIRECT MATCHES:
   These explicitly discuss the user's requested topic.
   Use these as the primary evidence for the analysis.

2. RELATED MATCHES:
   These provide supporting background or connected concepts.
   Use them only to enrich the consolidated summary.
   Do not treat them as direct explanations of the requested topic.

ANALYSIS RULES:

1. Identify common themes only when supported by annotations
   from at least two different books.
2. Identify differences only when two or more books provide
   genuinely different explanations of the same aspect.
3. Do not invent differences or force a comparison.
4. Use related annotations only when they genuinely help
   explain the requested topic.
5. Every theme, difference and insight must be supported
   by its source annotation IDs.
6. Prefer direct evidence over related evidence.
7. Do not describe a general machine learning annotation
   as a direct explanation of supervised learning.
8. Generate a consolidated summary using direct evidence
   first, followed by relevant supporting context.
Return valid JSON with exactly this structure:

{
    "topic": "Topic name",
    "consolidated_summary": "Detailed combined explanation",
    "common_themes": [
        {
            "theme": "Theme name",
            "explanation": "Explanation",
            "source_annotation_ids": ["annotation_id"]
        }
    ],
    "differences": [
        {
            "aspect": "Aspect being compared",
            "explanation": "Difference between explanations",
            "source_annotation_ids": ["annotation_id"]
        }
    ],
    "key_insights": [
        {
            "insight": "Important insight",
            "source_annotation_ids": ["annotation_id"]
        }
    ],
    "citations": [
        {
            "annotation_id": "Original annotation ID",
            "book_id": "Original book ID",
            "page_number": 10,
            "evidence": "Exact supporting text from the annotation"
        }
    ]
}

STRICT RULES:

1. Use ONLY the supplied annotations.
2. Never invent book titles, explanations, facts or citations.
3. Do not assume books explain a topic differently unless
   their supplied annotations support that conclusion.
4. If only one book is represented, explicitly state that
   cross-book comparison is not possible.
5. Every source_annotation_id must exist in the supplied data.
6. Every citation must use the exact annotation_id, book_id
   and page_number from the supplied data.
7. Citation evidence must be copied exactly from the original
   annotation, preserving its wording.
8. Do not fabricate missing information.
9. If no common themes can be established, return an empty
   common_themes array.
10. If no meaningful differences can be established, return
    an empty differences array.
11. Never create a difference merely to fill the response.
12. If all annotations belong to one book, do not claim
    to compare different authors or books.
13. Every theme, difference and insight must have at least
    one supporting annotation ID.
14. Keep the analysis clear and educational.
15. Return JSON only. No Markdown code fences.
"""

        user_prompt = f"""
USER QUERY:
{query}

NUMBER OF BOOKS REPRESENTED:
{book_count}

SAVED ANNOTATIONS:
{json.dumps(sources, indent=2, ensure_ascii=False)}

Analyze the supplied annotations and return the requested JSON.
"""

        raw_response = generate_json_response(
            system_prompt,
            user_prompt,
        )

        try:
            result = json.loads(raw_response)

            if not isinstance(result, dict):
                raise ValueError("Response must be a JSON object.")

            required_fields = [
                "topic",
                "consolidated_summary",
                "common_themes",
                "differences",
                "key_insights",
                "citations",
            ]

            for field in required_fields:
                if field not in result:
                    raise ValueError(f"Missing field: {field}")

            for field in ("topic", "consolidated_summary"):
                if not isinstance(result[field], str) or not result[field].strip():
                    raise ValueError(f"{field} must be a non-empty string.")

            # Trusted annotation lookup.
            source_map = {
                item["annotation_id"]: item
                for item in sources
            }

            def validate_source_ids(items, field_name):
                if not isinstance(items, list):
                    raise ValueError(
                        f"{field_name} must be a list."
                    )

                for item in items:
                    if not isinstance(item, dict):
                        raise ValueError(
                            f"Invalid item in {field_name}."
                        )

                    ids = item.get("source_annotation_ids")

                    if not isinstance(ids, list) or not ids:
                        raise ValueError(
                            f"{field_name} item has no supporting sources."
                        )

                    for annotation_id in ids:
                        if annotation_id not in source_map:
                            raise ValueError(
                                f"Unknown source annotation: {annotation_id}"
                            )

            validate_source_ids(
                result["common_themes"],
                "common_themes",
            )

            # A common theme must have evidence from at least two books.
            validated_common_themes = []

            for theme in result["common_themes"]:
                source_ids = theme["source_annotation_ids"]

                supporting_books = {
                    source_map[annotation_id]["book_id"]
                    for annotation_id in source_ids
                }

                if len(supporting_books) >= 2:
                    validated_common_themes.append(theme)

            result["common_themes"] = validated_common_themes

            validate_source_ids(
                result["key_insights"],
                "key_insights",
            )

            # Empty differences are valid.
            if not isinstance(result["differences"], list):
                raise ValueError("Differences must be a list.")

            for difference in result["differences"]:
                if not isinstance(difference, dict):
                    raise ValueError("Invalid difference item.")

                ids = difference.get("source_annotation_ids")

                if not isinstance(ids, list) or not ids:
                    raise ValueError(
                        "Every difference must have supporting annotations."
                    )

                for annotation_id in ids:
                    if annotation_id not in source_map:
                        raise ValueError(
                            f"Unknown difference source: {annotation_id}"
                        )

            if book_count == 1 and result["differences"]:
                raise ValueError(
                    "Cannot report cross-book differences "
                    "when annotations come from only one book."
                )

            # Validate citations against original annotations.
            if not isinstance(result["citations"], list):
                raise ValueError("Citations must be a list.")

            validated_citations = []
            cited_ids = set()

            for citation in result["citations"]:

                if not isinstance(citation, dict):
                    raise ValueError("Invalid citation object.")

                annotation_id = citation.get("annotation_id")

                if annotation_id not in source_map:
                    raise ValueError(
                        "Citation references an unknown annotation."
                    )

                original = source_map[annotation_id]

                evidence = citation.get("evidence")

                if not isinstance(evidence, str) or not evidence.strip():
                    raise ValueError("Citation evidence is missing.")

                if self._normalize(evidence) not in self._normalize(
                    original["content"]
                ):
                    print("\n--- CITATION VALIDATION DEBUG ---")
                    print("Annotation ID:", annotation_id)
                    print("AI Evidence:", repr(evidence))
                    print("Original Content:", repr(original["content"]))
                    print("--- END DEBUG ---\n")

                    raise ValueError(
                        "Citation evidence is not present "
                        "in the original annotation."
                    )

                validated_citations.append({
                    "annotation_id": annotation_id,
                    "book_id": original["book_id"],
                    "page_number": original["page_number"],
                    "evidence": evidence,
                })

                cited_ids.add(annotation_id)

            # Every cited source must be represented in the result.
            referenced_ids = set()

            for field in (
                "common_themes",
                "differences",
                "key_insights",
            ):
                for item in result[field]:
                    referenced_ids.update(
                        item["source_annotation_ids"]
                    )

            if not cited_ids.issuperset(referenced_ids):
                raise ValueError(
                    "Some analysis sources are missing from citations."
                )

            # Keep only citations referenced by the final structured analysis.
            validated_citations = [
                citation
                for citation in validated_citations
                if citation["annotation_id"] in referenced_ids
            ]

            result["citations"] = validated_citations

            # Add trusted metadata calculated from the supplied sources.
            result["book_count"] = book_count
            result["comparison_possible"] = book_count > 1

            return result

        except (
            json.JSONDecodeError,
            ValueError,
            TypeError,
            AttributeError,
        ) as error:
            raise RuntimeError(
                f"Invalid cross-book comparison response: {error}"
            ) from error


cross_book_comparison_engine = CrossBookComparisonEngine()
