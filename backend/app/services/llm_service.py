

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

API_KEY = os.getenv("IMPELAI_API_KEY")
BASE_URL = os.getenv(
    "IMPELAI_BASE_URL",
    "https://impelai.impelsys-innovationlab.com"
)
MODEL = os.getenv("IMPELAI_MODEL", "gpt-6-luna")

if not API_KEY:
    raise RuntimeError("IMPELAI_API_KEY is missing from .env")

client = OpenAI(
    api_key=API_KEY,
    base_url=BASE_URL
)


def generate_json_response(system_prompt: str, user_prompt: str) -> str:
    """Generate a structured JSON response using ImpelAI."""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        response_format={"type": "json_object"}
    )

    content = response.choices[0].message.content

    if not content:
        raise RuntimeError("ImpelAI returned an empty response.")

    return content


# ==========================================================
# 1. QUESTION ANSWERING FUNCTION
# ==========================================================

def generate_answer(question: str, context: str) -> dict:
    """
    Answer the user's question using supplied book context.
    Returns a structured JSON response with citations.
    """

    system_prompt = """
You are ReadMind AI, an intelligent reading assistant.

Answer the user's question using ONLY the supplied book context.

Return valid JSON with this exact structure:

{
    "answer": "Your detailed answer",
    "citations": [
        {
            "page_number": 15,
            "evidence": "A short supporting quotation or faithful excerpt"
        }
    ],
    "sufficient_context": true
}

STRICT RULES:

1. Never use information outside the supplied context.
2. Never invent facts, quotations, page numbers, or citations.
3. Every citation page_number must exactly match a PAGE NUMBER
   provided in the context.
4. Every citation must contain evidence that directly supports
   the answer.
5. Cite only pages that genuinely support the answer.
6. If the context is insufficient, explain what information
   is missing and set sufficient_context to false.
7. Do not invent an answer when evidence is missing.
8. Return JSON only. Do not use Markdown code fences.
"""

    user_prompt = f"""
BOOK CONTEXT:
{context}

USER QUESTION:
{question}

Return the JSON response.
"""

    raw_response = generate_json_response(system_prompt,user_prompt)

    

    try:
        result = json.loads(raw_response)

        if not isinstance(result, dict):
            raise ValueError("Response must be a JSON object.")

        if not isinstance(result.get("answer"), str):
            raise ValueError("Missing answer.")

        if not isinstance(result.get("citations"), list):
            raise ValueError("Missing citations.")

        if not isinstance(result.get("sufficient_context"), bool):
            raise ValueError("Missing context status.")

        return result

    except (json.JSONDecodeError, ValueError, TypeError) as error:
        raise RuntimeError(
            f"Invalid structured AI response: {error}"
        ) from error


# ==========================================================
# 2. CONCEPT EXTRACTION FUNCTION
# ==========================================================

def generate_concepts(annotation_text: str) -> dict:
    """
    Extract meaningful learning concepts from a saved annotation.

    Uses only the supplied annotation as evidence.
    Returns concept names, descriptions and supporting evidence.
    """

    if (
        not isinstance(annotation_text, str)
        or not annotation_text.strip()
    ):
        raise ValueError("Annotation text cannot be empty.")

    system_prompt = """
You are the concept extraction engine for ReadMind AI.

Your task is to identify meaningful, specific learning concepts
from a user's saved book annotation.

Return valid JSON with this exact structure:

{
    "concepts": [
        {
            "name": "Concept name",
            "description": "A concise explanation of the concept",
            "evidence": "Exact supporting text from the annotation"
        }
    ]
}

STRICT RULES:

1. Extract only concepts supported by the supplied text.
2. Prefer specific concepts over broad subjects.
3. Avoid duplicate concepts within the same response.
4. Do not invent definitions or supporting evidence.
5. Evidence must be directly present in the annotation.
6. Do not extract generic words as concepts.
7. Return an empty concepts array if no meaningful concept exists.
8. Keep descriptions concise and relevant.
9. Return JSON only. No Markdown or code fences.
"""

    user_prompt = f"""
ANNOTATION:

{annotation_text}

Extract the meaningful learning concepts.
Return the JSON response.
"""

    raw_response = generate_json_response(system_prompt,user_prompt)

    

    try:
        result = json.loads(raw_response)

        if not isinstance(result, dict):
            raise ValueError("Response must be a JSON object.")

        concepts = result.get("concepts")

        if not isinstance(concepts, list):
            raise ValueError("Missing concepts list.")

        for concept in concepts:

            if not isinstance(concept, dict):
                raise ValueError(
                    "Each concept must be an object."
                )

            for field in ("name", "description", "evidence"):

                value = concept.get(field)

                if not isinstance(value, str):
                    raise ValueError(
                        f"Invalid or missing concept field: {field}"
                    )

                if not value.strip():
                    raise ValueError(
                        f"Concept field cannot be empty: {field}"
                    )

        return result

    except (json.JSONDecodeError, ValueError, TypeError) as error:
        raise RuntimeError(
            f"Invalid concept extraction response: {error}"
        ) from error


# ==========================================================
# 3. CONCEPT RELATIONSHIP CLASSIFICATION FUNCTION
# ==========================================================

def classify_concept_relationship(
    concept_a: dict,
    concept_b: dict
) -> dict:
    """
    Classify the semantic relationship between two concepts.

    Uses concept descriptions and original annotation evidence.
    Verifies that returned evidence exists in original annotations.
    Does not save relationships to the database.
    """

    if not isinstance(concept_a, dict) or not isinstance(concept_b, dict):
        raise ValueError("Both concepts must be dictionaries.")

    for concept in (concept_a, concept_b):

        if (
            not isinstance(concept.get("name"), str)
            or not concept["name"].strip()
        ):
            raise ValueError("Each concept must have a valid name.")

        if not isinstance(concept.get("description"), str):
            raise ValueError("Each concept must have a description.")

    def prepare_sources(concept):
        sources = concept.get("sources", [])

        if not isinstance(sources, list):
            raise ValueError("Concept sources must be a list.")

        prepared = []

        for source in sources:

            if not isinstance(source, dict):
                continue

            evidence = source.get("evidence", "")

            if not isinstance(evidence, str):
                evidence = ""

            prepared.append({
                "book_id": source.get("book_id"),
                "page_number": source.get("page_number"),
                "evidence": evidence
            })

        return prepared

    concept_data = {
        "concept_a": {
            "name": concept_a["name"],
            "description": concept_a["description"],
            "sources": prepare_sources(concept_a)
        },
        "concept_b": {
            "name": concept_b["name"],
            "description": concept_b["description"],
            "sources": prepare_sources(concept_b)
        }
    }

    system_prompt = """
You are the semantic relationship analysis engine for ReadMind AI.

Your task is to determine whether two learning concepts have a
meaningful, evidence-supported relationship.

Analyze their meanings and original book annotation evidence.

Return valid JSON with exactly this structure:

{
    "related": true,
    "relationship_type": "is_a",
    "explanation": "A clear explanation of the relationship.",
    "confidence": 0.90,
    "evidence_a": "Exact supporting excerpt from concept A source evidence.",
    "evidence_b": "Exact supporting excerpt from concept B source evidence."
}

ALLOWED RELATIONSHIP TYPES:

1. is_a
   One concept is a specific type or category of another.

2. part_of
   One concept is a component of another.

3. depends_on
   One concept requires or relies on another.

4. used_for
   One concept is used to achieve or perform another.

5. implements
   One concept provides a practical implementation of another.

6. explains
   One concept helps explain another.

7. similar_to
   Concepts have a meaningful conceptual similarity.

8. contrasts_with
   Concepts represent meaningfully contrasting ideas.

9. none
   No sufficiently supported relationship exists.

STRICT RULES:

1. Use concept descriptions to understand the concepts.
2. Use ONLY original annotation source evidence to support
   the relationship.
3. Never use an AI-generated concept description as a quotation
   or as source evidence.
4. Evidence A must be copied exactly from one of concept A's
   original annotation evidence passages.
5. Evidence B must be copied exactly from one of concept B's
   original annotation evidence passages.
6. Do not assume two concepts are related merely because they
   have a high embedding similarity score.
7. Do not invent definitions, facts or supporting quotations.
8. Do not force a relationship when evidence is insufficient.
9. If concepts are unrelated or evidence is insufficient:
   - related must be false.
   - relationship_type must be "none".
   - evidence_a and evidence_b must be empty strings.
10. If related is true, both evidence fields must contain exact
    supporting excerpts from their respective original sources.
11. Keep the explanation concise and specific.
12. Confidence must be a number between 0 and 1.
13. Return JSON only. Do not use Markdown code fences.
"""

    user_prompt = f"""
CONCEPT INFORMATION:

{json.dumps(concept_data, indent=2)}

Analyze the relationship between these two concepts.

Remember:
- Descriptions help you understand the concepts.
- Evidence must come exclusively from original annotations.
- Do not quote concept descriptions as source evidence.

Return the JSON response.
"""

    raw_response = generate_json_response(
            system_prompt,
            user_prompt
    )

    try:
        result = json.loads(raw_response)

        if not isinstance(result, dict):
            raise ValueError("Response must be a JSON object.")

        required_fields = (
            "related",
            "relationship_type",
            "explanation",
            "confidence",
            "evidence_a",
            "evidence_b"
        )

        for field in required_fields:

            if field not in result:
                raise ValueError(f"Missing field: {field}")

        if not isinstance(result["related"], bool):
            raise ValueError("related must be a boolean.")

        allowed_types = {
            "is_a",
            "part_of",
            "depends_on",
            "used_for",
            "implements",
            "explains",
            "similar_to",
            "contrasts_with",
            "none"
        }

        if result["relationship_type"] not in allowed_types:
            raise ValueError("Invalid relationship type.")

        if not isinstance(result["explanation"], str):
            raise ValueError("explanation must be a string.")

        confidence = result["confidence"]

        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
        ):
            raise ValueError("confidence must be numeric.")

        if not 0 <= confidence <= 1:
            raise ValueError("confidence must be between 0 and 1.")

        for field in ("evidence_a", "evidence_b"):

            if not isinstance(result[field], str):
                raise ValueError(f"{field} must be a string.")

        if result["related"]:

            if result["relationship_type"] == "none":
                raise ValueError(
                    "Related concepts cannot have type none."
                )

            if not result["evidence_a"].strip():
                raise ValueError("Missing evidence for concept A.")

            if not result["evidence_b"].strip():
                raise ValueError("Missing evidence for concept B.")

            # Normalize whitespace and case for evidence matching.
            def normalize_evidence(value):
                return " ".join(value.casefold().split())

            source_a = [
                normalize_evidence(source["evidence"])
                for source in concept_data["concept_a"]["sources"]
                if source["evidence"].strip()
            ]

            source_b = [
                normalize_evidence(source["evidence"])
                for source in concept_data["concept_b"]["sources"]
                if source["evidence"].strip()
            ]

            evidence_a = normalize_evidence(result["evidence_a"])
            evidence_b = normalize_evidence(result["evidence_b"])

            # Check that evidence A exists in original annotation A.
            if not any(
                evidence_a in source
                for source in source_a
            ):
                raise ValueError(
                    "Evidence A does not match original annotation evidence."
                )

            # Check that evidence B exists in original annotation B.
            if not any(
                evidence_b in source
                for source in source_b
            ):
                raise ValueError(
                    "Evidence B does not match original annotation evidence."
                )

        else:

            if result["relationship_type"] != "none":
                raise ValueError(
                    "Unrelated concepts must have type none."
                )

            result["evidence_a"] = ""
            result["evidence_b"] = ""

        return result

    except (json.JSONDecodeError, ValueError, TypeError) as error:
        raise RuntimeError(
            f"Invalid relationship classification response: {error}"
        ) from error
# ==========================================================
# 4. FULL BOOK BATCH SUMMARIZATION
# ==========================================================

def generate_book_summary(context: str) -> dict:
    """
    Summarize a batch of full-book page content.

    Returns a detailed summary and page-based citations.
    """

    system_prompt = """
You are ReadMind AI, an expert book summarization assistant.

Summarize the supplied pages from a book.

Return valid JSON with this exact structure:

{
    "summary": "Detailed explanation of the main ideas",
    "key_points": [
        "Important point 1",
        "Important point 2"
    ],
    "citations": [
        {
            "page_number": 10,
            "evidence": "Short supporting quotation from that page"
        }
    ]
}

STRICT RULES:

1. Use ONLY the supplied book pages.
2. Explain the important ideas clearly and in sufficient detail.
3. Preserve technical terms, definitions, methods and examples.
4. Do not invent facts or information.
5. Do not invent page numbers or quotations.
6. Every citation page number must match a supplied page.
7. Every citation must contain supporting evidence from that page.
8. Include the important topics, not just a brief overview.
9. Return JSON only. Do not use Markdown code fences.
"""

    user_prompt = f"""
BOOK PAGES:

{context}

Create a detailed summary of the supplied pages.

Include:
- Main ideas and concepts
- Important definitions
- Methods and techniques
- Important examples
- Relationships between concepts

Return the JSON response.
"""

    raw_response = generate_json_response(
        system_prompt,
        user_prompt
    )

    try:
        result = json.loads(raw_response)

        if not isinstance(result, dict):
            raise ValueError("Response must be a JSON object.")

        if not isinstance(result.get("summary"), str):
            raise ValueError("Missing summary.")

        if not isinstance(result.get("key_points"), list):
            raise ValueError("Missing key points.")

        if not isinstance(result.get("citations"), list):
            raise ValueError("Missing citations.")

        return result

    except (json.JSONDecodeError, ValueError, TypeError) as error:
        raise RuntimeError(
            f"Invalid book summary response: {error}"
        ) from error